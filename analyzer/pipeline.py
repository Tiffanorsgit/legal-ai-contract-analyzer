"""End-to-end analysis: clauses -> rule screen -> (optional) LLM summary and risk review."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from . import llm
from .clauses import Clause, split_clauses
from .retrieval import ClauseIndex
from .risk import Finding, screen

SYSTEM = (
    "You review contracts for small business owners in India who are not lawyers. "
    "Write plain English. Never invent clauses: only cite clause ids you were given. "
    "This is not legal advice."
)


@dataclass
class Report:
    summary: str
    findings: list[Finding]
    clauses: list[Clause]
    used_llm: bool = False
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "used_llm": self.used_llm,
            "notes": self.notes,
            "findings": [asdict(f) for f in self.findings],
            "clauses": [asdict(c) for c in self.clauses],
        }


def _fallback_summary(clauses: list[Clause], findings: list[Finding]) -> str:
    high = sum(f.severity == "high" for f in findings)
    cats = sorted({f.category for f in findings})
    return (f"The document has {len(clauses)} clauses. {high} high-risk item(s) were flagged"
            + (f" across: {', '.join(c.replace('_', ' ') for c in cats)}." if cats else ".")
            + " Set an LLM key in .env for a written summary.")


def analyze(text: str, use_llm: bool = True) -> Report:
    clauses = split_clauses(text)
    findings = screen(clauses)
    if not (use_llm and llm.is_configured()):
        return Report(_fallback_summary(clauses, findings), findings, clauses)

    by_id = {c.id: c for c in clauses}
    listing = "\n\n".join(f"[{c.id}] ({c.number}) {c.text[:1500]}" for c in clauses[:80])
    prompt = f"""Contract clauses:\n{listing}\n\nRule-based flags (may be incomplete or wrong):\n{json.dumps([asdict(f) for f in findings])[:6000]}

Return JSON with keys:
  "summary": 5-8 sentence plain-English summary (who, what, money, duration, how to exit),
  "risks": list of objects {{"clause_id", "category" (payment|termination|liability|confidentiality|intellectual_property|non_compete|dispute|other), "severity" (high|medium|low), "explanation" (one or two sentences, what it means for the business owner), "quote" (exact short phrase from that clause)}}.
Cover payment, termination and liability first."""
    try:
        data = llm.complete_json(prompt, SYSTEM)
    except Exception as exc:  # network or parsing problems -> keep the rule results
        r = Report(_fallback_summary(clauses, findings), findings, clauses)
        r.notes.append(f"LLM step failed, showing rule-based results: {exc}")
        return r

    llm_findings = []
    for item in data.get("risks", []):
        cid = item.get("clause_id")
        if cid not in by_id:  # drop anything that does not point to a real clause
            continue
        llm_findings.append(Finding(cid, by_id[cid].number, item.get("category", "other"),
                                    item.get("severity", "medium"), item.get("explanation", ""),
                                    quote=item.get("quote", ""), source="llm"))
    order = {"high": 0, "medium": 1, "low": 2}
    llm_findings.sort(key=lambda f: order.get(f.severity, 3))
    return Report(data.get("summary", ""), llm_findings or findings, clauses, used_llm=True)


def answer_question(question: str, clauses: list[Clause]) -> dict:
    hits = ClauseIndex(clauses).search(question, k=3)
    if not hits:
        return {"answer": "I could not find a clause about that in this document.", "sources": []}
    sources = [{"clause_id": c.id, "number": c.number, "text": c.short(400)} for c, _ in hits]
    if not llm.is_configured():
        return {"answer": "Most relevant clauses are shown below (set an LLM key for a written answer).",
                "sources": sources}
    context = "\n\n".join(f"[{c.id}] {c.text}" for c, _ in hits)
    reply = llm.complete(
        f"Answer using only these clauses and cite clause ids in brackets.\n\n{context}\n\nQuestion: {question}",
        SYSTEM,
    )
    return {"answer": reply, "sources": sources}
