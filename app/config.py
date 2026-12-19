import os
from typing import Any


def _environment_flag(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default

    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value.")


def load_config() -> dict[str, Any]:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    debug = _environment_flag("FLASK_DEBUG", app_env == "development")
    testing = _environment_flag("TESTING", False)
    if app_env == "production":
        debug = False

    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql+psycopg2://", 1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://", "postgresql+psycopg2://", 1
        )

    cors_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]
    turnstile_allowed_hostnames = [
        hostname.strip().lower()
        for hostname in os.getenv("TURNSTILE_ALLOWED_HOSTNAMES", "").split(",")
        if hostname.strip()
    ]
    trusted_proxy_hops_value = os.getenv(
        "TRUSTED_PROXY_HOPS", "1" if app_env == "production" else "0"
    )
    try:
        trusted_proxy_hops = int(trusted_proxy_hops_value)
    except ValueError as error:
        raise ValueError(
            "TRUSTED_PROXY_HOPS must be a non-negative integer."
        ) from error
    if trusted_proxy_hops < 0:
        raise ValueError("TRUSTED_PROXY_HOPS must be a non-negative integer.")

    return {
        "APP_ENV": app_env,
        "DEBUG": debug,
        "TESTING": testing,
        "DATABASE_URL": database_url,
        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SECRET_KEY": os.getenv("SECRET_KEY"),
        "JWT_SECRET_KEY": os.getenv("JWT_SECRET_KEY"),
        "CORS_ORIGINS": cors_origins,
        "MAX_CONTENT_LENGTH": 64 * 1024,
        "HONEYPOT_ENABLED": _environment_flag("HONEYPOT_ENABLED", True),
        "TURNSTILE_ENABLED": _environment_flag(
            "TURNSTILE_ENABLED", app_env == "production"
        ),
        "TURNSTILE_SECRET_KEY": os.getenv("TURNSTILE_SECRET_KEY"),
        "TURNSTILE_ALLOWED_HOSTNAMES": turnstile_allowed_hostnames,
        "RATELIMIT_STORAGE_URI": os.getenv(
            "RATELIMIT_STORAGE_URI", os.getenv("REDIS_URL", "memory://")
        ).strip(),
        "RATELIMIT_ENABLED": _environment_flag(
            "RATELIMIT_ENABLED", not testing
        ),
        "RATELIMIT_HEADERS_ENABLED": True,
        "TRUSTED_PROXY_HOPS": trusted_proxy_hops,
    }
