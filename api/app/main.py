"""MediShield Claims API v2.

Flow for one claim:
  1. Patient submits the form + doctor-visit report (txt or pdf).
  2. Policy check: policy exists, is ACTIVE, has enough sum insured left.
  3. Fraud signals: duplicate report, high-value claim.
  4. AI review (Gemini or the rule engine).
  5. Low AI confidence or any fraud flag -> MANUAL_REVIEW for the reviewer desk.
"""
import asyncio
import hashlib
import io
import logging
import random
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel
from sqlalchemy import func, select, text

from . import reviewer
from .config import settings
from .db import Claim, Policy, SessionLocal, init_db, utcnow
from .logging_setup import setup_logging
from .metrics import (CLAIM_AMOUNT, CLAIMS, HTTP_REQUESTS, HTTP_SECONDS, MANUAL_QUEUE,
                      REVIEW_SECONDS, REVIEWER_DECISIONS)

setup_logging()
log = logging.getLogger("medishield.api")

def startup():
    for attempt in range(30):  # wait for Postgres when the stack starts together
        try:
            init_db()
            break
        except Exception as e:
            log.warning(f"database not ready ({type(e).__name__}), retry {attempt + 1}/30")
            time.sleep(2)
    else:
        raise RuntimeError("database never became ready")
    refresh_queue_gauge()
    log.info(f"MediShield API {settings.app_version} started, AI engine: {settings.ai_engine}, cloud: {settings.cloud_target}")


@asynccontextmanager
async def lifespan(_app):
    startup()
    yield


app = FastAPI(title="MediShield Claims API", version=settings.app_version, lifespan=lifespan,
              description="Health insurance claims with AI review. DataQuaint Academy teaching project.")


def get_session():
    with SessionLocal() as s:
        yield s


def refresh_queue_gauge():
    with SessionLocal() as s:
        MANUAL_QUEUE.set(s.scalar(select(func.count()).select_from(Claim).where(Claim.status == "MANUAL_REVIEW")) or 0)


# ---------- middleware: request id, metrics, logs, chaos ----------
@app.middleware("http")
async def observe(request: Request, call_next):
    rid = request.headers.get("x-request-id", uuid.uuid4().hex[:12])
    route = request.url.path
    start = time.perf_counter()
    if request.method == "POST" and route == "/claims":
        if settings.chaos_latency_ms:
            await asyncio.sleep(settings.chaos_latency_ms / 1000)
        if settings.chaos_error_rate and random.random() < settings.chaos_error_rate:
            response = JSONResponse({"detail": "chaos: injected failure"}, status_code=500)
            _record(request, route, response.status_code, start, rid)
            return response
    response = await call_next(request)
    _record(request, request.scope.get("route").path if request.scope.get("route") else route,
            response.status_code, start, rid)
    response.headers["x-request-id"] = rid
    return response


def _record(request, path, status, start, rid):
    elapsed = time.perf_counter() - start
    if path not in ("/metrics", "/health", "/ready"):
        HTTP_REQUESTS.labels(request.method, path, str(status)).inc()
        HTTP_SECONDS.labels(request.method, path).observe(elapsed)
        log.info(f"{request.method} {path} {status}",
                 extra={"request_id": rid, "path": path, "status": status, "ms": int(elapsed * 1000)})


# ---------- health ----------
@app.get("/health")
def health():
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/ready")
def ready(s=Depends(get_session)):
    """Readiness: the database answers. Kubernetes sends traffic only when this is 200."""
    try:
        s.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(503, "database not reachable")
    return {"status": "ready"}


@app.get("/version")
def version():
    return {"version": settings.app_version, "git_sha": settings.git_sha,
            "cloud": settings.cloud_target, "ai_engine": settings.ai_engine,
            "ai_model": settings.gemini_model if settings.ai_engine == "gemini" else None}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ---------- policies ----------
@app.get("/policies")
def list_policies(s=Depends(get_session)):
    return [policy_out(p) for p in s.scalars(select(Policy).order_by(Policy.policy_number))]


def policy_out(p: Policy):
    return {"policy_number": p.policy_number, "holder_name": p.holder_name, "plan": p.plan,
            "status": p.status, "sum_insured": p.sum_insured,
            "remaining": round(p.sum_insured - p.used_amount, 2), "valid_until": p.valid_until.isoformat()}


# ---------- claims ----------
def extract_text(filename: str, data: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return data.decode("utf-8", errors="ignore")


@app.post("/claims", status_code=201)
async def submit_claim(
    patient_name: str = Form(..., min_length=2, max_length=120),
    policy_number: str = Form(..., min_length=3, max_length=20),
    hospital: str = Form("Not given", max_length=120),
    treatment_date: date = Form(...),
    claim_amount: float = Form(..., gt=0, le=5_000_000),
    report: UploadFile = File(...),
    s=Depends(get_session),
):
    data = await report.read()
    if not data:
        raise HTTPException(422, "The report file is empty.")
    if len(data) > settings.max_report_bytes:
        raise HTTPException(413, "The report file is too large.")
    if not report.filename.lower().endswith((".txt", ".pdf")):
        raise HTTPException(415, "Upload the report as a .txt or .pdf file.")
    if treatment_date > date.today():
        raise HTTPException(422, "The treatment date is in the future.")

    report_text = extract_text(report.filename, data)
    sha = hashlib.sha256(data).hexdigest()
    flags = []

    policy = s.get(Policy, policy_number.strip().upper())
    with REVIEW_SECONDS.labels(settings.ai_engine).time():
        if policy is None:
            verdict = reviewer.Review("REJECTED", "No MediShield policy with this number.", 1.0, "policy-check")
        elif policy.status != "ACTIVE" or policy.valid_until < treatment_date:
            verdict = reviewer.Review("REJECTED", "The policy was not active on the treatment date.", 1.0, "policy-check")
        else:
            verdict = await asyncio.to_thread(reviewer.review_report, report_text)
            remaining = policy.sum_insured - policy.used_amount
            if claim_amount > remaining:
                flags.append("exceeds_remaining_cover")
            if claim_amount >= settings.high_value_limit:
                flags.append("high_value")
            if s.scalar(select(Claim).where(Claim.report_sha256 == sha).limit(1)):
                flags.append("duplicate_report")
            if verdict.verdict == "APPROVED" and verdict.confidence < settings.min_confidence:
                flags.append("low_ai_confidence")
            if verdict.verdict == "APPROVED" and flags:
                verdict.verdict = "MANUAL_REVIEW"
                verdict.reason += " Sent to a human reviewer: " + ", ".join(flags) + "."

    claim = Claim(id=uuid.uuid4().hex[:8], patient_name=patient_name.strip(), policy_number=policy_number.strip().upper(),
                  hospital=hospital.strip(), treatment_date=treatment_date, claim_amount=claim_amount,
                  report_filename=report.filename, report_sha256=sha, status=verdict.verdict,
                  reason=verdict.reason, engine=verdict.engine, confidence=round(verdict.confidence, 2),
                  treatments=", ".join(verdict.treatments), flags=", ".join(flags))
    if verdict.verdict == "APPROVED" and policy is not None:
        policy.used_amount += claim_amount
    s.add(claim)
    s.commit()

    CLAIMS.labels(verdict.verdict, verdict.engine).inc()
    CLAIM_AMOUNT.observe(claim_amount)
    refresh_queue_gauge()
    log.info("claim reviewed", extra={"claim_id": claim.id, "engine": verdict.engine, "verdict": verdict.verdict})
    return claim_out(claim)


def claim_out(c: Claim):
    return {"id": c.id, "patient_name": c.patient_name, "policy_number": c.policy_number,
            "hospital": c.hospital, "treatment_date": c.treatment_date.isoformat(),
            "claim_amount": c.claim_amount, "report_filename": c.report_filename,
            "status": c.status, "reason": c.reason, "engine": c.engine, "confidence": c.confidence,
            "treatments": c.treatments, "flags": c.flags, "decided_by": c.decided_by,
            "created_at": c.created_at.isoformat() if c.created_at else None}


@app.get("/claims")
def list_claims(status: str | None = None, s=Depends(get_session)):
    q = select(Claim).order_by(Claim.created_at.desc()).limit(200)
    if status:
        q = q.where(Claim.status == status.upper())
    return [claim_out(c) for c in s.scalars(q)]


@app.get("/claims/{claim_id}")
def get_claim(claim_id: str, s=Depends(get_session)):
    c = s.get(Claim, claim_id)
    if not c:
        raise HTTPException(404, "Claim not found")
    return claim_out(c)


@app.get("/stats")
def stats(s=Depends(get_session)):
    rows = s.execute(select(Claim.status, func.count(), func.coalesce(func.sum(Claim.claim_amount), 0))
                     .group_by(Claim.status)).all()
    return {r[0]: {"count": r[1], "amount": r[2]} for r in rows}


# ---------- reviewer desk ----------
class Decision(BaseModel):
    decision: str  # APPROVED | REJECTED
    note: str = ""
    reviewer: str = "reviewer"


def require_reviewer(x_reviewer_key: str = Header(default="")):
    if x_reviewer_key != settings.reviewer_api_key:
        raise HTTPException(401, "Reviewer key missing or wrong")


@app.post("/claims/{claim_id}/decision", dependencies=[Depends(require_reviewer)])
def decide(claim_id: str, body: Decision, s=Depends(get_session)):
    decision = body.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(422, "decision must be APPROVED or REJECTED")
    c = s.get(Claim, claim_id)
    if not c:
        raise HTTPException(404, "Claim not found")
    if c.status != "MANUAL_REVIEW":
        raise HTTPException(409, f"Claim is already {c.status}")
    c.status = decision
    c.decided_by = body.reviewer[:60]
    c.reason = f"{c.reason} Reviewer: {body.note or decision.lower()}."
    c.updated_at = utcnow()
    if decision == "APPROVED":
        p = s.get(Policy, c.policy_number)
        if p:
            p.used_amount += c.claim_amount
    s.commit()
    REVIEWER_DECISIONS.labels(decision).inc()
    refresh_queue_gauge()
    return claim_out(c)
