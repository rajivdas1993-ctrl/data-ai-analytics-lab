from __future__ import annotations

import os
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, UploadFile

from dd_pageindex.llm_extract import combine_index_and_extract, extract_exact_data_with_claude, write_exact_output
from dd_pageindex.reader import (
    SUPPORTED_DOCUMENT_SUFFIXES,
    ReaderConfig,
    build_index,
    write_outputs,
)


app = FastAPI(
    title="Due Diligence PageIndex API",
    description="Vectorless due diligence section extraction with optional Azure Document Intelligence OCR.",
    version="0.1.0",
)


ReaderMode = Literal["local", "azure", "auto"]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/sections")
async def extract_sections(
    file: UploadFile = File(...),
    reader: ReaderMode = Query(default="local"),
    azure_model: str = Query(default="prebuilt-layout"),
    persist_outputs: bool = Query(default=False),
    output_dir: str = Query(default="output"),
) -> dict[str, object]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_DOCUMENT_SUFFIXES:
        supported = ", ".join(sorted(SUPPORTED_DOCUMENT_SUFFIXES))
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{suffix}'. Use one of: {supported}")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    config = ReaderConfig(
        reader=reader,
        azure_model=azure_model,
        azure_endpoint=os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", ""),
        azure_key=os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_KEY", ""),
    )

    with TemporaryDirectory() as temp_dir:
        safe_name = safe_filename(file.filename or f"document{suffix}")
        document_path = Path(temp_dir) / safe_name
        document_path.write_bytes(contents)

        try:
            index = build_index(document_path, config)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if persist_outputs:
            write_outputs(index, Path(output_dir))

        return asdict(index)


@app.post("/extract")
async def extract_exact_data(
    file: UploadFile = File(...),
    reader: ReaderMode = Query(default="local"),
    azure_model: str = Query(default="prebuilt-layout"),
    claude_model: str = Query(default="claude-sonnet-4-5"),
    persist_outputs: bool = Query(default=False),
    output_dir: str = Query(default="output"),
) -> dict[str, object]:
    index = await extract_sections(
        file=file,
        reader=reader,
        azure_model=azure_model,
        persist_outputs=persist_outputs,
        output_dir=output_dir,
    )

    try:
        document_index = document_index_from_dict(index)
        exact_data = extract_exact_data_with_claude(document_index, model=claude_model)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if persist_outputs:
        write_exact_output(document_index, exact_data, Path(output_dir))

    return combine_index_and_extract(document_index, exact_data)


def document_index_from_dict(payload: dict[str, object]):
    from dd_pageindex.reader import DocumentIndex, SectionExtract

    sections = [
        SectionExtract(
            section=str(section["section"]),
            pages=[int(page) for page in section["pages"]],
            score=int(section["score"]),
            summary=str(section["summary"]),
            excerpts=[str(excerpt) for excerpt in section["excerpts"]],
        )
        for section in payload["sections"]
    ]
    return DocumentIndex(
        file_name=str(payload["file_name"]),
        page_count=int(payload["page_count"]),
        reader=str(payload["reader"]),
        sections=sections,
        page_headings={int(page): [str(heading) for heading in headings] for page, headings in payload["page_headings"].items()},
    )


def safe_filename(name: str) -> str:
    safe = "".join(character if character.isalnum() or character in "._-" else "_" for character in name)
    return safe.strip("._") or "document.txt"
