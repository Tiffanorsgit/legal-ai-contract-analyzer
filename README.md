# Contract Risk Checker (Legal AI Assistant for SMBs)

Upload a contract (PDF or TXT) and get:

- a **plain-English summary**: who pays what, for how long, how to exit
- **risky clauses flagged** by category (payment, termination, liability, IP, non-compete, disputes), with a severity and a one-line explanation
- **a link to the exact clause** for every flag, so nothing is taken on trust
- **Q&A over the contract**: answers use only the clauses retrieved from the document and cite them

Built for small business owners and small law practices who need a quick first pass before signing. It is not legal advice.

## How it works

```
PDF/TXT ─► text extraction (pypdf)
        ─► clause splitter (numbered headings, falls back to paragraphs)
        ─► rule-based risk screen (works offline)
        ─► LLM review: summary + risks, only allowed to cite real clause ids
        ─► TF-IDF retrieval for questions (RAG over the contract's own clauses)
```

The rule screen catches common red flags such as `Net 90`, `without cause`, `automatically renew`, broad indemnities, `non-refundable` fees and `exclusive jurisdiction`. When an LLM key is set, the model writes the summary and refines the risks. Any risk that points to a clause id that does not exist is dropped.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # add a Gemini, OpenAI or Groq key (optional)
streamlit run app.py
```

Click **Try the sample contract** to see it work without uploading anything.

REST API:

```bash
uvicorn api:app --reload
curl -F "file=@samples/sample_service_agreement.txt" http://127.0.0.1:8000/analyze
```

Tests: `pytest`

## LLM providers

Set `LLM_PROVIDER` in `.env` to `gemini` (default), `openai` or `groq`, and add the matching key. Without a key the app still runs using the rule-based screen.

## Project structure

```
analyzer/
  pdf.py         text extraction
  clauses.py     clause splitting
  risk.py        rule-based red-flag screen
  retrieval.py   TF-IDF clause search
  pipeline.py    summary, risk review, Q&A
  llm.py         Gemini / OpenAI / Groq client
app.py           Streamlit UI
api.py           FastAPI endpoints
docs/customer-discovery.md   ICP, value proposition, interview script
```

## Limits

- Scanned PDFs need OCR first.
- Clause splitting depends on numbered headings; unusual layouts fall back to paragraphs.
- Always have a lawyer review high-value contracts.
