"""The LeadCatchAI web service.

Endpoints:
    GET  /health       - is the service running? (no key needed)
    POST /calls        - send a transcript; returns the saved lead and summary
    GET  /leads        - list saved leads, newest first
    GET  /leads/{id}   - one saved lead

Everything except /health needs the secret key from APP_API_KEY, sent in
an "X-API-Key" header.
"""

import os
import secrets
from typing import Annotated

import anthropic
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from . import db
from .extractor import ExtractionError, extract_lead
from .models import Lead
from .summary import format_summary

load_dotenv()

MAX_TRANSCRIPT_CHARS = 50_000  # stops one huge request from running up AI costs

app = FastAPI(title="LeadCatchAI", version="0.1.0")

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided: Annotated[str | None, Depends(api_key_header)]) -> None:
    """Reject the request unless it carries the correct secret key."""
    expected = os.getenv("APP_API_KEY")
    if not expected:
        # Never run open: if no key is configured, refuse everything.
        raise HTTPException(
            status_code=503,
            detail="The server is not configured: APP_API_KEY is missing.",
        )
    if provided is None or not secrets.compare_digest(
        provided.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")


class CallRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=MAX_TRANSCRIPT_CHARS)


class LeadResponse(BaseModel):
    id: int
    created_at: str
    lead: Lead
    summary: str


def _to_response(stored: db.StoredLead) -> LeadResponse:
    return LeadResponse(
        id=stored.id,
        created_at=stored.created_at,
        lead=stored.lead,
        summary=stored.summary,
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post(
    "/calls",
    response_model=LeadResponse,
    status_code=201,
    dependencies=[Depends(require_api_key)],
)
def create_call(request: CallRequest) -> LeadResponse:
    if not request.transcript.strip():
        raise HTTPException(status_code=422, detail="The transcript is empty.")

    try:
        lead = extract_lead(request.transcript)
    except ValueError:
        raise HTTPException(status_code=422, detail="The transcript is empty.")
    except ExtractionError:
        # Details stay out of the response; they can contain call content.
        raise HTTPException(
            status_code=502,
            detail="The AI could not produce a valid lead from this transcript.",
        )
    except anthropic.APIError:
        raise HTTPException(
            status_code=502,
            detail="The AI service is unavailable. Please try again.",
        )

    summary = format_summary(lead)
    lead_id = db.save_lead(lead, summary)
    stored = db.get_lead(lead_id)
    return _to_response(stored)


@app.get(
    "/leads",
    response_model=list[LeadResponse],
    dependencies=[Depends(require_api_key)],
)
def list_saved_leads(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[LeadResponse]:
    return [_to_response(s) for s in db.list_leads(limit=limit, offset=offset)]


@app.get(
    "/leads/{lead_id}",
    response_model=LeadResponse,
    dependencies=[Depends(require_api_key)],
)
def get_saved_lead(lead_id: int) -> LeadResponse:
    stored = db.get_lead(lead_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return _to_response(stored)