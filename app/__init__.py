from collections.abc import Mapping
from typing import Any

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

from app.config import load_config
from app.extensions import db, jwt, ma, migrate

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

    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    jwt.init_app(app)
    CORS(app, origins=app.config["CORS_ORIGINS"])
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    return app
