"""Thin HTTP wrapper over search.py/embed.py — the one place a web page or
the Flutter app calls into, instead of each client shipping its own
brute-force search and its own copy of the bge-m3 model.

Run locally:
    uv run uvicorn semantic_search_service.api:app --reload

Endpoints:
    POST /search        {"query": str, "language": str, "top_n": 1..50}  -> [{id, score, language, version, date,
                                                                       versiculo, reflexion, para_meditar,
                                                                       oracion, tags}]
    GET  /related/{id}   ?top_n=5   (same language as the entry)         -> [{id, score}]
    GET  /manifest/version                                                 -> {version, count}
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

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


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    language: str
    top_n: int = Field(default=10, ge=1, le=MAX_TOP_N)

    @field_validator("query")
    @classmethod
    def query_not_blank(cls, value):
        if not value.strip():
            raise ValueError("query must not be blank")
        return value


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
