# warehouse-runner

Production-style ELT runner for Snowflake. Jobs are described in YAML, then the runner
handles staging, copy SQL, retries, and audit records.

```bash
python -m warehouse_runner.run jobs/orders.yml
```
