from __future__ import annotations

import csv
import os
import sys
from dataclasses import dataclass
from pathlib import Path


REQUIRED_COLUMNS = {"order_id", "order_date", "customer_id", "net_amount"}


@dataclass
class LoadReport:
    file_name: str
    row_count: int
    missing_columns: set[str]

    @property
    def ok(self) -> bool:
        return not self.missing_columns and self.row_count > 0


def inspect_csv(path: Path) -> LoadReport:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        row_count = sum(1 for _ in reader)

    return LoadReport(
        file_name=path.name,
        row_count=row_count,
        missing_columns=REQUIRED_COLUMNS - headers,
    )


def build_copy_sql(stage_name: str, table_name: str, file_name: str) -> str:
    return f"""
copy into {table_name}
from @{stage_name}/{file_name}
file_format = (type = csv skip_header = 1 field_optionally_enclosed_by = '"')
on_error = continue;
""".strip()


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m snowflake_landfall.loader <csv_path>")
        return 2

    csv_path = Path(sys.argv[1])
    report = inspect_csv(csv_path)

    if not report.ok:
        print(f"Rejected {report.file_name}: missing={sorted(report.missing_columns)} rows={report.row_count}")
        return 1

    table_name = os.getenv("TARGET_TABLE", "RAW_ORDERS")
    stage_name = os.getenv("TARGET_STAGE", "LOAD_STAGE")
    print(f"Validated {report.file_name}: {report.row_count} rows")
    print(build_copy_sql(stage_name, table_name, report.file_name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
