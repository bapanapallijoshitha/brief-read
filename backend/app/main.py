from __future__ import annotations

import logging
import os
import re
import sys
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict, List
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from .analyzer import analyze_request, recompute_from_edits
from .llm_adapter import REQUEST_ID_CTX, sanitize_error_text
from .scope_checker import run_scope_check
from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    MAX_REPLY_LENGTH,
    MAX_REQUEST_LENGTH,
    RecomputeRequest,
    ScopeCheckRequest,
    ScopeCheckResponse,
)

# Load backend/.env reliably regardless of working directory
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
load_dotenv()

def _configure_app_logging() -> None:
    """Ensure app.* INFO/WARNING/ERROR logs emit cleanly under Uvicorn without duplicating root handlers."""
    pkg_name = __name__.rsplit(".", 1)[0] if "." in __name__ else __name__
    app_logger = logging.getLogger(pkg_name)
    app_logger.setLevel(logging.INFO)
    if not app_logger.handlers and not logging.getLogger().handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
        app_logger.addHandler(handler)


_configure_app_logging()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="BriefReady API",
    description="Honest client-request intake analyzer with code-verified quotes, conflict detection, and reply-to-update.",
    version="1.0.0",
)

_allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,48}$")


@app.middleware("http")
async def request_id_and_metrics_middleware(request: Request, call_next):
    incoming_id = request.headers.get("X-Request-ID", "").strip()
    request_id = incoming_id if _SAFE_REQUEST_ID_RE.match(incoming_id) else uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    ctx_token = REQUEST_ID_CTX.set(request_id)
    started = time.monotonic()
    try:
        response = await call_next(request)
    finally:
        REQUEST_ID_CTX.reset(ctx_token)
    elapsed_ms = int((time.monotonic() - started) * 1000)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "http_request request_id=%s method=%s path=%s status=%d latency_ms=%d",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response

# Simple in-memory sliding-window rate limiter (per client IP) for abuse protection
_RATE_LIMIT_WINDOW_SEC = 60
_RATE_LIMIT_MAX_REQUESTS = 60
_request_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def _get_client_ip(request: Request) -> str:
    trust_proxy = os.getenv("TRUST_PROXY", "").lower() in ("1", "true", "yes")
    if trust_proxy:
        xff = request.headers.get("x-forwarded-for", "").strip()
        if xff:
            first_ip = xff.split(",")[0].strip()
            if first_ip:
                return first_ip
    return request.client.host if request.client else "unknown"


def _evict_stale_buckets(now: float) -> None:
    stale_keys = [
        ip
        for ip, dq in _request_buckets.items()
        if not dq or (now - dq[-1] > _RATE_LIMIT_WINDOW_SEC)
    ]
    for ip in stale_keys:
        del _request_buckets[ip]


def _check_rate_limit(request: Request) -> None:
    if os.getenv("DISABLE_RATE_LIMIT", "").lower() in ("1", "true", "yes"):
        return
    client_ip = _get_client_ip(request)
    now = time.monotonic()
    _evict_stale_buckets(now)

    bucket = _request_buckets[client_ip]
    while bucket and now - bucket[0] > _RATE_LIMIT_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= _RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a few seconds and try again.",
        )
    bucket.append(now)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return strict 422 details without ever echoing raw client input text."""
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex[:12]
    safe_errors: List[Dict[str, str]] = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", ()) if p != "body") or "body"
        err_type = str(err.get("type", "validation_error"))
        msg = str(err.get("msg", "Invalid value"))
        # Strip any Pydantic echoed value substrings if present inside msg
        if "Value error," in msg:
            msg = msg.replace("Value error,", "").strip()
        safe_errors.append({"field": loc, "type": err_type, "message": msg})
    summary = "; ".join(f"{e['field']}: {e['message']}" for e in safe_errors[:3]) or "Invalid request payload."
    logger.warning(
        "validation_error request_id=%s path=%s error_count=%d",
        request_id,
        request.url.path,
        len(safe_errors),
    )
    return JSONResponse(
        status_code=422,
        headers={"X-Request-ID": request_id},
        content={
            "detail": summary,
            "errors": safe_errors,
            "request_id": request_id,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex[:12]
    logger.error(
        "unhandled_error request_id=%s path=%s error_type=%s",
        request_id,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        headers={"X-Request-ID": request_id},
        content={
            "detail": "An unexpected error occurred while processing the request.",
            "request_id": request_id,
        },
    )


def _resolve_frontend_dist() -> Path | None:
    """Locate built Vite frontend directory for single-service deployment."""
    env_dir = os.getenv("FRONTEND_DIST_DIR", "").strip()
    candidates = []
    if env_dir:
        candidates.append(Path(env_dir))
    backend_dir = Path(__file__).resolve().parent.parent
    candidates.extend([backend_dir / "static", backend_dir.parent / "frontend" / "dist"])
    for cand in candidates:
        if cand.is_dir() and (cand / "index.html").is_file():
            return cand.resolve()
    return None


@app.get("/")
def root():
    dist_dir = _resolve_frontend_dist()
    if dist_dir is not None:
        return FileResponse(dist_dir / "index.html")
    return {
        "service": "briefready-api",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
        "frontend_dev_url": "http://localhost:5173",
    }


@app.get("/health")
def health(request: Request) -> Dict[str, object]:
    llm_enabled = os.getenv("LLM_ENABLED", "true").lower() not in ("0", "false", "no")
    groq_configured = bool(os.getenv("GROQ_API_KEY", "").strip())
    gemini_configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    return {
        "status": "ok",
        "service": "briefready-api",
        "llm_configured": bool(llm_enabled and (groq_configured or gemini_configured)),
        "llm_enabled": llm_enabled,
        "providers": {
            "primary": "groq",
            "secondary": "gemini",
            "fallback": "basic",
            "groq_configured": groq_configured,
            "gemini_configured": gemini_configured,
        },
        "storage": "none",
        "max_request_length": MAX_REQUEST_LENGTH,
        "max_reply_length": MAX_REPLY_LENGTH,
        "request_id": getattr(request.state, "request_id", None),
    }


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_endpoint(payload: AnalyzeRequest, request: Request) -> AnalyzeResponse:
    _check_rate_limit(request)
    rid = getattr(request.state, "request_id", None) or "-"
    logger.info(
        "analyze_received request_id=%s use_llm=%s request_chars=%d replies=%d",
        rid,
        payload.use_llm,
        len(payload.request_text),
        len(payload.replies) if payload.replies else (1 if payload.reply_text else 0),
    )
    try:
        res = analyze_request(payload)
        res.request_id = rid
        logger.info(
            "analyze_metrics request_id=%s items=%d conflicts=%d red_flags=%d mode=%s provider=%s model=%s latency_ms=%d fallback=%s",
            rid,
            len(res.review_items),
            len(res.conflicts),
            len(res.red_flags),
            res.verification.analysis_mode,
            res.verification.provider,
            res.verification.model_name or "none",
            res.evidence.latency_ms,
            res.verification.fallback_code or "none",
        )
        return res
    except ValueError as exc:
        logger.warning(
            "analyze_validation_error request_id=%s err=%s msg=%s",
            rid,
            type(exc).__name__,
            sanitize_error_text(exc),
        )
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(
            "analyze_failed request_id=%s err=%s cause=%s",
            rid,
            type(exc).__name__,
            sanitize_error_text(exc),
        )
        raise


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    """Serve static files or React index.html for client-side routes without shadowing API 404s."""
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    dist_dir = _resolve_frontend_dist()
    if dist_dir is None:
        raise HTTPException(status_code=404, detail="Frontend build directory not found.")
    target = (dist_dir / full_path).resolve()
    try:
        is_safe = target.is_relative_to(dist_dir)
    except ValueError:
        is_safe = False
    if full_path and is_safe and target.is_file():
        return FileResponse(target)
    return FileResponse(dist_dir / "index.html")


@app.post("/api/recompute", response_model=AnalyzeResponse)
def recompute_endpoint(payload: RecomputeRequest, request: Request) -> AnalyzeResponse:
    _check_rate_limit(request)
    rid = getattr(request.state, "request_id", None)
    try:
        res = recompute_from_edits(payload)
        res.request_id = rid
        logger.info(
            "recompute_metrics request_id=%s items=%d conflicts=%d",
            rid,
            len(res.review_items),
            len(res.conflicts),
        )
        return res
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    """Serve static files or React index.html for client-side routes without shadowing API 404s."""
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    dist_dir = _resolve_frontend_dist()
    if dist_dir is None:
        raise HTTPException(status_code=404, detail="Frontend build directory not found.")
    target = (dist_dir / full_path).resolve()
    try:
        is_safe = target.is_relative_to(dist_dir)
    except ValueError:
        is_safe = False
    if full_path and is_safe and target.is_file():
        return FileResponse(target)
    return FileResponse(dist_dir / "index.html")


@app.post("/api/v1/scope-check", response_model=ScopeCheckResponse)
@app.post("/api/scope-check", response_model=ScopeCheckResponse)
def scope_check_endpoint(payload: ScopeCheckRequest, request: Request) -> ScopeCheckResponse:
    _check_rate_limit(request)
    rid = getattr(request.state, "request_id", None)
    try:
        res = run_scope_check(payload)
        res.request_id = rid
        logger.info(
            "scope_check_metrics request_id=%s items=%d in_scope=%d new=%d changed=%d unclear=%d",
            rid,
            len(res.items),
            res.in_scope_count,
            res.new_item_count,
            res.changes_existing_count,
            res.unclear_count,
        )
        return res
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    """Serve static files or React index.html for client-side routes without shadowing API 404s."""
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    dist_dir = _resolve_frontend_dist()
    if dist_dir is None:
        raise HTTPException(status_code=404, detail="Frontend build directory not found.")
    target = (dist_dir / full_path).resolve()
    try:
        is_safe = target.is_relative_to(dist_dir)
    except ValueError:
        is_safe = False
    if full_path and is_safe and target.is_file():
        return FileResponse(target)
    return FileResponse(dist_dir / "index.html")
