"""Thin HTTP wrapper over search.py/embed.py — the one place a web page or
the Flutter app calls into, instead of each client shipping its own
brute-force search and its own copy of the bge-m3 model.

Run locally:
    uv run uvicorn semantic_search_service.api:app --reload

/ask spends money, so it is off unless SEMANTIC_SEARCH_ASK_ENABLED=true, then needs
SEMANTIC_SEARCH_ASK_API_TOKEN (sent as "Authorization: Bearer <token>"), stops at
SEMANTIC_SEARCH_ASK_DAILY_BUDGET_USD, and writes a keyed audit fingerprint only when
SEMANTIC_SEARCH_AUDIT_HMAC_KEY is set. Put per-client rate limiting at the reverse proxy.
urgent_support is null when the model gave no usable answer (dry_run, no_sources,
refused, truncated, invalid_response): clients must not read null as "not urgent".
The daily budget is tracked per process and reseeded from the audit log, so run /ask with a
single worker and keep the audit log on persistent storage.

Endpoints:
    POST /ask           {"query": str, "language": str, "top_k": 1..10, "dry_run": bool}
                                                                        -> {status, answer, citations, grounded,
                                                                            urgent_support, sources, usage, cost_usd,
                                                                            request_id, estimate}
    POST /search        {"query": str, "language": str, "top_n": 1..50}  -> [{id, score, language, version, date,
                                                                       versiculo, reflexion, para_meditar,
                                                                       oracion, tags}]
    GET  /related/{id}   ?top_n=5   (same language as the entry)         -> [{id, score}]
    GET  /manifest/version                                                 -> {version, count}
"""

import hmac
import threading
from contextlib import asynccontextmanager

import anthropic
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from semantic_search_service.ask import (
    MAX_QUERY_CHARS,
    MAX_TOP_K,
    AskInputError,
    AskService,
    AskUnavailableError,
)
from semantic_search_service.audit import AuditLog
from semantic_search_service.config import settings
from semantic_search_service.content_store import ContentStore
from semantic_search_service.embed import embed
from semantic_search_service.search import SearchIndex

MAX_TOP_N = 50
BACKFILL = 10  # extra hits fetched so hits dropped for missing content can be replaced


@asynccontextmanager
async def lifespan(_app):
    """Build the index and content store at startup: a corrupt corpus must fail the deploy, not the first user request."""
    get_index()
    get_store()
    yield


app = FastAPI(title="Devocionales Semantic Search", lifespan=lifespan)
_index = None
_store = None
_ask_service = None
_ask_service_lock = threading.Lock()


def get_index():
    global _index
    if _index is None:
        _index = SearchIndex()
    return _index


def get_store():
    """One shared ContentStore: building it parses the whole corpus, so never per request."""
    global _store
    if _store is None:
        _store = ContentStore()
    return _store


def _reject_blank(value):
    if not value.strip():
        raise ValueError("query must not be blank")
    return value


def get_ask_service():
    """One shared AskService. The Claude client resolves its own credentials
    (ANTHROPIC_API_KEY or `ant auth login`) and is built lazily, so the rest of
    the API works without them."""
    global _ask_service
    with _ask_service_lock:  # two instances would mean two budget ledgers
        if _ask_service is None:
            _ask_service = AskService(
                index=get_index(),
                store=get_store(),
                # AskService retries only unbilled rejections, so one reservation covers one billable call.
                client=anthropic.Anthropic(max_retries=0),
                embed_fn=embed,
                settings=settings,
                audit=AuditLog(settings.audit_log_path),
            )
    return _ask_service


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    language: str
    top_n: int = Field(default=10, ge=1, le=MAX_TOP_N)

    _query_not_blank = field_validator("query")(_reject_blank)


class RelatedResult(BaseModel):
    id: str
    score: float


class SearchResult(RelatedResult):
    language: str
    version: str
    date: str
    versiculo: str
    reflexion: str
    para_meditar: list[dict]
    oracion: str
    tags: list[str]


@app.post("/search", response_model=list[SearchResult])
def search(request: SearchRequest):
    index = get_index()
    if request.language not in index.languages:
        raise HTTPException(status_code=422, detail=f"unknown language {request.language!r}; expected one of {index.languages}")
    query_vector = embed(request.query)
    hits = index.search(query_vector, language=request.language, top_n=request.top_n + BACKFILL)
    return get_store().attach(hits, request.language, limit=request.top_n)


@app.get("/related/{entry_id}", response_model=list[RelatedResult])
def related(entry_id: str, top_n: int = Query(5, ge=1, le=MAX_TOP_N)):
    index = get_index()
    try:
        results = index.related(entry_id, top_n=top_n)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"id not found: {entry_id}")
    return [RelatedResult(id=rid, score=score) for rid, score in results]


@app.get("/manifest/version")
def manifest_version():
    index = get_index()
    return {"version": index.version, "count": len(index)}


class AskRequest(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_QUERY_CHARS)
    language: str
    top_k: int | None = Field(default=None, ge=1, le=MAX_TOP_K)
    dry_run: bool = False

    _query_not_blank = field_validator("query")(_reject_blank)


class AskResponse(BaseModel):
    status: str
    answer: str
    citations: list[str]
    grounded: bool
    urgent_support: bool | None  # None: the model gave no usable answer
    sources: list[SearchResult]
    usage: dict | None
    cost_usd: float | None
    request_id: str | None
    estimate: dict | None


def require_ask_access(authorization: str | None = Header(default=None)):
    """/ask spends money: 404 while disabled, and a bearer token (constant-time compared) once enabled."""
    if not settings.ask_enabled:
        raise HTTPException(status_code=404)
    scheme, _, supplied = (authorization or "").partition(" ")
    expected = settings.ask_api_token.get_secret_value()
    if scheme.lower() != "bearer" or not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="invalid or missing token", headers={"WWW-Authenticate": "Bearer"})


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(require_ask_access)])
def ask(request: AskRequest):
    try:
        return get_ask_service().ask(request.query, request.language, top_k=request.top_k, dry_run=request.dry_run)
    except AskInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except AskUnavailableError as error:
        raise HTTPException(status_code=503, detail="answer service unavailable") from error
