from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

from dd_pageindex.reader import DocumentIndex


DEFAULT_CLAUDE_MODEL = "claude-sonnet-4-5"

EXTRACTION_TOOL: dict[str, Any] = {
    "name": "record_due_diligence_extract",
    "description": "Record exact due diligence facts found in the provided page-indexed evidence.",
    "input_schema": {
        "type": "object",
        "properties": {
            "company_name": {"type": "string"},
            "transaction_overview": {"type": "string"},
            "financials": {
                "type": "object",
                "properties": {
                    "revenue": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "ebitda": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "debt": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "working_capital": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                },
                "additionalProperties": False,
            },
            "legal": {
                "type": "object",
                "properties": {
                    "material_contracts": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "litigation": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "compliance_gaps": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "licenses": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                },
                "additionalProperties": False,
            },
            "tax": {
                "type": "object",
                "properties": {
                    "filings": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "exposures": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                },
                "additionalProperties": False,
            },
            "commercial": {
                "type": "object",
                "properties": {
                    "customers": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "pipeline": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "competition": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                },
                "additionalProperties": False,
            },
            "technology": {
                "type": "object",
                "properties": {
                    "systems": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "security": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                    "intellectual_property": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
                },
                "additionalProperties": False,
            },
            "risks": {"type": "array", "items": {"$ref": "#/$defs/fact"}},
            "missing_information": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "company_name",
            "transaction_overview",
            "financials",
            "legal",
            "tax",
            "commercial",
            "technology",
            "risks",
            "missing_information",
        ],
        "$defs": {
            "fact": {
                "type": "object",
                "properties": {
                    "value": {"type": "string"},
                    "source_section": {"type": "string"},
                    "source_page": {"type": "integer"},
                    "evidence": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                },
                "required": ["value", "source_section", "source_page", "evidence", "confidence"],
                "additionalProperties": False,
            }
        },
        "additionalProperties": False,
    },
}


def extract_exact_data_with_claude(
    index: DocumentIndex,
    model: str | None = None,
    max_tokens: int = 3000,
) -> dict[str, Any]:
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise RuntimeError("Claude extraction requires ANTHROPIC_API_KEY.")

    try:
        from anthropic import Anthropic
    except ImportError as exc:
        raise RuntimeError("Claude extraction requires anthropic. Run: pip install -r requirements.txt") from exc

    client = Anthropic(api_key=api_key)
    message = client.messages.create(
        model=model or os.environ.get("CLAUDE_MODEL", DEFAULT_CLAUDE_MODEL),
        max_tokens=max_tokens,
        tools=[EXTRACTION_TOOL],
        tool_choice={"type": "tool", "name": "record_due_diligence_extract"},
        system=(
            "You extract exact due diligence data from page-indexed evidence. "
            "Use only the supplied evidence. Do not infer values that are not stated. "
            "Every fact must include its source section, source page, and short evidence text."
        ),
        messages=[
            {
                "role": "user",
                "content": (
                    "Extract structured due diligence facts from this page-indexed section evidence. "
                    "Return missing items in missing_information instead of guessing.\n\n"
                    f"{json.dumps(compact_index(index), indent=2)}"
                ),
            }
        ],
    )

    for block in message.content:
        if getattr(block, "type", "") == "tool_use" and getattr(block, "name", "") == EXTRACTION_TOOL["name"]:
            return dict(block.input)

    raise RuntimeError("Claude did not return the expected due diligence extraction tool output.")


def compact_index(index: DocumentIndex) -> dict[str, Any]:
    return {
        "file_name": index.file_name,
        "page_count": index.page_count,
        "reader": index.reader,
        "sections": [
            {
                "section": section.section,
                "pages": section.pages,
                "score": section.score,
                "summary": section.summary,
                "excerpts": section.excerpts,
            }
            for section in index.sections
        ],
        "page_headings": index.page_headings,
    }


def combine_index_and_extract(index: DocumentIndex, exact_data: dict[str, Any]) -> dict[str, Any]:
    return {
        "index": asdict(index),
        "exact_data": exact_data,
    }


def write_exact_output(index: DocumentIndex, exact_data: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(index.file_name).stem
    output_path = output_dir / f"{stem}_exact_data.json"
    output_path.write_text(json.dumps(combine_index_and_extract(index, exact_data), indent=2), encoding="utf-8")
