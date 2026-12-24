"""HTTP service: POST /triage with an email's text, get back category and urgency."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StringConstraints

from inbox_triage.llm_classify import batch_response_format
from inbox_triage.llm_tools import CachedLLM, DailyRequestBudget, ThrottledLLM
from inbox_triage.triage import Triager, train_category_fallback

MODEL = "openai/gpt-oss-20b"          # the model the evaluation was run with
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="inbox-triage")


class TriageRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


@lru_cache
def get_triager() -> Triager:
    """Built once, on the first request: trains the fallback model and wires up the LLM."""
    load_dotenv()
    llm = None
    if os.environ.get("GROQ_API_KEY"):
        from ai_sprint_core.providers import GroqChat

        limit = int(os.environ.get("DAILY_LLM_LIMIT", "40"))
        budget = DailyRequestBudget(GroqChat(model=MODEL, response_format=batch_response_format()), limit)
        # One retry only: a person is waiting for this answer, unlike in the evaluation.
        llm = CachedLLM(ThrottledLLM(budget, min_interval=8, retries=1), MODEL, Path("data/llm_cache"))
    return Triager(llm, train_category_fallback())


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/triage")
def triage(req: TriageRequest, triager: Triager = Depends(get_triager)) -> dict:
    return triager(req.text).to_dict()


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")
