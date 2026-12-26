"""Extract searchable text from documents, per file type.

Each extractor returns a plain-text string (possibly truncated) that is later
embedded for semantic search. Failures return "" so one bad file never breaks
an indexing run.
"""
from __future__ import annotations

from pathlib import Path

# Cap extracted text so embedding stays fast and a single huge file cannot
# dominate the index. The opening pages/rows carry most of the "what is this".
MAX_CHARS = 8000


def extract_text(path: Path) -> str:
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            return _pdf(path)
        if ext == ".docx":
            return _docx(path)
        if ext == ".xlsx":
            return _xlsx(path)
        if ext in (".txt", ".md", ".csv", ".rtf"):
            return path.read_text(errors="ignore")[:MAX_CHARS]
    except Exception:
        return ""
    return ""


def _pdf(path: Path) -> str:
    from pypdf import PdfReader

    out: list[str] = []
    total = 0
    with PdfReader(path) as reader:
        for page in reader.pages:
            try:
                text = page.extract_text()
            except Exception:
                continue  # keep the readable pages of a partly damaged file
            if not text.strip():
                continue  # scanned pages have no text
            out.append(text)
            total += len(text)
            if total > MAX_CHARS:
                break
    # Odd fonts can yield lone surrogates, which SQLite cannot store.
    return "\n".join(out)[:MAX_CHARS].encode("utf-8", "ignore").decode("utf-8")


def _docx(path: Path) -> str:
    import docx

    d = docx.Document(str(path))
    return "\n".join(p.text for p in d.paragraphs)[:MAX_CHARS]


def _xlsx(path: Path) -> str:
    import openpyxl

    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    out: list[str] = []
    for ws in wb.worksheets:
        out.append(f"[sheet: {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                out.append(" ".join(cells))
            if sum(len(x) for x in out) > MAX_CHARS:
                wb.close()
                return "\n".join(out)[:MAX_CHARS]
    wb.close()
    return "\n".join(out)[:MAX_CHARS]
