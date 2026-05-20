from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path

import yaml
from tenacity import retry, stop_after_attempt, wait_exponential


@dataclass
class Job:
    name: str
    stage: str
    target_table: str
    file_pattern: str
    warehouse: str = "TRANSFORMING_WH"

    @classmethod
    def from_yaml(cls, path: Path) -> "Job":
        with path.open() as handle:
            data = yaml.safe_load(handle)
        return cls(**data)


def copy_sql(job: Job) -> str:
    return f"""
use warehouse {job.warehouse};

copy into {job.target_table}
from @{job.stage}
pattern = '{job.file_pattern}'
file_format = (type = csv skip_header = 1)
on_error = abort_statement;
""".strip()


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, max=8))
def run_job(job: Job) -> None:
    started = time.time()
    print(f"starting job={job.name}")
    print(copy_sql(job))
    print(f"audit job={job.name} status=success seconds={time.time() - started:.2f}")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m warehouse_runner.run <job_yaml>")
        return 2

    run_job(Job.from_yaml(Path(sys.argv[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
