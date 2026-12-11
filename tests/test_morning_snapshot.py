import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from morning_snapshot import CST, evaluate


def quote(symbol, price=101, stamp="20261208100500"):
    fields = [""] * 35
    fields[1] = symbol[2:]
    fields[2] = str(price)
    fields[3] = "100"
    fields[30] = stamp
    return 'v_' + symbol + '="' + "~".join(fields) + '";'


def now(hour=10, minute=6, day=8):
    return datetime(2026, 12, day, hour, minute, tzinfo=CST)


def pair(a=101, b=101, stamp="20261208100500"):
    return quote("sh000001", a, stamp) + quote("sz399001", b, stamp)


def test_strong():
    r = evaluate(pair(), now())
    assert r["status"] == "ok"
    assert r["assessment"] == "偏强"


def test_weak():
    assert evaluate(pair(98, 101), now())["assessment"] == "偏弱"


def test_mixed():
    assert evaluate(pair(100, 101), now())["assessment"] == "分歧或震荡"


def test_previous_day():
    assert evaluate(pair(stamp="20261207100500"), now())["status"] == "unavailable"


def test_stale():
    assert evaluate(pair(stamp="20261208100000"), now())["status"] == "unavailable"


def test_future():
    assert evaluate(pair(stamp="20261208100700"), now())["status"] == "unavailable"


def test_missing():
    assert evaluate(quote("sh000001"), now())["status"] == "unavailable"


def test_invalid():
    assert evaluate(pair(float("nan"), 101), now())["status"] == "unavailable"


def test_late():
    assert evaluate(pair(), now(10, 11))["status"] == "unavailable"


def test_weekend():
    assert evaluate(pair(), now(day=6))["status"] == "unavailable"


def test_rejects_wrong_symbol_field():
    raw = pair().replace("~000001~", "~999999~", 1)
    assert evaluate(raw, now())["status"] == "unavailable"
