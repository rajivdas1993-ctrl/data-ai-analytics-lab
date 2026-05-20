# table-sentinel

Snowflake data quality monitor. It checks freshness, null rates, duplicates, and row
count movement, then prepares a short incident note for Slack or email.

```bash
python -m table_sentinel.checks examples/checks.yml
```
