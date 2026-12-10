"""Streamlit UI: upload a contract, get a plain-English summary and flagged clauses."""
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from analyzer.pdf import extract_text  # noqa: E402
from analyzer.pipeline import analyze, answer_question  # noqa: E402

st.set_page_config(page_title="Contract Risk Checker", page_icon="📄", layout="wide")
st.title("📄 Contract Risk Checker for Small Businesses")
st.caption("Upload a contract (PDF or TXT). You get a plain-English summary and the risky clauses, "
           "each linked to the exact clause. This is not legal advice.")

COLORS = {"high": "🔴", "medium": "🟠", "low": "🟡"}

uploaded = st.file_uploader("Contract file", type=["pdf", "txt"])
use_sample = st.button("Try the sample contract")

text = None
if uploaded:
    text = extract_text(uploaded.read(), uploaded.name)
elif use_sample:
    text = open("samples/sample_service_agreement.txt", encoding="utf-8").read()
    st.session_state["sample"] = True
elif st.session_state.get("sample"):
    text = open("samples/sample_service_agreement.txt", encoding="utf-8").read()

if text:
    with st.spinner("Reading the contract..."):
        report = analyze(text)
    st.session_state["clauses"] = report.clauses

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Summary")
        st.write(report.summary)
        for note in report.notes:
            st.warning(note)

        st.subheader(f"Flagged clauses ({len(report.findings)})")
        for f in report.findings:
            st.markdown(f"{COLORS.get(f.severity, '⚪')} **{f.category.replace('_', ' ').title()}** · "
                        f"[Clause {f.clause_number}](#{f.clause_id}) · *{f.severity}*")
            st.write(f.explanation)
            if f.quote:
                st.caption(f"“{f.quote}”")

    with right:
        st.subheader("Ask about this contract")
        q = st.text_input("e.g. How much notice do I need to give to cancel?")
        if q:
            res = answer_question(q, report.clauses)
            st.write(res["answer"])
            for s in res["sources"]:
                st.caption(f"Clause {s['number']}: {s['text']}")

    st.divider()
    st.subheader("Full contract by clause")
    flagged = {f.clause_id for f in report.findings}
    for c in report.clauses:
        st.markdown(f"<a id='{c.id}'></a>", unsafe_allow_html=True)
        label = f"{'⚠️ ' if c.id in flagged else ''}Clause {c.number}: {c.title}"
        with st.expander(label, expanded=c.id in flagged):
            st.text(c.text)
