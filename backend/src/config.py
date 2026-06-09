from __future__ import annotations

import os

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str  # REQUIRED — no default; set via DATABASE_URL env var
    database_url_sync: str = ""  # Optional — derived from database_url if empty
    secret_key: str  # REQUIRED — no default; set via SECRET_KEY env var
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    # Cookie attributes for JWT httpOnly cookie auth.
    cookie_secure: bool = True   # Override to False in dev (plain HTTP via Vite)
    cookie_domain: str | None = None  # Unset = host-only. Reserved for future use.
    agent_api_key: str = ""           # Deprecated: plaintext (back-compat only)
    agent_api_key_hash: str = ""      # Preferred: bcrypt hash of the agent API key
    agent_shared_key_enabled: bool = True  # F-02-03b: allow legacy shared key during cutover
    app_env: str = "development"
    log_level: str = "DEBUG"
    cors_origins: str = "http://localhost:5173"
    frontend_url: str = "http://localhost:5173"
    # First-run bootstrap admin. When the user table is empty at startup and
    # all three are set, a single admin is created. Leave unset in normal ops.
    bootstrap_admin_email: str = ""
    bootstrap_admin_name: str = ""
    bootstrap_admin_password: str = ""
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""  # without @ prefix; used for t.me deeplink
    upload_dir: str = os.getenv("UPLOAD_DIR", "/data/uploads")
    max_upload_size: int = int(os.getenv("MAX_UPLOAD_SIZE", str(50 * 1024 * 1024)))
    # Comma-separated list of allowed upload extensions (including the dot, e.g.
    # ".pdf,.png,.jpg").  Empty string means all extensions are permitted — this
    # preserves today's behaviour when the env var is not set.
    allowed_upload_extensions_raw: str = ""

    @field_validator("allowed_upload_extensions_raw", mode="before")
    @classmethod
    def _coerce_extensions_env(cls, v: object) -> str:
        """Accept None from env (unset var) as empty string."""
        if v is None:
            return ""
        return str(v)

    @property
    def allowed_upload_extensions(self) -> list[str]:
        """Parsed list of lowercase extensions.  Empty list → all allowed."""
        raw = self.allowed_upload_extensions_raw.strip()
        if not raw:
            return []
        return [e.strip().lower() for e in raw.split(",") if e.strip()]
    monitoring_enabled: bool = True
    monitoring_host_proc: str = "/host/proc"
    monitoring_host_sys: str = "/host/sys"
    monitoring_sample_interval_seconds: int = 60
    monitoring_retention_days: int = 7
    # Comma-separated "host_path:bucket_name" pairs.
    # Example: "<install-dir>/uploads:uploads,<install-dir>/data/genbank:genbank"
    monitoring_storage_paths: str = ""
    monitoring_container_names: str = "benchbuddy-api,benchbuddy-db,benchbuddy-frontend"
    monitoring_storage_du_cache_seconds: int = 600
    task_scheduler_interval_seconds: int = 300
    entity_links_self_heal_interval_seconds: int = 86_400

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def agent_auth_configured(self) -> bool:
        """True if agent auth is usable at boot.

        Either a legacy shared key is configured AND enabled, OR the shared
        key has been deliberately disabled (per-agent DB credentials are then
        the only path — we cannot check the DB at import time, so disabling
        the flag is treated as an explicit operator opt-in).
        """
        if not self.agent_shared_key_enabled:
            return True
        return bool(self.agent_api_key_hash) or bool(self.agent_api_key)


def validate_settings_for_environment(s: "Settings") -> None:
    """Fail-fast on misconfigurations that would silently break prod.

    F-02-03: after 97c5046 both agent key fields default to "", which means a
    misconfigured prod could boot with no agent auth at all (every API-key
    request would fall through to 401 → the agent integration silently breaks).
    Raise loudly at boot instead.
    """
    if s.app_env == "production" and not s.agent_auth_configured:
        raise RuntimeError(
            "Production startup blocked: agent auth is unconfigured. Either set "
            "AGENT_API_KEY_HASH (legacy shared key) or set "
            "AGENT_SHARED_KEY_ENABLED=false after minting per-agent keys."
        )


settings = Settings()
