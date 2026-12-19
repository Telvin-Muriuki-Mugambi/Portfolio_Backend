import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from flask import jsonify
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app import create_app
from app.auth import admin_required
from app.models import User


class AuthenticationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(
            {
                "DATABASE_URL": "sqlite:///:memory:",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "session-secret",
                "JWT_SECRET_KEY": "jwt-test-secret-that-is-at-least-32-bytes",
                "APP_ENV": "development",
                "CORS_ORIGINS": [],
                "TESTING": True,
                "RATELIMIT_STORAGE_URI": "memory://",
                "TRUSTED_PROXY_HOPS": 0,
            }
        )
        self.client = self.app.test_client()
        self.admin = User(
            id=uuid4(),
            email="admin@example.com",
            password_hash=generate_password_hash("correct horse battery staple"),
            role="admin",
        )
        self.app.add_url_rule(
            "/admin-check",
            "admin_check",
            admin_required(lambda: jsonify(ok=True)),
        )

    def _user_query_result(self, user: User | None) -> Mock:
        result = Mock()
        result.scalar_one_or_none.return_value = user
        return result

    def test_login_returns_access_token_for_valid_admin_credentials(self) -> None:
        with patch(
            "sqlalchemy.orm.Session.execute",
            return_value=self._user_query_result(self.admin),
        ):
            response = self.client.post(
                "/api/auth/login",
                json={
                    "email": "ADMIN@example.com",
                    "password": "correct horse battery staple",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access_token", response.json)
        self.assertNotIn("password_hash", response.json)

    def test_login_rejects_invalid_credentials_without_account_details(self) -> None:
        with patch(
            "sqlalchemy.orm.Session.execute",
            return_value=self._user_query_result(self.admin),
        ):
            response = self.client.post(
                "/api/auth/login",
                json={
                    "email": "admin@example.com",
                    "password": "incorrect password",
                },
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json["error"]["code"], "UNAUTHORIZED"
        )
        self.assertEqual(
            response.json["error"]["message"], "Invalid email or password."
        )

    def test_login_validates_request_body(self) -> None:
        response = self.client.post(
            "/api/auth/login", json={"email": "not-an-email", "password": ""}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "VALIDATION_ERROR")
        self.assertIn("details", response.json["error"])

    def test_admin_guard_returns_401_without_a_token(self) -> None:
        response = self.client.get("/admin-check")

        self.assertEqual(response.status_code, 401)

    def test_admin_guard_returns_401_for_an_invalid_token(self) -> None:
        response = self.client.get(
            "/admin-check", headers={"Authorization": "Bearer invalid"}
        )

        self.assertEqual(response.status_code, 401)

    def test_admin_guard_returns_403_for_a_non_admin_user(self) -> None:
        non_admin = User(
            id=uuid4(),
            email="editor@example.com",
            password_hash="unused",
            role="editor",
        )
        with self.app.app_context():
            token = create_access_token(identity=str(non_admin.id))

        with patch("sqlalchemy.orm.Session.get", return_value=non_admin):
            response = self.client.get(
                "/admin-check",
                headers={"Authorization": f"Bearer {token}"},
            )

        self.assertEqual(response.status_code, 403)

    def test_admin_guard_allows_current_admin(self) -> None:
        with self.app.app_context():
            token = create_access_token(identity=str(self.admin.id))

        with patch("sqlalchemy.orm.Session.get", return_value=self.admin):
            response = self.client.get(
                "/admin-check",
                headers={"Authorization": f"Bearer {token}"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"ok": True})


if __name__ == "__main__":
    unittest.main()
