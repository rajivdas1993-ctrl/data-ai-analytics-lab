from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


def clean_sales(frame: pd.DataFrame) -> pd.DataFrame:
    df = frame.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce").dt.date
    df["net_amount"] = pd.to_numeric(df["net_amount"], errors="coerce").fillna(0)
    df["region"] = df["region"].fillna("Unassigned").str.strip().str.title()
    df = df[df["order_date"].notna()]
    df = df[df["net_amount"] >= 0]
    return df


def build_daily_revenue(frame: pd.DataFrame) -> pd.DataFrame:
    group_cols = ["order_date", "region", "channel"]
    daily = (
        frame.groupby(group_cols, dropna=False)
        .agg(orders=("order_id", "nunique"), revenue=("net_amount", "sum"))
        .reset_index()
    )
    daily["average_order_value"] = (daily["revenue"] / daily["orders"]).round(2)
    return daily.sort_values(group_cols)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m revenue_pulse.pipeline <sales_csv>")
        return 2

    source = Path(sys.argv[1])
    sales = clean_sales(pd.read_csv(source))
    result = build_daily_revenue(sales)
    output = source.with_name("daily_revenue.parquet")
    result.to_parquet(output, index=False)
    print(f"wrote {len(result)} BI rows to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
