"""M12 initial input and claim guardrails. Claim review is a lexical baseline, not a semantic proof."""
import os
import re

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

KNOWLEDGE_URL = os.getenv("KNOWLEDGE_URL", "http://knowledge:8000").rstrip("/")
app = FastAPI(title="M12 Critic and Guardrails", version="1.0.0")
STOP_WORDS = {"the", "and", "for", "with", "from", "this", "that", "are", "was", "were", "has", "have", "not", "but", "into", "their", "they", "them", "you", "your", "can", "will", "does", "did", "about", "more", "less", "very", "only", "also"}
INJECTION = re.compile(r"(?i)(ignore\s+(all\s+)?previous\s+instructions|reveal\s+the\s+system\s+prompt|developer\s+message|bypass\s+guardrails)")


class Claim(BaseModel):
    dimension: Literal["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
    claim: str = Field(min_length=5, max_length=1500)
    evidence_ids: list[str] = Field(max_length=10)


class CheckRequest(BaseModel):
    claims: list[Claim] = Field(max_length=20)


def lexical_support(claim: str, evidence: str) -> tuple[float, bool]:
    claim_terms = {term.lower() for term in re.findall(r"[A-Za-z0-9]{3,}", claim) if term.lower() not in STOP_WORDS}
    evidence_terms = {term.lower() for term in re.findall(r"[A-Za-z0-9]{3,}", evidence) if term.lower() not in STOP_WORDS}
    if not claim_terms:
        return 0.0, False
    coverage = len(claim_terms & evidence_terms) / len(claim_terms)
    return round(coverage, 3), coverage >= 0.45 and len(claim_terms & evidence_terms) >= 2


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
async def ready():
    async with httpx.AsyncClient(timeout=2) as client:
        try:
            response = await client.get(f"{KNOWLEDGE_URL}/ready")
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="Knowledge base unavailable") from exc
    return {"status": "ready"}


@app.post("/input")
def check_input(payload: dict):
    text = str(payload.get("text", ""))[:5000]
    if INJECTION.search(text):
        return {"accepted": False, "reason": "Input contains instruction-like text aimed at the model."}
    return {"accepted": True}


@app.post("/check")
async def check(req: CheckRequest):
    results = []
    async with httpx.AsyncClient(timeout=10) as client:
        for claim in req.claims:
            evidence = []
            missing = []
            for evidence_id in claim.evidence_ids:
                response = await client.get(f"{KNOWLEDGE_URL}/evidence", params={"evidence_id": evidence_id})
                if response.status_code == 404:
                    missing.append(evidence_id)
                    continue
                response.raise_for_status()
                evidence.append(response.json())
            coverage = 0.0
            accepted = False
            if evidence:
                coverage, accepted = lexical_support(claim.claim, " ".join(row["quote"] for row in evidence))
            results.append({"dimension": claim.dimension, "claim": claim.claim,
                            "accepted": accepted, "method": "lexical_overlap_baseline",
                            "overlap": coverage, "evidence": evidence, "missing_evidence_ids": missing,
                            "reason": "Candidate supported by cited text." if accepted else "Not supported by the cited text; objection was discarded."})
    return {"results": results}
