from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


def normalize_billing(frame: pd.DataFrame) -> pd.DataFrame:
    df = frame.rename(columns=str.lower).copy()
    aliases = {
        "service_name": "service",
        "resource_group": "team",
        "linked_account": "account",
        "pretax_cost": "cost",
    }
    df = df.rename(columns={old: new for old, new in aliases.items() if old in df.columns})
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce").fillna(0)
    df["month"] = pd.to_datetime(df["date"], errors="coerce").dt.to_period("M").astype(str)
    df["team"] = df.get("team", "unknown")
    return df


def monthly_summary(frame: pd.DataFrame) -> pd.DataFrame:
    return (
        frame.groupby(["month", "provider", "team", "service"], dropna=False)
        .agg(cost=("cost", "sum"))
        .reset_index()
        .sort_values(["month", "cost"], ascending=[True, False])
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m cloud_spend_notebook.report <billing_csv>")
        return 2

    source = Path(sys.argv[1])
    summary = monthly_summary(normalize_billing(pd.read_csv(source)))
    output = source.with_name("monthly_cloud_spend.csv")
    summary.to_csv(output, index=False)
    print(f"wrote {len(summary)} rows to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
