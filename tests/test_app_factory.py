import os
import unittest
from unittest.mock import patch

from flask import jsonify

from app import create_app
from app.config import load_config
from app.extensions import db


class AppFactoryTests(unittest.TestCase):
    def test_loads_environment_and_registers_extensions(self) -> None:
        settings = {
            "DATABASE_URL": "postgres://user:pass@localhost:5432/portfolio",
            "SECRET_KEY": "session-secret",
            "JWT_SECRET_KEY": "jwt-secret",
            "CORS_ORIGINS": " https://portfolio.example, https://admin.example ",
            "APP_ENV": "production",
            "FLASK_DEBUG": "true",
            "TURNSTILE_SECRET_KEY": "test-turnstile-secret",
            "TURNSTILE_ALLOWED_HOSTNAMES": "portfolio.example,admin.example",
            "RATELIMIT_STORAGE_URI": "redis://localhost:6379/0",
        }
        with patch.dict(os.environ, settings, clear=True), patch("app.load_dotenv"):
            app = create_app()

        self.assertEqual(app.config["APP_ENV"], "production")
        self.assertFalse(app.config["DEBUG"])
        self.assertEqual(
            app.config["CORS_ORIGINS"],
            ["https://portfolio.example", "https://admin.example"],
        )
        self.assertEqual(
            app.config["SQLALCHEMY_DATABASE_URI"],
            "postgresql+psycopg2://user:pass@localhost:5432/portfolio",
        )
        self.assertTrue(
            {
                "sqlalchemy",
                "migrate",
                "flask-marshmallow",
                "flask-jwt-extended",
                "limiter",
            }
            <= set(app.extensions)
        )
        with app.app_context():
            self.assertEqual(db.engine.url.drivername, "postgresql+psycopg2")

    def test_cors_allows_configured_origin(self) -> None:
        settings = {
            "DATABASE_URL": "sqlite:///:memory:",
            "SECRET_KEY": "session-secret",
            "JWT_SECRET_KEY": "jwt-secret",
            "CORS_ORIGINS": (
                "https://portfolio.example,https://admin.example"
            ),
        }
        with patch.dict(os.environ, settings, clear=True):
            app = create_app()
        app.add_url_rule("/factory-check", view_func=lambda: jsonify(ok=True))

        response = app.test_client().get(
            "/factory-check", headers={"Origin": "https://portfolio.example"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["Access-Control-Allow-Origin"],
            "https://portfolio.example",
        )
        self.assertEqual(
            response.headers["Access-Control-Allow-Credentials"], "true"
        )

        preflight = app.test_client().options(
            "/factory-check",
            headers={
                "Origin": "https://admin.example",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        self.assertEqual(
            preflight.headers["Access-Control-Allow-Origin"],
            "https://admin.example",
        )
        self.assertEqual(
            preflight.headers["Access-Control-Allow-Credentials"], "true"
        )
        self.assertIn(
            "authorization",
            preflight.headers["Access-Control-Allow-Headers"].lower(),
        )

        rejected_origin = app.test_client().get(
            "/factory-check", headers={"Origin": "https://untrusted.example"}
        )
        self.assertNotIn(
            "Access-Control-Allow-Origin", rejected_origin.headers
        )

    def test_cors_normalizes_frontend_page_url_to_its_origin(self) -> None:
        app = create_app(
            {
                "APP_ENV": "development",
                "DATABASE_URL": "sqlite:///:memory:",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "session-secret",
                "JWT_SECRET_KEY": "jwt-secret",
                "CORS_ORIGINS": [
                    "https://portfolio.example/Muriuki_Portfolio/"
                ],
                "RATELIMIT_STORAGE_URI": "memory://",
                "TRUSTED_PROXY_HOPS": 0,
            }
        )
        self.assertEqual(
            app.config["CORS_ORIGINS"], ["https://portfolio.example"]
        )

    def test_missing_required_settings_are_reported(self) -> None:
        with patch.dict(os.environ, {}, clear=True), patch("app.load_dotenv"):
            with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
                create_app()

    def test_production_requires_turnstile_but_not_redis(self) -> None:
        config = {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql+psycopg2://user:pass@localhost:5432/portfolio",
            "SQLALCHEMY_DATABASE_URI": (
                "postgresql+psycopg2://user:pass@localhost:5432/portfolio"
            ),
            "SECRET_KEY": "session-secret",
            "JWT_SECRET_KEY": "jwt-secret",
            "CORS_ORIGINS": ["https://portfolio.example"],
            "RATELIMIT_STORAGE_URI": "memory://",
            "RATELIMIT_ENABLED": True,
            "TESTING": False,
            "HONEYPOT_ENABLED": True,
            "TURNSTILE_ENABLED": True,
            "TURNSTILE_SECRET_KEY": None,
            "TRUSTED_PROXY_HOPS": 1,
        }
        with patch("app.load_dotenv"):
            with self.assertRaisesRegex(RuntimeError, "TURNSTILE_SECRET_KEY"):
                create_app(config)

            config.update(
                TURNSTILE_ENABLED=True,
                TURNSTILE_SECRET_KEY="test-turnstile-secret",
                TURNSTILE_ALLOWED_HOSTNAMES=["portfolio.example"],
            )
            app = create_app(config)
        self.assertEqual(app.config["RATELIMIT_STORAGE_URI"], "memory://")
        self.assertTrue(app.config["RATELIMIT_ENABLED"])

    def test_invalid_environment_flag_is_rejected(self) -> None:
        with patch.dict(os.environ, {"FLASK_DEBUG": "sometimes"}, clear=True):
            with self.assertRaisesRegex(ValueError, "FLASK_DEBUG"):
                load_config()

    def test_credentialed_cors_rejects_wildcard_origins(self) -> None:
        with self.assertRaisesRegex(ValueError, "explicit origins"):
            create_app(
                {
                    "DATABASE_URL": "sqlite:///:memory:",
                    "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                    "SECRET_KEY": "session-secret",
                    "JWT_SECRET_KEY": "jwt-secret",
                    "CORS_ORIGINS": ["*"],
                }
            )


if __name__ == "__main__":
    unittest.main()
