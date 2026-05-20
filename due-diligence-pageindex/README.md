# due-diligence-pageindex

Non-vector-db multipage document reader for due diligence files. It builds a
simple page index, detects diligence sections with headings and keyword scoring,
and exports section evidence to JSON, CSV, and Markdown.

The core idea is intentionally lightweight: every page remains inspectable, every
section has page numbers and excerpts, and there is no embedding store to operate.

```bash
python3 -m dd_pageindex.reader examples/acme_due_diligence.txt output
python3 -m dd_pageindex.reader examples output
```

Install requirements:

```bash
pip install -r requirements.txt
```

Use Azure Document Intelligence for PDF/image OCR and layout extraction:

```bash
export AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT="https://<resource-name>.cognitiveservices.azure.com/"
export AZURE_DOCUMENT_INTELLIGENCE_KEY="<key>"

python3 -m dd_pageindex.reader diligence-files output --reader azure
```

Run as an API:

```bash
uvicorn dd_pageindex.api:app --reload --port 8000
```

Analyze a file:

```bash
curl -X POST "http://127.0.0.1:8000/sections?reader=local" \
  -F "file=@examples/acme_due_diligence.txt"
```

Extract exact structured data with Claude after PageIndex:

```bash
export ANTHROPIC_API_KEY="<key>"

curl -X POST "http://127.0.0.1:8000/extract?reader=local&claude_model=claude-sonnet-4-5" \
  -F "file=@examples/acme_due_diligence.txt"
```

Use Azure through the API:

```bash
curl -X POST "http://127.0.0.1:8000/sections?reader=azure&azure_model=prebuilt-layout" \
  -F "file=@diligence-files/scanned-dd.pdf"
```

Use Azure plus Claude exact extraction:

```bash
curl -X POST "http://127.0.0.1:8000/extract?reader=azure&azure_model=prebuilt-layout&claude_model=claude-sonnet-4-5" \
  -F "file=@diligence-files/scanned-dd.pdf"
```

Outputs:

- `output/acme_due_diligence_sections.json`
- `output/acme_due_diligence_sections.csv`
- `output/acme_due_diligence_sections.md`

## Supported documents

- `.txt` and `.md` work with no extra parser.
- `.pdf` works through `pypdf`.
- `.pdf`, `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, and `.bmp` can be read
  through Azure Document Intelligence with `--reader azure`.
- Use `---PAGE---` or form-feed page breaks in text files to preserve page
  boundaries. If no page breaks exist, the reader creates approximate pages.

## Sections detected

Executive summary, corporate, financial, legal, tax, people, commercial,
operations, technology, intellectual property, ESG, and risks.

## Why no vector DB?

Due diligence review often needs traceable page evidence more than semantic
nearest-neighbor search. This project uses a deterministic page index so an
analyst can audit why a section was detected and jump back to the source page.

Azure Document Intelligence does not change that architecture. In this project,
Azure is only the OCR/layout reader. After Azure returns page text, the code still
uses headings, page numbers, keyword scores, and excerpts. No embeddings or
vector database are used.

Claude also does not change the indexing architecture. Claude receives only the
section evidence found by PageIndex and returns exact JSON fields with page
references. It is used for structured extraction, not vector search.
