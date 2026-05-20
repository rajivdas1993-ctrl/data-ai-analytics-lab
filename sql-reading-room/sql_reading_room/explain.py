from __future__ import annotations

import os
import sys

import sqlparse


def local_lint(sql: str) -> list[str]:
    lowered = sql.lower()
    warnings: list[str] = []
    if "select *" in lowered:
        warnings.append("SELECT * can make BI extracts slower and less stable.")
    if " cross join " in lowered:
        warnings.append("CROSS JOIN found. Check that the row explosion is intentional.")
    if " where " not in lowered:
        warnings.append("No WHERE clause found. Fine for small tables, risky for large facts.")
    return warnings


def explain_with_prompt(sql: str) -> str:
    formatted = sqlparse.format(sql, reindent=True, keyword_case="upper")
    provider = os.getenv("AI_PROVIDER", "local")
    if provider == "local":
        return f"Local summary: this query has {len(sqlparse.parse(sql))} statement(s).\n\n{formatted}"

    return (
        "Send this prompt to GPT or Claude:\n"
        "Explain the business purpose of this SQL, then list joins, filters, aggregations, "
        f"and performance risks.\n\nSQL:\n{formatted}"
    )


def main() -> int:
    sql = " ".join(sys.argv[1:]).strip()
    if not sql:
        print("usage: python -m sql_reading_room.explain '<sql>'")
        return 2

    print(explain_with_prompt(sql))
    for warning in local_lint(sql):
        print(f"- {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
