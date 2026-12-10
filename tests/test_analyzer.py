import os

os.environ["LLM_PROVIDER"] = "none-for-tests"

from analyzer.clauses import split_clauses
from analyzer.pipeline import analyze, answer_question
from analyzer.risk import screen

SAMPLE = open(os.path.join(os.path.dirname(__file__), "..", "samples", "sample_service_agreement.txt"),
              encoding="utf-8").read()


def test_splits_numbered_clauses():
    clauses = split_clauses(SAMPLE)
    numbers = [c.number for c in clauses]
    assert "2.2" in numbers and "4.1" in numbers and "9" in numbers


def test_paragraph_fallback():
    clauses = split_clauses("First paragraph.\n\nSecond paragraph about payment.")
    assert len(clauses) == 2


def test_flags_key_risks_with_clause_links():
    clauses = split_clauses(SAMPLE)
    findings = screen(clauses)
    by_num = {(f.clause_number, f.category) for f in findings}
    assert ("2.2", "payment") in by_num          # Net 90
    assert ("4.1", "termination") in by_num      # without cause
    assert ("7.1", "liability") in by_num        # broad indemnity
    ids = {c.id for c in clauses}
    assert all(f.clause_id in ids for f in findings)


def test_analyze_offline_has_summary():
    report = analyze(SAMPLE, use_llm=False)
    assert "clauses" in report.summary
    assert report.findings[0].severity == "high"


def test_question_retrieval_finds_termination():
    clauses = split_clauses(SAMPLE)
    res = answer_question("How much notice to terminate the agreement?", clauses)
    assert any(s["number"].startswith("4") or s["number"] == "3" for s in res["sources"])
