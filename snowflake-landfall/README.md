# snowflake-landfall

Small CSV-to-Snowflake loader. The practical use case is boring in the good way:
analysts drop a CSV in cloud storage, this validates the shape, stages it, and records
what happened.

## Run locally

```bash
python -m snowflake_landfall.loader examples/orders.csv
```

Set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_DATABASE`,
`SNOWFLAKE_SCHEMA`, and `SNOWFLAKE_WAREHOUSE` before using the live Snowflake path.
