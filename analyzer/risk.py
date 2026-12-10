"""Rule-based risk screen. Works offline; the LLM pass refines it when a key is set."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .clauses import Clause

CATEGORIES: dict[str, list[str]] = {
    "payment": [r"\bpayment", r"\binvoice", r"\bfees?\b", r"late (fee|charge|payment)", r"\binterest\b",
                r"net\s?\d{2}", r"non-?refundable", r"advance"],
    "termination": [r"terminat", r"without cause", r"notice period", r"auto(matic(ally)?)?[- ]?renew",
                    r"renewal", r"expir"],
    "liability": [r"liabilit", r"indemn", r"hold harmless", r"consequential", r"damages", r"warrant"],
    "confidentiality": [r"confidential", r"non-?disclosure"],
    "intellectual_property": [r"intellectual property", r"\bIP\b", r"ownership", r"work made for hire",
                              r"assign(s|ment)? .*rights", r"licen[cs]e"],
    "non_compete": [r"non-?compet", r"non-?solicit", r"exclusiv"],
    "dispute": [r"governing law", r"jurisdiction", r"arbitration", r"dispute"],
}

# Phrases that usually tilt a clause against the reader.
RED_FLAGS: list[tuple[str, str, str]] = [
    (r"unlimited liability|liability shall (not be|be un)limited", "liability", "Liability has no cap."),
    (r"indemnif\w+ .{0,80}(any|all) (claims|losses)", "liability", "Broad indemnity covering any or all claims."),
    (r"without cause", "termination", "The other side can terminate without giving a reason."),
    (r"sole (and absolute )?discretion", "termination", "One party decides alone (sole discretion)."),
    (r"automatically renew|auto-?renew", "termination", "Contract renews automatically unless cancelled in time."),
    (r"net\s?(60|90|120)", "payment", "Long payment terms delay your cash."),
    (r"non-?refundable", "payment", "Payments are non-refundable."),
    (r"late (fee|charge)s?.{0,40}\d+\s?%", "payment", "Late fee or interest charged on overdue amounts."),
    (r"perpetual|irrevocable", "intellectual_property", "Rights granted are perpetual or irrevocable."),
    (r"(all|any) (right|title|interest).{0,60}(vest|assign)", "intellectual_property", "All rights are transferred to the other party."),
    (r"non-?compet\w*.{0,80}(\d+)\s*(year|month)", "non_compete", "Non-compete restricts you after the contract ends."),
    (r"exclusive jurisdiction", "dispute", "Disputes must go to one chosen court, possibly far from you."),
    (r"waive\w*", "liability", "You waive a right."),
]

SEVERITY_ORDER = {"high": 3, "medium": 2, "low": 1}


@dataclass
class Finding:
    clause_id: str
    clause_number: str
    category: str
    severity: str
    explanation: str
    quote: str = ""
    source: str = "rules"
    tags: list[str] = field(default_factory=list)


def categorize(clause: Clause) -> list[str]:
    text = clause.text.lower()
    return [cat for cat, pats in CATEGORIES.items() if any(re.search(p, text, re.I) for p in pats)]


def screen(clauses: list[Clause]) -> list[Finding]:
    findings: list[Finding] = []
    for c in clauses:
        hits = []
        for pattern, cat, why in RED_FLAGS:
            m = re.search(pattern, c.text, re.I | re.S)
            if m:
                hits.append(Finding(c.id, c.number, cat, "high" if cat in {"liability", "termination", "payment"} else "medium",
                                    why, quote=m.group(0)[:160]))
        if hits:
            findings.extend(hits)
            continue
        cats = categorize(c)
        for cat in cats:
            if cat in {"payment", "termination", "liability"}:
                findings.append(Finding(c.id, c.number, cat, "low",
                                        f"Mentions {cat.replace('_', ' ')} terms; read carefully."))
    findings.sort(key=lambda f: -SEVERITY_ORDER[f.severity])
    return findings
