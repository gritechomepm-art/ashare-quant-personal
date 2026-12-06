"""Collect published quarterly financial fields, independently of strategy."""
import argparse
import math
import re
import baostock as bs
from core import ROOT, atomic_json, now_cst, load_json
from probe_baostock import checked_frame
from mainboard_scope import is_mainboard_symbol

def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

def collect(codes):
    today = now_cst().date()
    asof = today.isoformat()
    login = bs.login()
    if login.error_code != "0":
        raise RuntimeError("BaoStock login failed")
    try:
        for code in codes:
            if not re.fullmatch(r"\d{6}", code):
                raise ValueError("Invalid code")
            full = ("sh." if code.startswith("6") else "sz.") + code
            if not is_mainboard_symbol(full):
                raise ValueError("Not mainboard: " + code)
            records = {}
            for offset in range(8):
                period = today.year * 4 + (today.month - 1) // 3 - offset
                year, quarter = period // 4, period % 4 + 1
                for label, query, fields in (
                    ("profit", bs.query_profit_data, ("netProfit", "MBRevenue")),
                    ("growth", bs.query_growth_data, ("YOYNI", "YOYPNI")),
                    ("cashflow", bs.query_cash_flow_data, ("CFOToOR", "CFOToNP", "CFOToGr", "CAToAsset")),
                ):
                    frame = checked_frame(query(code=full, year=year, quarter=quarter), label)
                    for row in frame.to_dict("records"):
                        pub, stat = str(row.get("pubDate", "")), str(row.get("statDate", ""))
                        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stat) or not stat <= pub <= asof:
                            continue
                        key = (stat, label, pub)
                        records[key] = {"statDate": stat, "pubDate": pub, "type": label,
                                        **{f: number(row.get(f)) for f in fields}}
            dividends = {}
            for year in (today.year - 1, today.year):
                frame = checked_frame(bs.query_dividend_data(code=full, year=str(year), yearType="operate"), "dividend")
                for row in frame.to_dict("records"):
                    day = str(row.get("dividOperateDate", ""))
                    pay = str(row.get("dividPayDate", ""))
                    cash = number(row.get("dividCashPsBeforeTax"))
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", pay) and day <= asof and pay <= asof and cash is not None and cash >= 0:
                        dividends[(day, pay, cash)] = {"date": day, "payDate": pay, "cash": cash}
            if records:
                atomic_json(ROOT / "financials" / (code + ".json"), {
                    "schema": 1, "code": code, "asof": asof,
                    "source": "BaoStock profit / growth / cash flow / dividend",
                    "dividends": list(dividends.values()), "dividendAsOf": asof,
                    "records": [records[k] for k in sorted(records, reverse=True)]})
    finally:
        bs.logout()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("codes", nargs="*")
    parser.add_argument("--auto", action="store_true")
    args = parser.parse_args()
    if args.auto:
        screen = load_json(ROOT / "screen.json", {})
        candidates = [str(r.get("code", "")) for r in screen.get("rows", [])
                      if r.get("entry_signal") is True]
        candidates += [str(r.get("code", "")) for r in screen.get("rows", [])[:120]]
        candidates = list(dict.fromkeys(c for c in candidates if re.fullmatch(r"\d{6}", c)))
        watch = {str(r.get("code", "")) for r in screen.get("rows", []) if r.get("entry_signal") is True}
        def priority(code):
            doc = load_json(ROOT / "financials" / (code + ".json"), {})
            date = str(doc.get("asof", ""))
            return (0 if code in watch and not date else 1, date)
        args.codes = sorted(candidates, key=priority)[:10]
    if not args.codes:
        parser.error("No eligible symbols")
    if len(args.codes) > 10:
        parser.error("Maximum 10 codes per pilot run")
    collect(list(dict.fromkeys(args.codes)))
