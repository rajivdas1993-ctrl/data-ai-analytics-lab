from __future__ import annotations

import sys
from pathlib import Path

import yaml
from jinja2 import Template


SQL_TEMPLATE = Template(
    """
create or replace view {{ view_name }} as
select
  {{ grain | join(',\n  ') }},
{% for metric in metrics %}
  {{ metric.expression }} as {{ metric.name }}{{ "," if not loop.last else "" }}
{% endfor %}
from {{ source }}
group by {{ grain | join(', ') }};
""".strip()
)


def compile_metric_view(definition: dict) -> str:
    return SQL_TEMPLATE.render(**definition)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m metric_foundry.compile <metric_yaml>")
        return 2

    with Path(sys.argv[1]).open() as handle:
        definition = yaml.safe_load(handle)
    print(compile_metric_view(definition))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
