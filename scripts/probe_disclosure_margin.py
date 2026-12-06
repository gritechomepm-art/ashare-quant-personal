import akshare as ak
import inspect
for name in ("stock_notice_report","stock_margin_detail_sse","stock_margin_detail_szse"):
    fn=getattr(ak,name,None)
    print(name,inspect.signature(fn) if fn else "UNAVAILABLE",flush=True)
    if fn is None:
        continue
    try:
        params=inspect.signature(fn).parameters
        kwargs={}
        for key in ("date","start_date","end_date"):
            if key in params:
                kwargs[key]="20261204"
        if "symbol" in params:
            kwargs["symbol"]="全部"
        frame=fn(**kwargs)
        print(name,"rows",len(frame),"columns",list(frame.columns),flush=True)
        print(frame.head(2).to_json(orient="records",force_ascii=False,date_format="iso"),flush=True)
    except Exception as exc:
        print(name,type(exc).__name__,str(exc)[:300],flush=True)
