"""Text extraction from uploaded contracts."""
from __future__ import annotations

import io

from pypdf import PdfReader


def extract_text(data: bytes, filename: str = "") -> str:
    """Return plain text from PDF or TXT bytes."""
    if filename.lower().endswith(".txt") or not data.startswith(b"%PDF"):
        return data.decode("utf-8", errors="ignore")
    reader = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)
