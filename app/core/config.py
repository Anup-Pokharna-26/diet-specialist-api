"""
app/core/config.py

WHY THIS FILE EXISTS (read this before the code):
---------------------------------------------------
Beginners scatter `os.getenv("DATABASE_URL")` calls all over their codebase.
That's fragile: no type checking, no defaults, no single source of truth,
and if a variable is missing you find out at runtime deep inside some
random function — usually in production, at the worst time.

Enterprise pattern: ONE Settings class, loaded ONCE, imported everywhere.
Pydantic validates every value's type the moment the app starts. If you
forget an env var or typo a URL, the app refuses to boot with a clear
error — instead of failing mysteriously 10 requests later.

This is one of the most common "why did you structure it this way?"
interview questions for FastAPI roles. Know this file cold.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ---- App metadata ----
    APP_NAME: str = "Diet Specialist API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # ---- Database ----
    DATABASE_URL: str  # no default on purpose: force it to come from .env

    # ---- Gemini AI ----
    GEMINI_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.0-flash"

    # ---- Auth ----
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # This tells pydantic-settings: "read values from a file named .env"
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    """
    Why @lru_cache?
    ---------------
    Without it, every single import of `get_settings()` would re-read and
    re-parse the .env file. @lru_cache means Python computes the Settings
    object ONCE on first call, then returns the cached object forever
    after. Cheap, and guarantees every part of your app sees identical
    config -- no drift.

    Why a function instead of a plain module-level `settings = Settings()`?
    -------------------------------------------------------------------
    Because FastAPI's dependency injection system (Depends) works with
    callables. Later, in tests, you can override this function to inject
    FAKE settings (e.g. a test database URL) without touching real code.
    That's the same trick professionals use to keep tests isolated.
    """
    return Settings()
