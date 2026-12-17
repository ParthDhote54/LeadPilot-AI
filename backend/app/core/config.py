from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEADPILOT_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./leadpilot.db"
    model_mode: Literal["auto", "gemini", "offline"] = "auto"
    gemini_model: str = "gemini-3.1-flash-lite"
    prompt_version: Literal["v1", "v2", "v3"] = "v3"
    model_timeout: float = Field(15, gt=0, le=45)
    review_threshold: float = Field(.70, ge=0, le=1)
    clarification_hours: int = Field(48, ge=1, le=168)
    outbound_limit: int = Field(3, ge=1, le=3)
    quiet_start: int = Field(20, ge=0, le=23)
    quiet_end: int = Field(8, ge=0, le=23)
    quiet_timezone: str = "Asia/Kolkata"
    max_attempts: int = Field(4, ge=1, le=8)
    inbound_limit: int = Field(30, ge=1)
    ingress_key: SecretStr = SecretStr("")
    operator_key: SecretStr = SecretStr("")
    fault_injection: bool = False
    worker_enabled: bool = True
    trace_enabled: bool = False

    @model_validator(mode="after")
    def production_guards(self):
        if self.environment == "production":
            secrets = [self.ingress_key.get_secret_value(), self.operator_key.get_secret_value()]
            if min(map(len, secrets)) < 32 or secrets[0] == secrets[1]:
                raise ValueError("Production requires distinct ingress and operator keys of at least 32 characters")
            if self.fault_injection or not self.database_url.startswith(("postgresql", "postgres:")):
                raise ValueError("Production requires PostgreSQL and disabled fault injection")
        return self


class Clock:
    def __init__(self, fixed: datetime | None = None):
        self.fixed = fixed
        self.offset = timedelta()
        self.lock = Lock()

    def now(self) -> datetime:
        with self.lock:
            return (self.fixed or datetime.now(timezone.utc)) + self.offset

    def advance(self, hours: int) -> datetime:
        with self.lock:
            self.offset += timedelta(hours=hours)
        return self.now()

