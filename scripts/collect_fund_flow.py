import argparse
import math
import re
import akshare as ak
import pandas as pd
from core import ROOT, atomic_json, load_json, now_cst
from mainboard_scope import is_mainboard_symbol

def collect(code):
    market="sh" if code.startswith("6") else "sz"
    if not re.fullmatch(r"[0-9]{6}",code) or not is_mainboard_symbol(market+"."+code):
        raise ValueError("Not mainboard")
    frame=ak.stock_fund_flow_individual_hist_em(symbol=code,market=market)
    fields={"主力净流入-净额":"main","大单净流入-净额":"large","超大单净流入-净额":"super"}
    rows=[]
    today=now_cst().date().isoformat()
    for r in frame.to_dict("records"):
        date=pd.Timestamp(r["日期"]).date().isoformat()
        values={v:float(r[k]) for k,v in fields.items()}
        if date<=today and all(math.isfinite(v) for v in values.values()):
            rows.append(dict(date=date,**values))
    rows=sorted(rows,key=lambda r:r["date"])[-20:]
    if len(rows)!=20 or len({r["date"] for r in rows})!=20:
        raise ValueError("Incomplete sessions")
    path=ROOT/"fund_flow"/(code+".json")
    old=load_json(path,{})
    if rows[-1]["date"]<old.get("asof",""):
        raise ValueError("Older than existing data")
    atomic_json(path,dict(schema=1,code=code,source="Eastmoney via AKShare",asof=rows[-1]["date"],records=rows))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--auto",action="store_true")
    p.add_argument("codes",nargs="*")
    a=p.parse_args()
    if a.auto:
        rows=load_json(ROOT/"screen.json",{}).get("rows",[])[:120]
        codes=list(dict.fromkeys(str(r.get("code","")) for r in rows))
        a.codes=sorted(codes,key=lambda c:load_json(ROOT/"fund_flow"/(c+".json"),{}).get("asof",""))[:5]
    if not 1<=len(a.codes)<=5:
        p.error("Batch must contain 1 to 5 codes")
    for code in a.codes:
        try:
            collect(code)
        except Exception as exc:
            print(f"::warning::Fund flow stopped at {code}: {type(exc).__name__}; retained previous data",flush=True)
            break
