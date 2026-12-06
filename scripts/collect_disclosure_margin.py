import re
import math
import akshare as ak
import pandas as pd
from core import ROOT, atomic_json, load_json
def code(v):
    return str(v).strip().zfill(6)
def main():
    screen=load_json(ROOT/"screen.json",{})
    day=str(screen.get("asof") or screen.get("date") or "")[:10]
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",day):
        raise ValueError("Missing screen session")
    codes={code(r.get("code","")) for r in screen.get("rows",[])[:120]}
    for kind,fn in (("notices",lambda:ak.stock_notice_report(symbol="全部",date=day.replace("-",""))),("margin",lambda:ak.stock_margin_detail_sse(date=day.replace("-","")))):
        try:
            frame=fn()
            groups={}
            for r in frame.to_dict("records"):
                c=code(r.get("代码" if kind=="notices" else "标的证券代码",""))
                if c not in codes: continue
                if kind=="notices":
                    date=pd.Timestamp(r["公告日期"]).date().isoformat()
                    url=str(r["网址"])
                    if date!=day or not url.startswith("https://"): continue
                    item=dict(date=date,title=str(r["公告标题"]),category=str(r["公告类型"]),url=url)
                else:
                    date=pd.Timestamp(str(r["信用交易日期"])).date().isoformat()
                    if date!=day: continue
                    buy,repay,balance=(float(r[k]) for k in ("融资买入额","融资偿还额","融资余额"))
                    if not all(math.isfinite(v) and v>=0 for v in (buy,repay,balance)): continue
                    item=dict(date=date,buy=buy,repay=repay,balance=balance)
                groups.setdefault(c,[]).append(item)
            for c,records in groups.items():
                path=ROOT/kind/(c+".json")
                old=load_json(path,{}).get("records",[])
                merged={ (r["date"],r.get("title","")):r for r in old+records}
                atomic_json(path,dict(schema=1,code=c,records=sorted(merged.values(),key=lambda r:r["date"])[-100:]))
            print(kind,len(groups),flush=True)
        except Exception as exc:
            print(f"::warning::{kind}: {type(exc).__name__}; retained prior records",flush=True)
if __name__=="__main__": main()
