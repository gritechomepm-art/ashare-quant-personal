import argparse
import math
import akshare as ak
from core import ROOT, atomic_json, now_cst

SOURCES = (
    ("em_profit", ak.stock_profit_sheet_by_report_em, ("TOTAL_OPERATE_INCOME","TOTAL_OPERATE_INCOME_YOY","PARENT_NETPROFIT","PARENT_NETPROFIT_YOY","DEDUCT_PARENT_NETPROFIT","DEDUCT_PARENT_NETPROFIT_YOY")),
    ("em_quarter", ak.stock_profit_sheet_by_quarterly_em, ("PARENT_NETPROFIT",)),
    ("em_cash", ak.stock_cash_flow_sheet_by_report_em, ("NETCASH_OPERATE","NETCASH_OPERATE_YOY")),
)
def num(v):
    try:
        v=float(v)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError):
        return None

def collect(code):
    asof=now_cst().date().isoformat()
    records=[]
    for kind,fn,fields in SOURCES:
        frame=fn(symbol=("SH" if code.startswith("6") else "SZ")+code)
        assert set(fields).issubset(frame.columns), kind
        rows=[]
        for r in frame.to_dict("records"):
            stat,pub,updated=(str(r.get(k,""))[:10] for k in ("REPORT_DATE","NOTICE_DATE","UPDATE_DATE"))
            if not (len(stat)==len(pub)==len(updated)==10 and stat<=pub<=asof and stat<=updated<=asof and str(r.get("SECURITY_CODE"))==code and r.get("CURRENCY")=="CNY"):
                continue
            rows.append(dict(type=kind,statDate=stat,pubDate=max(pub,updated),**{k:num(r.get(k)) for k in fields}))
        assert rows and any(all(r[k] is not None for k in fields) for r in rows), kind
        records.extend(sorted(rows,key=lambda r:(r["statDate"],r["pubDate"]),reverse=True)[:8])
    atomic_json(ROOT/"financial_em"/(code+".json"),dict(schema=1,code=code,asof=asof,source="Eastmoney via AKShare",records=records))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("codes",nargs="+")
    args=p.parse_args()
    for code in args.codes:
        assert len(code)==6 and code.isdigit()
        collect(code)
