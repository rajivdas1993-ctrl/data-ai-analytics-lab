# revenue-pulse

Daily sales-to-BI pipeline. It cleans order exports, applies a few practical business
rules, and writes a fact table shape that is easy to use from Power BI or Tableau.

```bash
python -m revenue_pulse.pipeline examples/sales.csv
```
