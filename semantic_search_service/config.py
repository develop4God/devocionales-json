"""12-factor config for the semantic search service: env vars (optionally
via a .env file) are the source of truth, with the existing repo-relative
layout as the only hardcoded fallback — so a deployment, container, or
packaged install can repoint every path without touching code.
"""

from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent
MAX_TOP_K = 10  # most passages one /ask call may retrieve


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SEMANTIC_SEARCH_", env_file=".env", extra="ignore")

    data_dir: Path = ROOT / "semantic_search"
    model_name: str = "BAAI/bge-m3"

    # /ask (RAG answer). Credentials come from the SDK's own resolution
    # (ANTHROPIC_API_KEY or `ant auth login`), never from this class.
    ask_model: str = "claude-haiku-5-5"
    ask_max_tokens: int = 1500
    ask_top_k: int = Field(default=4, ge=1, le=MAX_TOP_K)
    audit_log_path: Path = ROOT / "ask_audit.jsonl"

    # /ask spends money, so it is off unless enabled, needs a bearer token, and stops at a daily cap.
    # Per-client rate limiting belongs at the reverse proxy / API gateway.
    ask_enabled: bool = False
    ask_api_token: SecretStr | None = None
    ask_daily_budget_usd: float = Field(default=5.0, gt=0)
    # Secret key for the audit query fingerprint (HMAC). Without it, no fingerprint is written.
    audit_hmac_key: SecretStr | None = None

    @model_validator(mode="after")
    def _ask_requires_a_token(self):
        if self.ask_enabled and not (self.ask_api_token and self.ask_api_token.get_secret_value()):
            raise ValueError("ask_enabled requires a non-empty ask_api_token")
        return self


settings = Settings()
