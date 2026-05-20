from __future__ import annotations

import re
import sys

import sqlparse


ALLOWED_TABLES = {
    "sales": "MART.FACT_ORDERS",
    "customers": "MART.DIM_CUSTOMER",
}


def draft_sql(question: str) -> str:
    q = question.lower()
    if "region" in q and ("sales" in q or "revenue" in q):
        return """
select
  region,
  sum(net_amount) as revenue
from MART.FACT_ORDERS
where order_date >= dateadd(month, -1, current_date())
group by region
order by revenue desc
""".strip()

    return """
select
  order_date,
  sum(net_amount) as revenue
from MART.FACT_ORDERS
where order_date >= dateadd(day, -30, current_date())
group by order_date
order by order_date
""".strip()


def guard_sql(sql: str) -> list[str]:
    lowered = sql.lower()
    problems: list[str] = []
    if not lowered.lstrip().startswith("select"):
        problems.append("Only SELECT statements are allowed.")
    if re.search(r"\b(delete|update|merge|drop|alter|insert)\b", lowered):
        problems.append("Statement contains a write or DDL keyword.")
    for table in re.findall(r"\bfrom\s+([a-zA-Z0-9_.]+)", lowered):
        if table.upper() not in ALLOWED_TABLES.values():
            problems.append(f"Table is not allow-listed: {table}")
    return problems


def explain(sql: str) -> str:
    formatted = sqlparse.format(sql, reindent=True, keyword_case="upper")
    return f"Draft SQL:\n{formatted}\n\nRun mode: review first, execute only after analyst approval."


def main() -> int:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        print("usage: python -m query_copilot.ask '<business question>'")
        return 2

    sql = draft_sql(question)
    problems = guard_sql(sql)
    if problems:
        print("SQL blocked:")
        for problem in problems:
            print(f"- {problem}")
        return 1

    print(explain(sql))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
