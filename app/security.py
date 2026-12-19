import json
from http.client import HTTPException as HTTPClientException
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import current_app, request


TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


class TurnstileUnavailableError(RuntimeError):
    pass


def verify_turnstile(token: str, action: str) -> bool:
    payload = {
        "secret": current_app.config["TURNSTILE_SECRET_KEY"],
        "response": token,
    }
    if request.remote_addr:
        payload["remoteip"] = request.remote_addr

    verification_request = Request(
        TURNSTILE_VERIFY_URL,
        data=urlencode(payload).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urlopen(verification_request, timeout=5) as response:
            result = json.loads(response.read())
    except (HTTPClientException, OSError, TimeoutError, URLError, ValueError) as error:
        raise TurnstileUnavailableError from error

    if not isinstance(result, dict):
        return False

    allowed_hostnames = current_app.config["TURNSTILE_ALLOWED_HOSTNAMES"]
    hostname = result.get("hostname")
    return (
        result.get("success") is True
        and result.get("action") == action
        and isinstance(hostname, str)
        and hostname.lower() in allowed_hostnames
    )
