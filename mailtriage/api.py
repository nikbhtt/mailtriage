"""FastAPI endpoint: POST /triage with {from, subject, body} or {raw}."""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from .router import Triage

app = FastAPI(title="mailtriage", version="0.1.0")
_triage = Triage()


class EmailIn(BaseModel):
    body: str = ""
    sender: str = ""
    subject: str = ""
    raw: str | None = None


@app.post("/triage")
def triage(email: EmailIn) -> dict:
    d = _triage.triage_raw(email.raw) if email.raw else _triage.triage_text(email.body, email.sender, email.subject)
    return d.to_dict()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
