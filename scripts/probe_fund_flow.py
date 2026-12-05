import akshare as ak
import pandas as pd

def main():
    import inspect
    print(ak.__version__, inspect.signature(ak.stock_fund_flow_individual_hist_em), flush=True)
    for code in ("600480", "002532", "600089"):
        frame = ak.stock_fund_flow_individual_hist_em(symbol=code, market="sh" if code.startswith("6") else "sz")
        fields = ["日期", "主力净流入-净额", "大单净流入-净额", "超大单净流入-净额"]
        assert set(fields).issubset(frame.columns), list(frame.columns)
        data = frame[fields].copy()
        data["日期"] = pd.to_datetime(data["日期"], errors="raise")
        assert not data["日期"].duplicated().any()
        data = data.sort_values("日期").tail(20)
        assert len(data) == 20
        for field in fields[1:]:
            data[field] = pd.to_numeric(data[field], errors="raise")
            assert data[field].notna().all()
        print(code, data.to_json(orient="records", date_format="iso", force_ascii=False), flush=True)

if __name__ == "__main__":
    main()
