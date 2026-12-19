from typing import Any

from flask import Flask, jsonify
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException


HTTP_ERROR_DETAILS = {
    400: ("BAD_REQUEST", "The request is invalid."),
    401: ("UNAUTHORIZED", "Authentication is required."),
    403: ("FORBIDDEN", "Access is forbidden."),
    404: ("NOT_FOUND", "Resource not found."),
    405: ("METHOD_NOT_ALLOWED", "Method not allowed."),
    409: ("CONFLICT", "The request conflicts with the current resource state."),
    413: ("REQUEST_TOO_LARGE", "The request body is too large."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "Unsupported request media type."),
    429: ("RATE_LIMITED", "Too many requests. Try again later."),
}


def json_error(
    code: str,
    message: str,
    status: int,
    details: Any = None,
):
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return jsonify(error=error), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        return json_error(
            "VALIDATION_ERROR",
            "Request data is invalid.",
            400,
            error.messages,
        )

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        status = error.code or 500
        code, message = HTTP_ERROR_DETAILS.get(
            status, ("HTTP_ERROR", "The request could not be completed.")
        )
        return json_error(code, message, status)
