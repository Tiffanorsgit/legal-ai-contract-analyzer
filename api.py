"""REST API version, for plugging the analyzer into other tools."""
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

load_dotenv()

from analyzer.clauses import split_clauses  # noqa: E402
from analyzer.pdf import extract_text  # noqa: E402
from analyzer.pipeline import analyze, answer_question  # noqa: E402

app = FastAPI(title="Contract Risk Checker API")
MAX_BYTES = 10 * 1024 * 1024


@app.post("/analyze")
async def analyze_contract(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File too large (10 MB max)")
    text = extract_text(data, file.filename or "")
    if not text.strip():
        raise HTTPException(422, "No text found. Scanned PDFs need OCR first.")
    return analyze(text).to_dict()


class Question(BaseModel):
    contract_text: str
    question: str


@app.post("/ask")
def ask(q: Question):
    return answer_question(q.question, split_clauses(q.contract_text))
