from flask import Blueprint

from app.routes.admin import admin_bp
from app.routes.public import public_bp


api_bp = Blueprint("api", __name__, url_prefix="/api")
api_bp.register_blueprint(public_bp)
api_bp.register_blueprint(admin_bp)
