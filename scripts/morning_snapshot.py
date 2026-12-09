"""Independent morning index snapshot; no orders or EOD mutations."""
import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

CST = ZoneInfo("Asia/Shanghai")
SYMBOLS = ("sh000001", "sz399001")


def evaluate(raw, now):
    now = now.astimezone(CST)
    result = {"schema": 1, "date": now.date().isoformat(),
              "collected_at": now.isoformat(), "status": "unavailable",
              "assessment": "无法判断", "indices": {},
              "scope": "two indices only; no market breadth",
              "ruleset": "experimental-v1"}
    if now.weekday() >= 5 or not 600 <= now.hour * 60 + now.minute <= 610:
        result["reason"] = "outside morning collection window"
        return result
    for symbol, body in re.findall(r'v_((?:sh|sz)\d{6})="([^"]*)"', raw):
        if symbol not in SYMBOLS:
            continue
        f = body.split("~")
        try:
            if f[1] != symbol[2:]:
                continue
            stamp = datetime.strptime(f[30], "%Y%m%d%H%M%S").replace(tzinfo=CST)
            price, prev = float(f[3]), float(f[4])
            if not all(math.isfinite(x) and x > 0 for x in (price, prev)):
                continue
            if stamp.date() != now.date() or not 600 <= stamp.hour * 60 + stamp.minute <= 610:
                continue
            if not 0 <= (now - stamp).total_seconds() <= 180:
                continue
            result["indices"][symbol] = {"price": price, "prev_close": prev,
                "change_pct": round((price / prev - 1) * 100, 3),
                "quote_time": stamp.isoformat()}
        except (ValueError, IndexError):
            continue
    if set(result["indices"]) != set(SYMBOLS):
        result["reason"] = "missing or stale index quote; expected Tencent field[1]=symbol and field[30]=source timestamp"
        return result
    changes = [q["change_pct"] for q in result["indices"].values()]
    result["status"] = "ok"
    result["assessment"] = ("偏弱" if min(changes) <= -1 else
                            "偏强" if min(changes) >= 0.3 else "分歧或震荡")
    result["reason"] = "experimental index-only thresholds; not a buy signal"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    now = datetime.now(CST)
    raw = ""
    if now.weekday() < 5 and 600 <= now.hour * 60 + now.minute <= 610:
        try:
            request = Request("https://qt.gtimg.cn/q=" + ",".join(SYMBOLS),
                              headers={"User-Agent": "Mozilla/5.0", "Referer": "https://gu.qq.com/"})
            with urlopen(request, timeout=15) as response:
                raw = response.read().decode("gb18030")
        except (OSError, UnicodeError):
            pass
    result = evaluate(raw, datetime.now(CST))
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
