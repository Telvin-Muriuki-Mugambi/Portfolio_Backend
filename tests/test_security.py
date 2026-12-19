import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError
from urllib.parse import parse_qs

from app import create_app
from app.security import TurnstileUnavailableError, verify_turnstile


class TurnstileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(
            {
                "APP_ENV": "development",
                "DATABASE_URL": "sqlite:///:memory:",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "test-secret",
                "JWT_SECRET_KEY": "test-secret-that-is-long-enough-for-jwt-signing",
                "TESTING": True,
                "CORS_ORIGINS": [],
                "RATELIMIT_ENABLED": False,
                "RATELIMIT_STORAGE_URI": "memory://",
                "TURNSTILE_ENABLED": True,
                "TURNSTILE_SECRET_KEY": "test-turnstile-secret",
                "TURNSTILE_ALLOWED_HOSTNAMES": ["portfolio.example"],
                "TRUSTED_PROXY_HOPS": 0,
            }
        )

    def _provider_response(self, payload: dict) -> MagicMock:
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            payload
        ).encode()
        return response

    def test_requires_successful_token_for_expected_action_and_hostname(self):
        response_payload = {
            "success": True,
            "action": "contact",
            "hostname": "portfolio.example",
        }
        with (
            self.app.test_request_context(
                "/", environ_overrides={"REMOTE_ADDR": "203.0.113.9"}
            ),
            patch(
                "app.security.urlopen",
                return_value=self._provider_response(response_payload),
            ) as urlopen,
        ):
            self.assertTrue(verify_turnstile("test-token", "contact"))

        request = urlopen.call_args.args[0]
        submitted = parse_qs(request.data.decode())
        self.assertEqual(submitted["secret"], ["test-turnstile-secret"])
        self.assertEqual(submitted["response"], ["test-token"])
        self.assertEqual(submitted["remoteip"], ["203.0.113.9"])

    def test_rejects_provider_success_for_wrong_action_or_hostname(self):
        responses = (
            {
                "success": True,
                "action": "newsletter",
                "hostname": "portfolio.example",
            },
            {
                "success": True,
                "action": "contact",
                "hostname": "untrusted.example",
            },
            {
                "success": False,
                "action": "contact",
                "hostname": "portfolio.example",
            },
        )
        for payload in responses:
            with self.subTest(payload=payload):
                with (
                    self.app.test_request_context("/"),
                    patch(
                        "app.security.urlopen",
                        return_value=self._provider_response(payload),
                    ),
                ):
                    self.assertFalse(verify_turnstile("test-token", "contact"))

    def test_provider_network_error_is_reported_as_unavailable(self):
        with (
            self.app.test_request_context("/"),
            patch("app.security.urlopen", side_effect=URLError("offline")),
        ):
            with self.assertRaises(TurnstileUnavailableError):
                verify_turnstile("test-token", "contact")


if __name__ == "__main__":
    unittest.main()
