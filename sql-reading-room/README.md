# sql-reading-room

SQL explainer for BI teams. Paste a query, get a plain-English readout plus a few
performance warnings before it reaches Snowflake.

```bash
python -m sql_reading_room.explain "select * from orders"
```
