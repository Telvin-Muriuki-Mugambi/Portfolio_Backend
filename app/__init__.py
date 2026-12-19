from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import load_config
from app.errors import register_error_handlers
from app.extensions import db, jwt, limiter, ma, migrate

# Register model metadata before Flask-Migrate initializes.
from app import models as _models
from app.auth import auth_bp
from app.routes import api_bp


def create_app(config: Mapping[str, Any] | None = None) -> Flask:
    load_dotenv()

    app = Flask(__name__)
    app.config.from_mapping(load_config())
    if config is not None:
        app.config.update(config)
    if app.config["TESTING"] and (
        config is None or "RATELIMIT_ENABLED" not in config
    ):
        app.config["RATELIMIT_ENABLED"] = False

    cors_origins = app.config.get("CORS_ORIGINS")
    if not isinstance(cors_origins, (list, tuple)) or not all(
        isinstance(origin, str) and origin.strip()
        for origin in cors_origins
    ):
        raise ValueError("CORS_ORIGINS must be a list of non-empty origins.")
    normalized_origins = []
    for origin in cors_origins:
        origin = origin.strip()
        parsed_origin = urlsplit(origin)
        if "*" in origin:
            raise ValueError(
                "CORS_ORIGINS must list explicit origins; wildcards are not allowed."
            )
        if (
            parsed_origin.scheme not in {"http", "https"}
            or not parsed_origin.netloc
            or not parsed_origin.hostname
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.username is not None
            or parsed_origin.password is not None
        ):
            raise ValueError(
                "CORS_ORIGINS must contain exact HTTP or HTTPS origins only."
            )
        try:
            port = parsed_origin.port
        except ValueError as error:
            raise ValueError("CORS_ORIGINS contains an invalid port.") from error
        scheme = parsed_origin.scheme.lower()
        hostname = parsed_origin.hostname.lower()
        authority = f"[{hostname}]" if ":" in hostname else hostname
        if port is not None and not (
            (scheme == "https" and port == 443)
            or (scheme == "http" and port == 80)
        ):
            authority = f"{authority}:{port}"
        normalized_origins.append(f"{scheme}://{authority}")
    app.config["CORS_ORIGINS"] = normalized_origins
    cors_origins = normalized_origins

    required_settings = {
        "DATABASE_URL": "SQLALCHEMY_DATABASE_URI",
        "SECRET_KEY": "SECRET_KEY",
        "JWT_SECRET_KEY": "JWT_SECRET_KEY",
    }
    missing_settings = [
        environment_name
        for environment_name, config_key in required_settings.items()
        if not app.config.get(config_key)
    ]
    if missing_settings:
        names = ", ".join(missing_settings)
        raise RuntimeError(f"Missing required application settings: {names}")

    if app.config["TURNSTILE_ENABLED"]:
        if not app.config["TURNSTILE_SECRET_KEY"]:
            raise RuntimeError(
                "TURNSTILE_SECRET_KEY is required when Turnstile is enabled."
            )
        if not app.config["TURNSTILE_ALLOWED_HOSTNAMES"]:
            raise RuntimeError(
                "TURNSTILE_ALLOWED_HOSTNAMES is required when Turnstile is enabled."
            )
    if app.config["APP_ENV"] == "production":
        if app.config["TESTING"]:
            raise RuntimeError("TESTING must be false in production.")
        if not cors_origins or any(
            urlsplit(origin).scheme != "https"
            or urlsplit(origin).hostname in {"localhost", "127.0.0.1", "::1"}
            for origin in cors_origins
        ):
            raise RuntimeError(
                "Production CORS_ORIGINS must contain HTTPS public origins only."
            )
        if not app.config["TURNSTILE_ENABLED"]:
            raise RuntimeError("TURNSTILE_ENABLED must be true in production.")
        if not app.config["HONEYPOT_ENABLED"]:
            raise RuntimeError("HONEYPOT_ENABLED must be true in production.")
        storage_uri = app.config["RATELIMIT_STORAGE_URI"]
        if not storage_uri.startswith(("redis://", "rediss://")):
            raise RuntimeError(
                "A Redis rate-limit storage URI is required in production."
            )
        if not app.config["RATELIMIT_ENABLED"]:
            raise RuntimeError("RATELIMIT_ENABLED must be true in production.")
        if app.config["TRUSTED_PROXY_HOPS"] < 1:
            raise RuntimeError(
                "TRUSTED_PROXY_HOPS must be at least 1 in production."
            )

    trusted_proxy_hops = app.config["TRUSTED_PROXY_HOPS"]
    if trusted_proxy_hops:
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=trusted_proxy_hops,
            x_proto=trusted_proxy_hops,
        )

    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    CORS(
        app,
        origins=cors_origins,
        supports_credentials=True,
        allow_headers=["Authorization", "Content-Type"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        max_age=600,
    )
    register_error_handlers(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    return app
