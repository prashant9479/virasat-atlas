"""Application settings, loaded from the environment and an optional .env file."""
from pathlib import Path
from typing import List

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent
INSECURE_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite+aiosqlite:///./virasat.db"
    # PostgreSQL only: the PostGIS extension makes "near me" queries fast. Some free hosts lack it: set USE_POSTGIS=false there.
    USE_POSTGIS: bool = True
    DB_SSL: bool | None = None   # None = automatic: on for hosted databases (a real hostname or sslmode=require), off for localhost
    # Hosts that sign with their own authority (Supabase) need it to verify the server, e.g. certs/supabase-ca.crt.
    DB_SSL_ROOT_CERT: str | None = None
    SECRET_KEY: str = INSECURE_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALLOWED_ORIGINS: str = "http://localhost:8000"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    MEDIA_DIR: str = str(BASE_DIR / "media")
    MAX_UPLOAD_MB: int = 8
    # 3D scans are far larger than documents, so reviewed model imports get their own limit.
    MAX_MODEL_MB: int = Field(40, ge=1, le=100)

    GEMINI_API_KEY: str = ""
    # Demo mode lets a judge enter Preserve with one click. Off unless DEMO_MODE=true; the account comes from the environment.
    DEMO_MODE: bool = False
    DEMO_RESEARCHER_EMAIL: str = "researcher@virasat.local"
    DEMO_RESEARCHER_PASSWORD: SecretStr = SecretStr("")
    # Satellite tiles for the Aerial 3D view (MapTiler free key). Fetched by the server; the key never reaches the browser.
    MAPTILER_KEY: SecretStr = SecretStr("")
    TILES_DAILY: int = Field(3000, ge=0, le=100000)
    TILES_CACHE_DIR: str = ""
    # Where printed QR codes (monument passport) point: the public site, so they work on any phone.
    PUBLIC_SITE_URL: str = "https://virasat-atlas.onrender.com"      # empty = cache/tiles inside the project
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    SEMANTIC_MODEL: str = ""
    TESSERACT_CMD: str = ""
    TESSDATA_PREFIX: str = ""
    LIBREOFFICE_CMD: str = ""
    SKETCHFAB_API_TOKEN: SecretStr = SecretStr("")
    ADAPTION_API_KEY: SecretStr = SecretStr("")
    ADAPTION_ORGANIZATION_ID: str = ""
    ADAPTION_MODEL: str = ""
    # Free MyMemory translation has a small daily allowance per server; this guards it.
    # Optional Gemini page reading for scans: pages per day this server may send to Google.
    GEMINI_OCR_DAILY_PAGES: int = Field(40, ge=0, le=5000)
    # Free-tier guards for the Gemini features that answer public questions and identify photos.
    ASK_DAILY_QUESTIONS: int = Field(100, ge=0, le=10000)
    RECOGNIZE_DAILY_PHOTOS: int = Field(30, ge=0, le=1000)
    # Gemini translation calls per day (better on heritage terms and names than the free service).
    TRANSLATE_AI_DAILY: int = Field(60, ge=0, le=5000)
    # Visitor photo contributions: a daily cap for the whole server and a per-visitor hourly cap.
    CONTRIBUTIONS_DAILY: int = Field(300, ge=0, le=100000)
    CONTRIBUTIONS_PER_HOUR: int = Field(15, ge=0, le=1000)
    TRANSLATE_DAILY_CHARS: int = Field(4000, ge=0, le=100000)
    AI_PAID_ENABLED: bool = False
    AI_INPUT_USD_PER_MILLION: float = Field(0, ge=0, allow_inf_nan=False)
    AI_OUTPUT_USD_PER_MILLION: float = Field(0, ge=0, allow_inf_nan=False)
    AI_TOTAL_BUDGET_USD: float = Field(0, ge=0, le=1000, allow_inf_nan=False)
    AI_JOB_CEILING_USD: float = Field(0, ge=0, le=10, allow_inf_nan=False)

    @model_validator(mode="after")
    def _refuse_default_secret_in_production(self) -> "Settings":
        if self.APP_ENV == "production" and self.SECRET_KEY == INSECURE_SECRET:
            raise ValueError("SECRET_KEY must be set when APP_ENV=production")
        return self

    @field_validator("*", mode="before")
    @classmethod
    def strip_pasted_whitespace(cls, value):
        """Hosting dashboards keep a stray space or line break pasted into a value ("false\\n"). Ignore it."""
        return value.strip() if isinstance(value, str) else value

    @field_validator("DATABASE_URL")
    @classmethod
    def normalise_database_url(cls, value: str) -> str:
        """Hosted databases (Neon, Supabase, Render) hand out postgres:// or postgresql:// addresses with ?sslmode=require.
        The async driver wants postgresql+asyncpg:// and takes SSL as an option, not as a query string."""
        value = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                value = "postgresql+asyncpg://" + value[len(prefix):]
        return value

    @model_validator(mode="after")
    def ssl_from_address(self):
        if self.DATABASE_URL.startswith("postgresql"):
            parts = urlsplit(self.DATABASE_URL)
            query = parse_qsl(parts.query, keep_blank_values=True)
            wants_ssl = any(k == "sslmode" and v in ("require", "verify-ca", "verify-full", "prefer") for k, v in query) \
                or any(k == "ssl" and v in ("require", "true", "1") for k, v in query)
            kept = [(k, v) for k, v in query if k not in ("sslmode", "ssl", "channel_binding", "options")]
            host = (parts.hostname or "").lower()
            hosted = "." in host and host not in ("localhost", "127.0.0.1")
            if self.DB_SSL is None:
                self.DB_SSL = bool(wants_ssl or hosted)
            self.DATABASE_URL = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))
        return self

    def db_connect_args(self) -> dict:
        """Driver options: SSL with full certificate checks, against DB_SSL_ROOT_CERT when one is given."""
        if not (self.is_postgres and self.DB_SSL):
            return {}
        if not self.DB_SSL_ROOT_CERT:
            return {"ssl": True}
        import ssl

        path = Path(self.DB_SSL_ROOT_CERT)
        if not path.is_absolute():
            path = BASE_DIR / path
        return {"ssl": ssl.create_default_context(cafile=str(path))}

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql")

    @property
    def use_postgis(self) -> bool:
        return self.is_postgres and self.USE_POSTGIS

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024


settings = Settings()
