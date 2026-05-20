from __future__ import annotations

import csv
import json
import os
import re
from argparse import ArgumentParser
from dataclasses import asdict, dataclass, field
from pathlib import Path


AZURE_DOCUMENT_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
LOCAL_DOCUMENT_SUFFIXES = {".txt", ".md", ".pdf"}
SUPPORTED_DOCUMENT_SUFFIXES = LOCAL_DOCUMENT_SUFFIXES | AZURE_DOCUMENT_SUFFIXES
PAGE_SEPARATOR = "\n---PAGE---\n"

SECTION_KEYWORDS: dict[str, set[str]] = {
    "executive_summary": {
        "executive summary",
        "investment highlights",
        "transaction overview",
        "key findings",
        "summary",
    },
    "corporate": {
        "corporate",
        "company overview",
        "ownership",
        "capitalization",
        "subsidiaries",
        "governance",
        "board",
    },
    "financial": {
        "financial",
        "revenue",
        "ebitda",
        "balance sheet",
        "cash flow",
        "debt",
        "working capital",
        "audit",
    },
    "legal": {
        "legal",
        "contracts",
        "litigation",
        "regulatory",
        "compliance",
        "material agreements",
        "licenses",
    },
    "tax": {
        "tax",
        "vat",
        "gst",
        "transfer pricing",
        "returns",
        "assessment",
    },
    "people": {
        "employees",
        "hr",
        "human resources",
        "compensation",
        "benefits",
        "management",
        "headcount",
    },
    "commercial": {
        "commercial",
        "customers",
        "sales",
        "pipeline",
        "market",
        "competition",
        "pricing",
    },
    "operations": {
        "operations",
        "supply chain",
        "facilities",
        "inventory",
        "vendors",
        "manufacturing",
        "logistics",
    },
    "technology": {
        "technology",
        "systems",
        "software",
        "security",
        "data",
        "infrastructure",
        "cyber",
    },
    "intellectual_property": {
        "intellectual property",
        "ip",
        "patents",
        "trademarks",
        "copyright",
        "trade secrets",
    },
    "esg": {
        "esg",
        "environmental",
        "social",
        "sustainability",
        "health and safety",
        "hse",
    },
    "risks": {
        "risk",
        "risks",
        "red flag",
        "concern",
        "exposure",
        "issue",
        "dependency",
        "contingency",
    },
}

HEADING_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\d+(?:\.\d+)*[.)]?\s+)?([A-Z][A-Za-z0-9&/,()' -]{2,90})\s*:?\s*$"
)
PAGE_BREAK_RE = re.compile(r"\n\s*(?:---PAGE---|\f)\s*\n", re.I)


@dataclass
class Page:
    number: int
    text: str
    headings: list[str] = field(default_factory=list)


@dataclass
class SectionHit:
    section: str
    page: int
    score: int
    heading: str
    excerpt: str


@dataclass
class SectionExtract:
    section: str
    pages: list[int]
    score: int
    summary: str
    excerpts: list[str]


@dataclass
class DocumentIndex:
    file_name: str
    page_count: int
    reader: str
    sections: list[SectionExtract]
    page_headings: dict[int, list[str]]


@dataclass
class ReaderConfig:
    reader: str = "local"
    azure_model: str = "prebuilt-layout"
    azure_endpoint: str = ""
    azure_key: str = ""


def read_document(path: Path, config: ReaderConfig) -> str:
    suffix = path.suffix.lower()
    if should_use_azure(path, config):
        return read_with_azure_document_intelligence(path, config)
    if suffix == ".pdf":
        return read_pdf(path)
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError(f"Unsupported file type: {suffix}. Use .txt, .md, or .pdf.")


def read_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("PDF support requires pypdf. Run: pip install -r requirements.txt") from exc

    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return PAGE_SEPARATOR.join(pages)


def should_use_azure(path: Path, config: ReaderConfig) -> bool:
    if config.reader == "local":
        return False
    if config.reader == "azure":
        return path.suffix.lower() in AZURE_DOCUMENT_SUFFIXES
    if config.reader == "auto":
        return path.suffix.lower() in AZURE_DOCUMENT_SUFFIXES and has_azure_credentials(config)
    raise ValueError(f"Unknown reader: {config.reader}")


def has_azure_credentials(config: ReaderConfig) -> bool:
    endpoint = config.azure_endpoint or os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", "")
    key = config.azure_key or os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_KEY", "")
    return bool(endpoint and key)


def read_with_azure_document_intelligence(path: Path, config: ReaderConfig) -> str:
    endpoint = config.azure_endpoint or os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", "")
    key = config.azure_key or os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_KEY", "")
    if not endpoint or not key:
        raise RuntimeError(
            "Azure reader requires AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT and "
            "AZURE_DOCUMENT_INTELLIGENCE_KEY."
        )

    try:
        from azure.ai.documentintelligence import DocumentIntelligenceClient
        from azure.core.credentials import AzureKeyCredential
    except ImportError as exc:
        raise RuntimeError(
            "Azure reader requires azure-ai-documentintelligence. "
            "Run: pip install -r requirements.txt"
        ) from exc

    client = DocumentIntelligenceClient(endpoint=endpoint, credential=AzureKeyCredential(key))
    with path.open("rb") as handle:
        poller = client.begin_analyze_document(config.azure_model, body=handle)
    result = poller.result()

    pages = []
    for page in result.pages or []:
        lines = [line.content for line in page.lines or [] if line.content]
        pages.append("\n".join(lines))

    if pages:
        return PAGE_SEPARATOR.join(pages)

    # Some model outputs expose full content even when page line objects are sparse.
    return getattr(result, "content", "") or ""


def split_pages(text: str, words_per_page: int = 550) -> list[Page]:
    explicit_pages = [part.strip() for part in PAGE_BREAK_RE.split(text) if part.strip()]
    raw_pages = explicit_pages or chunk_words(text, words_per_page)

    pages: list[Page] = []
    for index, page_text in enumerate(raw_pages, start=1):
        pages.append(Page(number=index, text=page_text, headings=find_headings(page_text)))
    return pages


def chunk_words(text: str, words_per_page: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]

    return [
        " ".join(words[index : index + words_per_page])
        for index in range(0, len(words), words_per_page)
    ]


def find_headings(text: str) -> list[str]:
    headings: list[str] = []
    for line in text.splitlines():
        clean = line.strip()
        if len(clean.split()) > 12:
            continue
        match = HEADING_RE.match(clean)
        if match:
            heading = match.group(1).strip()
            if heading.lower() not in {"page", "table", "figure"}:
                headings.append(heading)
    return headings


def score_section(page: Page, section: str, keywords: set[str]) -> tuple[int, str]:
    lower_text = page.text.lower()
    heading_text = " ".join(page.headings).lower()
    score = 0
    best_heading = ""

    for keyword in keywords:
        text_hits = count_keyword(lower_text, keyword)
        heading_hits = count_keyword(heading_text, keyword)
        score += text_hits + (heading_hits * 4)
        if heading_hits and not best_heading:
            best_heading = next(
                (heading for heading in page.headings if count_keyword(heading.lower(), keyword)),
                "",
            )

    if section == "risks":
        score += len(re.findall(r"\b(?:risk|issue|concern|exposure|red flag)s?\b", lower_text))

    return score, best_heading


def count_keyword(text: str, keyword: str) -> int:
    escaped = re.escape(keyword.lower())
    pattern = rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])"
    return len(re.findall(pattern, text))


def extract_excerpt(text: str, keywords: set[str], max_chars: int = 520) -> str:
    compact = " ".join(text.split())
    lower = compact.lower()
    positions = [keyword_position(lower, keyword) for keyword in keywords]
    positions = [position for position in positions if position >= 0]
    start = max(min(positions) - 140, 0) if positions else 0
    excerpt = compact[start : start + max_chars].strip()
    if start > 0:
        excerpt = f"...{excerpt}"
    if start + max_chars < len(compact):
        excerpt = f"{excerpt}..."
    return excerpt


def keyword_position(text: str, keyword: str) -> int:
    escaped = re.escape(keyword.lower())
    match = re.search(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", text)
    return match.start() if match else -1


def build_index(path: Path, config: ReaderConfig | None = None) -> DocumentIndex:
    config = config or ReaderConfig()
    text = read_document(path, config)
    pages = split_pages(text)
    hits: list[SectionHit] = []

    for page in pages:
        for section, keywords in SECTION_KEYWORDS.items():
            score, heading = score_section(page, section, keywords)
            if heading or score >= 4:
                hits.append(
                    SectionHit(
                        section=section,
                        page=page.number,
                        score=score,
                        heading=heading,
                        excerpt=extract_excerpt(page.text, keywords),
                    )
                )

    sections = consolidate_hits(hits)
    return DocumentIndex(
        file_name=path.name,
        page_count=len(pages),
        reader=reader_label(path, config),
        sections=sections,
        page_headings={page.number: page.headings for page in pages},
    )


def reader_label(path: Path, config: ReaderConfig) -> str:
    return "azure-document-intelligence" if should_use_azure(path, config) else "local"


def consolidate_hits(hits: list[SectionHit]) -> list[SectionExtract]:
    by_section: dict[str, list[SectionHit]] = {}
    for hit in hits:
        by_section.setdefault(hit.section, []).append(hit)

    extracts: list[SectionExtract] = []
    for section, section_hits in by_section.items():
        ranked = sorted(section_hits, key=lambda hit: (-hit.score, hit.page))
        pages = sorted({hit.page for hit in ranked})
        top_excerpts = [hit.excerpt for hit in ranked[:4]]
        top_heading = next((hit.heading for hit in ranked if hit.heading), section.replace("_", " ").title())
        extracts.append(
            SectionExtract(
                section=section,
                pages=pages,
                score=sum(hit.score for hit in section_hits),
                summary=f"{top_heading}; strongest evidence on page {ranked[0].page}.",
                excerpts=top_excerpts,
            )
        )

    return sorted(extracts, key=lambda item: (-item.score, item.section))


def write_outputs(index: DocumentIndex, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(index.file_name).stem

    json_path = output_dir / f"{stem}_sections.json"
    json_path.write_text(json.dumps(asdict(index), indent=2), encoding="utf-8")

    csv_path = output_dir / f"{stem}_sections.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["section", "pages", "score", "summary", "excerpt"])
        writer.writeheader()
        for section in index.sections:
            writer.writerow(
                {
                    "section": section.section,
                    "pages": ",".join(str(page) for page in section.pages),
                    "score": section.score,
                    "summary": section.summary,
                    "excerpt": section.excerpts[0] if section.excerpts else "",
                }
            )

    md_path = output_dir / f"{stem}_sections.md"
    lines = [f"# Due diligence section index: {index.file_name}", ""]
    for section in index.sections:
        lines.extend(
            [
                f"## {section.section.replace('_', ' ').title()}",
                f"- Pages: {', '.join(str(page) for page in section.pages)}",
                f"- Score: {section.score}",
                f"- Summary: {section.summary}",
                "",
            ]
        )
        for excerpt in section.excerpts:
            lines.extend([f"> {excerpt}", ""])
    md_path.write_text("\n".join(lines), encoding="utf-8")


def discover_documents(path: Path, config: ReaderConfig) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        suffixes = SUPPORTED_DOCUMENT_SUFFIXES if config.reader in {"azure", "auto"} else LOCAL_DOCUMENT_SUFFIXES
        return sorted(child for child in path.iterdir() if child.suffix.lower() in suffixes)
    raise FileNotFoundError(f"Document path not found: {path}")


def main() -> int:
    parser = ArgumentParser(description="Vectorless page-index reader for due diligence documents.")
    parser.add_argument("source", help="Document file or folder to process.")
    parser.add_argument("output", nargs="?", default="output", help="Output folder.")
    parser.add_argument(
        "--reader",
        choices=["local", "azure", "auto"],
        default=os.environ.get("DD_PAGEINDEX_READER", "local"),
        help="Extraction backend. Azure only extracts page text/layout; section indexing stays vectorless.",
    )
    parser.add_argument(
        "--azure-model",
        default=os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_MODEL", "prebuilt-layout"),
        help="Azure Document Intelligence model ID.",
    )
    args = parser.parse_args()

    config = ReaderConfig(reader=args.reader, azure_model=args.azure_model)
    source_path = Path(args.source)
    output_dir = Path(args.output)
    indexes = []
    for document_path in discover_documents(source_path, config):
        index = build_index(document_path, config)
        write_outputs(index, output_dir)
        indexes.append(index)

    if not indexes:
        print(json.dumps({"documents_processed": 0, "message": "No supported documents found."}, indent=2))
        return 0

    payload = asdict(indexes[0]) if len(indexes) == 1 else [asdict(index) for index in indexes]
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
