from flask import Blueprint, jsonify

from app.routes.admin import admin_bp
from app.routes.public import public_bp


api_bp = Blueprint("api", __name__, url_prefix="/api")
api_bp.register_blueprint(public_bp)
api_bp.register_blueprint(admin_bp)


@api_bp.errorhandler(404)
def not_found(_error):
    return jsonify(error={"code": "NOT_FOUND", "message": "Resource not found."}), 404


@api_bp.errorhandler(405)
def method_not_allowed(_error):
    return jsonify(
        error={"code": "METHOD_NOT_ALLOWED", "message": "Method not allowed."}
    ), 405
