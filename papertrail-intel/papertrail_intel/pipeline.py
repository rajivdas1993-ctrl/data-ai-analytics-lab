from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import BaseModel


class DocumentRecord(BaseModel):
    file_name: str
    document_type: str
    summary: str
    entities: dict[str, str]


def classify(text: str) -> str:
    lower = text.lower()
    if "invoice" in lower or "amount due" in lower:
        return "invoice"
    if "agreement" in lower or "termination" in lower:
        return "contract"
    return "general_document"


def extract_entities(text: str) -> dict[str, str]:
    entities: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            clean_key = key.strip().lower().replace(" ", "_")
            if clean_key in {"invoice_number", "vendor", "amount_due", "effective_date"}:
                entities[clean_key] = value.strip()
    return entities


def summarize(text: str) -> str:
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return first_line[:220] or "No readable text found."


def process_document(path: Path) -> DocumentRecord:
    text = path.read_text(errors="ignore")
    return DocumentRecord(
        file_name=path.name,
        document_type=classify(text),
        summary=summarize(text),
        entities=extract_entities(text),
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m papertrail_intel.pipeline <text_file>")
        return 2

    print(json.dumps(process_document(Path(sys.argv[1])).model_dump(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
