"""Runtime configuration (12-factor: everything comes from the environment)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: _env(
        "DATABASE_URL", "postgresql+psycopg://statuetwin:statuetwin@localhost:5432/statuetwin"))
    redis_url: str = field(default_factory=lambda: _env("REDIS_URL", "redis://localhost:6379/0"))
    s3_endpoint: str = field(default_factory=lambda: _env("S3_ENDPOINT", "http://localhost:8333"))
    s3_access_key: str = field(default_factory=lambda: _env("S3_ACCESS_KEY", "statuetwin"))
    s3_secret_key: str = field(default_factory=lambda: _env("S3_SECRET_KEY", "change-me-local-only"))
    s3_bucket: str = field(default_factory=lambda: _env("S3_BUCKET", "statuetwin"))
    jwt_secret: str = field(default_factory=lambda: _env("JWT_SECRET", "dev-only-not-a-secret"))
    jwt_ttl_minutes: int = field(default_factory=lambda: int(_env("JWT_TTL_MINUTES", "480")))
    worker_token: str = field(default_factory=lambda: _env("WORKER_SERVICE_TOKEN", "dev-worker-token"))
    demo_assets_dir: str = field(default_factory=lambda: _env("DEMO_ASSETS_DIR", "/demo_assets"))
    exhibit_transfer_dir: str = field(default_factory=lambda: _env("EXHIBIT_TRANSFER_DIR", "/exhibit_transfer"))
    signing_key_path: str = field(default_factory=lambda: _env("SIGNING_KEY_PATH", "/keys/publisher_ed25519.pem"))
    seed_demo: bool = field(default_factory=lambda: _env("SEED_DEMO", "true").lower() == "true")
    demo_password: str = field(default_factory=lambda: _env("DEMO_PASSWORD", "StatueTwin-Demo-2026"))
    # QAS-2 tactic parameters (Milestone 2, Table 12)
    heartbeat_stale_seconds: int = field(default_factory=lambda: int(_env("HEARTBEAT_STALE_SECONDS", "20")))
    reaper_interval_seconds: int = field(default_factory=lambda: int(_env("REAPER_INTERVAL_SECONDS", "10")))
    max_attempts: int = field(default_factory=lambda: int(_env("JOB_MAX_ATTEMPTS", "3")))
    job_timeout_seconds: int = field(default_factory=lambda: int(_env("JOB_TIMEOUT_SECONDS", "600")))
    queue_max_length: int = field(default_factory=lambda: int(_env("QUEUE_MAX_LENGTH", "500")))
    login_lockout_attempts: int = field(default_factory=lambda: int(_env("LOGIN_LOCKOUT_ATTEMPTS", "5")))
    run_reaper: bool = field(default_factory=lambda: _env("RUN_REAPER", "true").lower() == "true")
    max_upload_bytes: int = field(default_factory=lambda: int(_env("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024))))


settings = Settings()
