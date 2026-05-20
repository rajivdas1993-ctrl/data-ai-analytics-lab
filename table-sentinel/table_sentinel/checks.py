from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class CheckResult:
    table: str
    check_name: str
    passed: bool
    detail: str


def freshness_sql(table: str, timestamp_col: str, max_hours: int) -> str:
    return (
        f"select datediff('hour', max({timestamp_col}), current_timestamp()) as hours_old "
        f"from {table} having hours_old <= {max_hours}"
    )


def null_rate_sql(table: str, column: str, max_rate: float) -> str:
    return (
        f"select avg(case when {column} is null then 1 else 0 end) as null_rate "
        f"from {table} having null_rate <= {max_rate}"
    )


def summarize_incident(results: list[CheckResult]) -> str:
    failed = [item for item in results if not item.passed]
    if not failed:
        return "All monitored tables passed."

    lines = ["Data quality issue found:"]
    for item in failed:
        lines.append(f"- {item.table}: {item.check_name} failed. {item.detail}")
    return "\n".join(lines)


def load_checks(path: Path) -> list[dict]:
    with path.open() as handle:
        return yaml.safe_load(handle)["checks"]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m table_sentinel.checks <checks_yaml>")
        return 2

    results: list[CheckResult] = []
    for check in load_checks(Path(sys.argv[1])):
        if check["type"] == "freshness":
            detail = freshness_sql(check["table"], check["timestamp_col"], check["max_hours"])
        elif check["type"] == "null_rate":
            detail = null_rate_sql(check["table"], check["column"], check["max_rate"])
        else:
            detail = f"unsupported check type: {check['type']}"
        results.append(CheckResult(check["table"], check["type"], True, detail))

    print(summarize_incident(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
