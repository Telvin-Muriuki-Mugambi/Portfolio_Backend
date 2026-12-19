from collections.abc import Callable
from functools import wraps
from typing import Any
from uuid import UUID

from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from marshmallow import ValidationError
from sqlalchemy import func, select
from werkzeug.exceptions import BadRequest
from werkzeug.security import check_password_hash

from app.errors import json_error
from app.extensions import db, jwt, limiter
from app.models import User
from app.schemas import LoginSchema


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@jwt.unauthorized_loader
def missing_token(_reason: str):
    return json_error("UNAUTHORIZED", "Authentication is required.", 401)


@jwt.invalid_token_loader
def invalid_token(_reason: str):
    return json_error(
        "UNAUTHORIZED", "Invalid authentication credentials.", 401
    )


@jwt.expired_token_loader
def expired_token(_jwt_header: dict[str, Any], _jwt_payload: dict[str, Any]):
    return json_error("UNAUTHORIZED", "Authentication token has expired.", 401)


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    if not request.is_json:
        return json_error(
            "UNSUPPORTED_MEDIA_TYPE",
            "Content-Type must be application/json.",
            415,
        )

    try:
        payload = request.get_json()
    except BadRequest:
        return json_error("INVALID_JSON", "Malformed JSON request body.", 400)

    try:
        credentials = LoginSchema().load(payload)
    except ValidationError as error:
        return json_error(
            "VALIDATION_ERROR",
            "Login request data is invalid.",
            400,
            error.messages,
        )

    email = credentials["email"].strip().lower()
    user = db.session.execute(
        select(User).where(func.lower(User.email) == email)
    ).scalar_one_or_none()

    if user is None or not check_password_hash(
        user.password_hash, credentials["password"]
    ):
        return json_error("UNAUTHORIZED", "Invalid email or password.", 401)

    access_token = create_access_token(identity=str(user.id))
    return jsonify(access_token=access_token), 200


def admin_required(view: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view)
    @jwt_required()
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        identity = get_jwt_identity()
        if not isinstance(identity, str):
            return json_error(
                "UNAUTHORIZED", "Invalid authentication credentials.", 401
            )
        try:
            user_id = UUID(identity)
        except ValueError:
            return json_error(
                "UNAUTHORIZED", "Invalid authentication credentials.", 401
            )

        user = db.session.get(User, user_id)
        if user is None:
            return json_error(
                "UNAUTHORIZED", "Invalid authentication credentials.", 401
            )
        if user.role != "admin":
            return json_error(
                "FORBIDDEN", "Administrator access required.", 403
            )

        return view(*args, **kwargs)

    return wrapped
