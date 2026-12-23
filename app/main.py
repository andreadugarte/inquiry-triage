"""Webhook: receive a message, triage it, save it, return the draft."""

import csv
import hmac
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.triage import Triage, TriageError, triage_message

app = FastAPI(title="Red del Vino inquiry triage")
log = logging.getLogger("triage")


class Inquiry(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def check_secret(given: str | None) -> None:
    expected = os.environ.get("WEBHOOK_SECRET")
    if not expected:
        raise HTTPException(500, "WEBHOOK_SECRET is not set")
    if not hmac.compare_digest((given or "").encode(), expected.encode()):
        raise HTTPException(401, "Missing or wrong secret")


def spreadsheet_safe(text: str) -> str:
    # A cell starting with one of these could run as a formula in Excel.
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def save(message: str, result: Triage) -> None:
    path = Path(os.environ.get("LOG_FILE", "inquiries.csv"))
    row = {
        "received_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "message": message,
        **result.model_dump(),
    }
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(row))
        if is_new:
            writer.writeheader()
        writer.writerow({k: spreadsheet_safe(v) if isinstance(v, str) else v for k, v in row.items()})


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/inquiries")
def receive(inquiry: Inquiry, x_webhook_secret: str | None = Header(default=None)) -> Triage:
    check_secret(x_webhook_secret)
    try:
        result = triage_message(inquiry.message)
    except (anthropic.APIError, TriageError) as error:
        log.error("triage failed: %s", error)
        raise HTTPException(502, "The AI service failed. Handle this message by hand.") from error
    save(inquiry.message, result)
    return result
