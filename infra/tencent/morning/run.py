#!/usr/bin/env python3
"""Collect the existing morning feeds directly on a continuously running host.
Never touch main, EOD files, strategies, or the user's local positions.
"""
import datetime as dt
import json
import os
import subprocess
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

CST = ZoneInfo("Asia/Shanghai")
REPO = os.environ.get("ASHARE_REPO", "git@github.com:gritechomepm-art/ashare-quant-personal.git")


def git(*args, cwd=None, **kwargs):
    return subprocess.run(["git", *map(str, args)], cwd=cwd, check=True,
                          text=True, stdout=subprocess.PIPE, **kwargs).stdout.strip()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stamp(value):
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("source time lacks timezone")
    return parsed.astimezone(CST)


def valid_index(payload, day):
    try:
        if payload["status"] != "ok" or payload["date"] != day \
                or set(payload["indices"]) != {"sh000001", "sz399001"}:
            return False
        collected = stamp(payload["collected_at"])
        if collected.date().isoformat() != day or not 600 <= collected.hour * 60 + collected.minute <= 610:
            return False
        for quote in payload["indices"].values():
            source = stamp(quote["quote_time"])
            if source.date().isoformat() != day or not 600 <= source.hour * 60 + source.minute <= 610:
                return False
            if not 0 <= (collected - source).total_seconds() <= 180:
                return False
        return True
    except (KeyError, ValueError, TypeError):
        return False


def valid_quotes(payload, day):
    try:
        latest = stamp(payload["quote_time_latest"])
        collected = stamp(payload["fetched_at"])
        return (payload["status"] == "ok" and 0 < payload["requested_count"] <= 120
                and latest.date().isoformat() == collected.date().isoformat() == day
                and 600 <= latest.hour * 60 + latest.minute <= 610
                and 600 <= collected.hour * 60 + collected.minute <= 610
                and payload["fresh_quote_pct"] >= 60 and payload["coverage_pct"] >= 70)
    except (KeyError, ValueError, TypeError):
        return False


def checkout_feed(repo, branch, dest):
    dest.mkdir()
    git("init", "-q", cwd=dest)
    git("remote", "add", "origin", repo, cwd=dest)
    git("config", "user.name", "ashare-morning-collector", cwd=dest)
    git("config", "user.email", "ashare-morning-collector@users.noreply.github.com", cwd=dest)
    exists = git("ls-remote", "--heads", "origin", "refs/heads/" + branch, cwd=dest)
    if exists:
        git("fetch", "--depth=1", "origin", branch, cwd=dest)
        git("checkout", "-q", "-B", branch, "FETCH_HEAD", cwd=dest)
    else:
        git("checkout", "-q", "--orphan", branch, cwd=dest)
    return dest


def publish(repo, branch, payload, day, source, scratch):
    """Normal push only: concurrent writers cannot be silently overwritten."""
    filename = "morning_snapshot.json" if branch == "morning-feed" else "quotes.json"
    for attempt in range(3):
        dest = checkout_feed(repo, branch, scratch / (branch + "-" + str(attempt)))
        target = dest / "data" / filename
        if target.exists():
            old = read(target)
            if branch == "morning-feed" and valid_index(old, day):
                return "already published"
            if branch == "quote-feed" and old.get("status") == "ok":
                try:
                    if stamp(old["quote_time_latest"]) >= stamp(payload["quote_time_latest"]):
                        return "existing quote is at least as recent"
                except (KeyError, ValueError, TypeError):
                    pass
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        git("add", "data/" + filename, cwd=dest)
        if branch == "quote-feed":
            # Preserve and append existing evidence using the frozen recorder.
            events = dest / "data/intraday_signal_events.json"
            subprocess.run(["python3", str(source / "scripts/record_intraday_signals.py"),
                            "--screen", str(source / "data/screen.json"),
                            "--quotes", str(target), "--existing", str(events),
                            "--output", str(events)], check=True)
            git("add", "data/intraday_signal_events.json", cwd=dest)
        if not git("diff", "--cached", "--name-only", cwd=dest):
            return "unchanged"
        git("commit", "-qm", "data: independent morning " + filename, cwd=dest)
        try:
            git("push", "origin", "HEAD:refs/heads/" + branch, cwd=dest)
            return "published"
        except subprocess.CalledProcessError:
            if attempt == 2:
                raise
    raise RuntimeError("publish retry exhausted")


def main():
    now = dt.datetime.now(CST)
    if now.weekday() >= 5 or not 600 <= now.hour * 60 + now.minute <= 610:
        print("outside morning collection window; no writes")
        return
    day = now.date().isoformat()
    state = Path(os.environ.get("ASHARE_STATE", str(Path.home() / ".local/state/ashare-morning")))
    state.mkdir(parents=True, exist_ok=True)
    if all((state / (day + "-" + b)).exists() for b in ("morning-feed", "quote-feed")):
        print("both morning feeds already handled today")
        return
    errors = []
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        source = scratch / "source"
        # Only fetch the required scripts and small EOD screening file.
        git("clone", "--depth=1", "--filter=blob:none", "--no-checkout",
            "--single-branch", "--branch", "main", REPO, source)
        git("sparse-checkout", "init", "--no-cone", cwd=source)
        git("sparse-checkout", "set", "--no-cone", "/scripts/morning_snapshot.py",
            "/scripts/update_quotes.py", "/scripts/mainboard_scope.py",
            "/scripts/check_quote_readiness.py", "/scripts/record_intraday_signals.py",
            "/data/screen.json", cwd=source)
        git("checkout", "main", cwd=source)
        for branch, script, validate in [
            ("morning-feed", "morning_snapshot.py", valid_index),
            ("quote-feed", "update_quotes.py", valid_quotes),
        ]:
            mark = state / (day + "-" + branch)
            if mark.exists():
                continue
            try:
                if branch == "quote-feed":
                    import sys
                    sys.path.insert(0, str(source / "scripts"))
                    from check_quote_readiness import quote_readiness
                    decision = quote_readiness(read(source / "data/screen.json"))
                    if not decision["can_fetch"]:
                        raise RuntimeError(decision["status"])
                output = scratch / (branch + ".json")
                subprocess.run(["python3", str(source / "scripts" / script),
                                "--output", str(output)], check=True, timeout=100)
                payload = read(output)
                if not validate(payload, day):
                    raise RuntimeError("not a valid same-day 10:00–10:10 snapshot")
                result = publish(REPO, branch, payload, day, source, scratch)
                print(branch, result, flush=True)
                mark.write_text(result + "\n")
            except Exception as exc:
                errors.append(branch + ": " + str(exc))
    if errors:
        raise SystemExit("; ".join(errors))


if __name__ == "__main__":
    main()
