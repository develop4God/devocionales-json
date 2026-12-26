"""RAG answer: retrieve the reader's language-restricted devotionals, ask Claude to answer
from them only, validate the reply, and audit the call. The Claude client, the query
embedder and the audit log are injected, so the whole path is testable without the
network or the embedding model.
"""

import threading
import time
from datetime import UTC, datetime

import anthropic
import httpx2
from pydantic import BaseModel, ValidationError

from semantic_search_service.audit import query_fingerprint
from semantic_search_service.config import MAX_TOP_K
from semantic_search_service.pricing import estimate_cost
from semantic_search_service.prompts import (
    OUTPUT_SCHEMA,
    SYSTEM_PROMPT,
    build_user_prompt,
)

MAX_QUERY_CHARS = 2000
MAX_ATTEMPTS = 3
# Transport failures after the request left: the model may have run, so the call may be billed.
_SENT_ERRORS = (
    httpx2.ReadTimeout,
    httpx2.WriteTimeout,
    httpx2.ReadError,
    httpx2.WriteError,
    httpx2.RemoteProtocolError,
)
BACKFILL = 10  # extra hits fetched so ones dropped for missing content can be replaced


class AskUnavailableError(RuntimeError):
    """The model service could not answer (network, rate limit, server error)."""


class AskInputError(ValueError):
    """The caller's request is invalid; any other ValueError is a server fault."""


def _is_missing_credentials(error):
    # The SDK raises a bare TypeError, not an APIError, when no credentials are configured.
    return isinstance(error, TypeError) and "authentication method" in str(error)


class _ModelAnswer(BaseModel):
    answer: str
    cited: list[object]
    urgent_support: bool


def _valid_citations(cited, source_count):
    """1-based passage numbers the model cited, keeping only real integers in range, once each."""
    seen = []
    for n in cited:
        if isinstance(n, bool) or not isinstance(n, int):
            continue
        if 1 <= n <= source_count and n not in seen:
            seen.append(n)
    return seen


class AskService:
    def __init__(self, index, store, client, embed_fn, settings, audit):
        self.index = index
        self.store = store
        self.client = client
        self.embed_fn = embed_fn
        self.settings = settings
        self.audit = audit
        if estimate_cost(settings.ask_model, 1, 1) is None:
            # Without a price the daily budget could not be enforced, so refuse to run.
            raise ValueError(f"no pricing for model {settings.ask_model!r}; add it to pricing.PRICES")
        self._lock = threading.Lock()
        self._spend_day = None
        self._spent = 0.0  # real spend today (seeded from the audit log)
        self._reserved = 0.0  # worst-case cost of calls currently in flight

    def _fingerprint(self, query):
        key = self.settings.audit_hmac_key
        return query_fingerprint(query, key.get_secret_value() if key else None)

    def _worst_case_cost(self, request):
        """Upper bound for one call: every prompt byte as a token (a token is at least one byte) plus max_tokens out."""
        prompt_bytes = len(request["system"].encode("utf-8")) + sum(
            len(message["content"].encode("utf-8")) for message in request["messages"]
        )
        return estimate_cost(request["model"], prompt_bytes, request["max_tokens"])

    def _reserve(self, amount):
        """Atomically check the daily budget and hold `amount` of it for an in-flight call.

        Checking spend and recording it in two steps would let concurrent requests all pass
        the check before any spend is recorded, so the check and the hold happen under one lock.
        """
        today = datetime.now(UTC).date()
        with self._lock:
            if self._spend_day != today:  # first call, or a new UTC day: reseed from the audit log
                self._spend_day, self._spent = today, self.audit.spent_today()
            if self._spent + self._reserved + amount > self.settings.ask_daily_budget_usd:
                return False
            self._reserved += amount
            return True

    def _release(self, amount):
        with self._lock:
            self._reserved -= amount

    def _add_spend(self, cost):
        if cost:
            with self._lock:
                self._spent += cost

    def ask(self, query, language, top_k=None, dry_run=False):
        top_k = self.settings.ask_top_k if top_k is None else top_k
        self._validate(query, language, top_k)

        hits = self.index.search(self.embed_fn(query), language=language, top_n=top_k + BACKFILL)
        sources = self.store.attach(hits, language, limit=top_k)
        base = {"language": language, "sources": sources, "model": self.settings.ask_model}

        if not sources:
            return self._finish(query, base, status="no_sources", dry_run=dry_run)

        request = {
            "model": self.settings.ask_model,
            "max_tokens": self.settings.ask_max_tokens,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": build_user_prompt(query, sources, language)}],
        }

        if dry_run:
            try:
                counted = self.client.messages.count_tokens(
                    model=request["model"], system=request["system"], messages=request["messages"]
                )
            except (anthropic.APIError, TypeError) as error:
                raise self._unavailable(error, query, base, dry_run=True) from error
            estimate = {
                "input_tokens": counted.input_tokens,
                "max_output_tokens": request["max_tokens"],
                "max_cost_usd": estimate_cost(request["model"], counted.input_tokens, request["max_tokens"]),
            }
            return self._finish(query, base, status="dry_run", dry_run=True, estimate=estimate)

        worst_case = self._worst_case_cost(request)
        if not self._reserve(worst_case):
            self.audit.record(
                status="budget_exhausted",
                dry_run=False,
                model=self.settings.ask_model,
                language=language,
                query_fingerprint=self._fingerprint(query),
                retrieved_ids=[s["id"] for s in sources],
            )
            raise AskUnavailableError("daily budget reached")

        try:
            try:
                response = self._create(request)
            except (anthropic.APIError, TypeError) as error:
                cost = worst_case if isinstance(error.__cause__, _SENT_ERRORS) else None
                raise self._unavailable(error, query, base, cost=cost) from error

            return self._interpret(query, base, response)
        finally:
            self._release(worst_case)  # real spend, if any, was recorded before this

    def _create(self, request):
        """Call the model, retrying only explicit rejections (429, 5xx), which are not billed."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return self.client.messages.create(
                    **request,
                    # Thinking counts toward max_tokens, so keep it short enough to leave room for the answer.
                    output_config={"effort": "low", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
                )
            except anthropic.APIStatusError as error:
                if attempt == MAX_ATTEMPTS or not (error.status_code == 429 or error.status_code >= 500):
                    raise
                time.sleep(0.5 * 2 ** (attempt - 1))

    def _unavailable(self, error, query, base, dry_run=False, cost=None):
        """Audit a failed model call and return the error to raise; unrelated TypeErrors propagate."""
        if isinstance(error, TypeError) and not _is_missing_credentials(error):
            raise error
        self._add_spend(cost)
        self.audit.record(
            status="error",
            error=type(error).__name__,
            model=base["model"],
            language=base["language"],
            query_fingerprint=self._fingerprint(query),
            retrieved_ids=[s["id"] for s in base["sources"]],
            dry_run=dry_run,
            cost_usd=cost,
        )
        return AskUnavailableError(f"model call failed: {type(error).__name__}")

    def _validate(self, query, language, top_k):
        if not query or not query.strip():
            raise AskInputError("query must not be blank")
        if len(query) > MAX_QUERY_CHARS:
            raise AskInputError(f"query is longer than {MAX_QUERY_CHARS} characters")
        if language not in self.index.languages:
            raise AskInputError(f"unknown language {language!r}; expected one of {self.index.languages}")
        if not 1 <= top_k <= MAX_TOP_K:
            raise AskInputError(f"top_k must be between 1 and {MAX_TOP_K}")

    def _interpret(self, query, base, response):
        usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
        extra = {"usage": usage, "request_id": response._request_id}

        if response.stop_reason == "refusal":
            return self._finish(query, base, status="refused", **extra)
        if response.stop_reason == "max_tokens":
            return self._finish(query, base, status="truncated", **extra)

        text = next((block.text for block in response.content if block.type == "text"), "")
        try:
            parsed = _ModelAnswer.model_validate_json(text)
        except ValidationError:
            return self._finish(query, base, status="invalid_response", **extra)

        numbers = _valid_citations(parsed.cited, len(base["sources"]))
        return self._finish(
            query,
            base,
            status="ok",
            answer=parsed.answer,
            citations=[base["sources"][n - 1]["id"] for n in numbers],
            urgent_support=parsed.urgent_support,
            **extra,
        )

    def _finish(self, query, base, status, dry_run=False, estimate=None, **fields):
        usage = fields.get("usage")
        result = {
            "status": status,
            "answer": "",
            "citations": [],
            "urgent_support": None,  # unknown unless the model judged it
            "usage": usage,
            "cost_usd": estimate_cost(base["model"], **usage) if usage else None,
            "request_id": None,
            "estimate": estimate,
            **fields,
            "sources": base["sources"],
        }
        result["grounded"] = bool(result["citations"])
        if usage:
            result["cost_usd"] = estimate_cost(base["model"], usage["input_tokens"], usage["output_tokens"])

        if not dry_run:
            self._add_spend(result["cost_usd"])
        self.audit.record(
            status=status,
            dry_run=dry_run,
            model=base["model"],
            language=base["language"],
            query_fingerprint=self._fingerprint(query),
            request_id=result["request_id"],
            retrieved_ids=[s["id"] for s in base["sources"]],
            cited_ids=result["citations"],
            urgent_support=result["urgent_support"],
            input_tokens=usage["input_tokens"] if usage else (estimate or {}).get("input_tokens"),
            output_tokens=usage["output_tokens"] if usage else None,
            cost_usd=result["cost_usd"] if usage else (estimate or {}).get("max_cost_usd"),
        )
        return result
