"""Split a contract into numbered clauses so every finding can point to its source."""
from __future__ import annotations

import re
from dataclasses import dataclass

# Matches headings such as "1.", "4.2", "12)", "Section 5", "ARTICLE IV", "Clause 7"
HEADING = re.compile(
    r"^\s*(?:(?:section|clause|article)\s+[0-9IVXLC]+[.:)]?|\d{1,2}(?:\.\d{1,2})+[.)]?|\d{1,2}[.)])\s+",
    re.IGNORECASE,
)


@dataclass
class Clause:
    id: str          # e.g. "C4"
    number: str      # label as written in the contract, e.g. "4.2"
    title: str
    text: str

    def short(self, n: int = 160) -> str:
        t = " ".join(self.text.split())
        return t if len(t) <= n else t[: n - 1] + "…"


def _label(line: str) -> str:
    m = HEADING.match(line)
    return m.group(0).strip().rstrip(".)") if m else ""


def split_clauses(text: str) -> list[Clause]:
    lines = [ln.rstrip() for ln in text.splitlines()]
    blocks: list[tuple[str, list[str]]] = []
    current_label: str = ""
    current: list[str] = []
    for line in lines:
        if HEADING.match(line):
            if current and any(s.strip() for s in current):
                blocks.append((current_label, current))
            current_label, current = _label(line), [line]
        else:
            current.append(line)
    if current and any(s.strip() for s in current):
        blocks.append((current_label, current))

    # No numbered headings found: fall back to paragraphs.
    if len(blocks) <= 1:
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        blocks = [(f"¶{i}", [p]) for i, p in enumerate(paras, 1)]

    clauses = []
    for i, (label, body) in enumerate(blocks, 1):
        joined = "\n".join(body).strip()
        first = joined.splitlines()[0] if joined else ""
        title = HEADING.sub("", first).strip()[:80]
        clauses.append(Clause(id=f"C{i}", number=label or f"¶{i}", title=title, text=joined))
    return clauses
