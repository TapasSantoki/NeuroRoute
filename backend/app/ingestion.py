"""Text-only ingestion for the separate local upload corpus."""
import hashlib
import io
import re
import textwrap
from pathlib import Path

from pypdf import PdfReader, apply_configuration

from .schemas import Citation


def extract(filename, data):
    if not filename or len(filename) > 160 or re.search(r'[\\/:*?"<>|\x00-\x1f]', filename):
        raise ValueError("Invalid filename.")
    suffix = Path(filename).suffix.lower()
    if suffix not in {".pdf", ".md", ".txt"}:
        raise ValueError("Choose a PDF, Markdown or TXT file.")
    doc_id = hashlib.sha256(filename.encode() + b"\0" + data).hexdigest()
    if suffix == ".pdf":
        if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-4096:]:
            raise ValueError("Invalid PDF.")
        try:
            with apply_configuration(jbig2dec_binary=None, zlib_maximum_output_length=8_000_000,
                                     stream_decoding_work_maximum_length=16_000_000,
                                     page_tree_maximum_entries=512):
                reader = PdfReader(io.BytesIO(data), strict=True)
                if reader.is_encrypted or len(reader.pages) > 100:
                    raise ValueError
                pages = ((i, page.extract_text() or "") for i, page in enumerate(reader.pages, 1))
                return doc_id, chunk_pages(filename, doc_id, pages, False)
        except Exception as exc:
            raise ValueError("PDF must contain readable text within the page and chunk limits.") from exc
    try:
        body = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Text files must be UTF-8.") from exc
    if re.search(r"[\x00-\x08\x0b\x0e-\x1f\x7f]", body) or data.startswith((b"%PDF-", b"PK\x03\x04")):
        raise ValueError("Expected a plain text document.")
    return doc_id, chunk_pages(filename, doc_id, [(None, body)], suffix == ".md")


def chunk_pages(filename, doc_id, pages, markdown):
    chunks = []
    for page, body in pages:
        if len(body) > 250_000:
            raise ValueError("Extracted text exceeds the ingestion limit.")
        title = Path(filename).stem
        paragraph = []
        def flush():
            for part in textwrap.wrap(" ".join(paragraph), width=800):
                if len(chunks) >= 200:
                    raise ValueError("Document exceeds 200 chunks.")
                chunks.append(Citation(document=filename, document_id=doc_id,
                    section_id=f"D{doc_id[:16]}-{len(chunks)+1}", title=title, page=page, text=part))
            paragraph.clear()
        for line in body.splitlines():
            heading = re.match(r"^#{1,6}\s+(.+)", line) if markdown else None
            if heading or not line.strip():
                flush()
                if heading:
                    title = heading[1].strip()[:200]
            else:
                paragraph.append(line.strip())
        flush()
    if not chunks:
        raise ValueError("No extractable text. Scanned PDFs require OCR.")
    return chunks
