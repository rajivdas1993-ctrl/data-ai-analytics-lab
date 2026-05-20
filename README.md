# Data, BI, and AI Engineering Lab

This folder is a set of Python-first project repos for a DE / BI / AI portfolio.

The naming is intentionally closer to real internal tools than tutorial folders. Each
project has a small working core, clear extension points, and a practical use case.

## Simple projects

| Repo | Use case |
| --- | --- |
| `snowflake-landfall` | Load CSV files into Snowflake with simple checks and load logging. |
| `revenue-pulse` | Turn daily sales exports into clean BI-ready revenue tables. |
| `sql-reading-room` | Explain SQL queries in plain English and call out risky patterns. |
| `review-lens` | Enrich customer feedback with sentiment and topic tags. |
| `cloud-spend-notebook` | Summarize AWS/Azure billing exports for monthly cost reporting. |
| `email-digest` | Read emails, categorize them, create tabular extracts, and file attachments by category. |
| `due-diligence-pageindex` | Read multipage diligence files and extract section evidence without a vector DB. |

## Production-style projects

| Repo | Use case |
| --- | --- |
| `warehouse-runner` | Config-driven ELT runner for Snowflake loads, retries, and audit events. |
| `table-sentinel` | Data quality checks with AI-written incident summaries. |
| `metric-foundry` | YAML metric definitions compiled into BI-ready Snowflake SQL. |
| `papertrail-intel` | Document extraction, classification, summarization, and entity capture. |
| `query-copilot` | Natural-language analytics assistant that generates Snowflake SQL safely. |

## Notes

- Keep secrets in environment variables or `.env` files that are not committed.
- The AI clients are deliberately wrapped in small adapters so GPT/Claude can be
  swapped without rewriting the project.
- Most scripts include a small local demo path so the repo can be reviewed without
  live cloud credentials.
