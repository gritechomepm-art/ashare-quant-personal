"""Read-only pilot; never publishes unverified financial data."""
import akshare as ak

def main():
    for code in ("SH600480", "SZ002532", "SH600089"):
        for name in ("stock_profit_sheet_by_report_em",
                     "stock_profit_sheet_by_quarterly_em",
                     "stock_cash_flow_sheet_by_report_em"):
            frame = getattr(ak, name)(symbol=code)
            if frame.empty:
                raise RuntimeError(f"{code} {name}: empty response")
            print(code, name, "rows", len(frame), "columns", list(frame.columns), flush=True)
            print(frame.head(2).to_json(orient="records", force_ascii=False, date_format="iso"), flush=True)

if __name__ == "__main__":
    main()
