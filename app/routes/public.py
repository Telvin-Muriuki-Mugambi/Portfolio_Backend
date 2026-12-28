from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from flask import Blueprint, Response, current_app, jsonify, request
from marshmallow import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest

from app.extensions import db, limiter
from app.models import (
    Blog,
    Experience,
    Follower,
    Inquiry,
    Project,
    Social,
    TechStack,
    Testimonial,
)
from app.schemas import (
    BlogSchema,
    ExperienceSchema,
    FollowerSchema,
    InquirySchema,
    ProjectSchema,
    SocialSchema,
    TechStackSchema,
    TestimonialSchema,
)
from app.security import TurnstileUnavailableError, verify_turnstile


public_bp = Blueprint("public", __name__)


def _json_body():
    if not request.is_json:
        return None, (
            jsonify(
                error={
                    "code": "UNSUPPORTED_MEDIA_TYPE",
                    "message": "Content-Type must be application/json.",
                }
            ),
            415,
        )
    try:
        body = request.get_json()
    except BadRequest:
        return None, (
            jsonify(
                error={"code": "INVALID_JSON", "message": "Malformed JSON request body."}
            ),
            400,
        )
    if not isinstance(body, dict):
        return None, (
            jsonify(
                error={"code": "INVALID_BODY", "message": "A JSON object is required."}
            ),
            400,
        )
    return body, None


def _invalid_request(error: ValidationError):
    return jsonify(
        error={
            "code": "VALIDATION_ERROR",
            "message": "Request data is invalid.",
            "details": error.messages,
        }
    ), 400


def _submission_error(code: str, message: str, status: int) -> tuple[Response, int]:
    return jsonify(error={"code": code, "message": message}), status


def _pop_submission_security_fields(
    body: dict[str, Any],
) -> tuple[Any, tuple[Response, int] | None]:
    website = body.pop("website", None)
    captcha_token = body.pop("captcha_token", None)
    if current_app.config["HONEYPOT_ENABLED"] and (
        not isinstance(website, str) or website.strip()
    ):
        return None, _submission_error(
            "INVALID_SUBMISSION", "Submission could not be accepted.", 400
        )
    return captcha_token, None


def _verify_submission_captcha(
    token: Any, action: str
) -> tuple[Response, int] | None:
    if not current_app.config["TURNSTILE_ENABLED"]:
        return None
    if not isinstance(token, str) or not token.strip():
        return _submission_error(
            "CAPTCHA_REQUIRED", "Complete the CAPTCHA challenge.", 400
        )
    try:
        verified = verify_turnstile(token, action)
    except TurnstileUnavailableError:
        current_app.logger.warning("Turnstile verification is unavailable.")
        return _submission_error(
            "CAPTCHA_UNAVAILABLE",
            "CAPTCHA verification is temporarily unavailable.",
            503,
        )
    if not verified:
        return _submission_error(
            "CAPTCHA_FAILED", "CAPTCHA verification failed.", 400
        )
    return None


def _page(query, default_limit: int = 50):
    try:
        page = int(request.args.get("page", "1"))
        limit = int(request.args.get("limit", str(default_limit)))
    except ValueError:
        return None, (
            jsonify(
                error={
                    "code": "INVALID_PAGINATION",
                    "message": "page and limit must be integers.",
                }
            ),
            400,
        )
    if page < 1 or limit < 1 or limit > 100:
        return None, (
            jsonify(
                error={
                    "code": "INVALID_PAGINATION",
                    "message": "page must be positive and limit must be between 1 and 100.",
                }
            ),
            400,
        )
    return query.offset((page - 1) * limit).limit(limit), None


def _find_by_slug_or_id(model, identifier: str):
    try:
        entity_id = UUID(identifier)
    except ValueError:
        entity_id = None
    condition = model.slug == identifier
    if entity_id is not None:
        condition = (model.id == entity_id) | condition
    return db.session.execute(
        select(model).where(condition, model.status == "published")
    ).scalar_one_or_none()


def _project_output(project: Project):
    result = ProjectSchema().dump(project)
    result["testimonials"] = sorted(
        (item for item in result["testimonials"] if item["is_visible"]),
        key=lambda item: item["display_order"],
    )
    result["blogs"] = [
        item for item in result["blogs"] if item["status"] == "published"
    ]
    result.update(
        year=project.timeline,
        role=project.project_type,
        description=project.summary,
        technologies=[technology.name for technology in project.tech_stack],
        overview=(
            project.case_study.context
            if project.case_study is not None
            else project.content
        ),
        challenge=(
            project.case_study.the_challenge
            if project.case_study is not None
            else None
        ),
        approach=(
            project.case_study.the_solution
            if project.case_study is not None
            else None
        ),
        outcome=(
            project.case_study.outcome
            if project.case_study is not None
            else None
        ),
    )
    return result


def _blog_output(blog: Blog):
    result = BlogSchema().dump(blog)
    result["projects"] = [
        item for item in result["projects"] if item["status"] == "published"
    ]
    blocks = []
    for line in blog.content.splitlines():
        text = line.strip()
        if not text:
            continue
        if text.startswith(">"):
            blocks.append({"type": "quote", "text": text.lstrip("> ").strip()})
        elif text.startswith("#"):
            blocks.append({"type": "heading", "text": text.lstrip("# ").strip()})
        else:
            blocks.append({"type": "paragraph", "text": text})
    result.update(
        category=blog.topic,
        readTime=blog.read_time_minutes,
        publishedAt=(
            blog.published_at.date().isoformat() if blog.published_at else None
        ),
        content=blocks,
        markdown=blog.content,
    )
    return result


@public_bp.get("/v1/projects")
@public_bp.get("/public/projects")
def list_projects():
    query = select(Project).where(Project.status == "published")
    category = request.args.get("category")
    project_type = request.args.get("type")
    if category:
        query = query.where(Project.category == category)
    if project_type:
        query = query.where(Project.project_type == project_type)
    if request.args.get("featured", "").lower() in {"true", "1"}:
        query = query.where(Project.is_featured.is_(True))
    query = query.order_by(Project.published_at.desc(), Project.created_at.desc())
    query, error = _page(query)
    if error:
        return error
    projects = db.session.execute(query).scalars().all()
    return jsonify([_project_output(project) for project in projects])


@public_bp.get("/v1/projects/<string:identifier>")
@public_bp.get("/public/projects/<string:identifier>")
def get_project(identifier: str):
    project = _find_by_slug_or_id(Project, identifier)
    if project is None:
        return jsonify(
            error={"code": "NOT_FOUND", "message": "Project not found."}
        ), 404
    return jsonify(_project_output(project))


@public_bp.get("/v1/blog")
@public_bp.get("/v1/blogs")
@public_bp.get("/public/blog")
@public_bp.get("/public/blogs")
def list_blogs():
    query = select(Blog).where(Blog.status == "published")
    topic = request.args.get("topic") or request.args.get("category")
    if topic:
        query = query.where(Blog.topic == topic)
    query = query.order_by(Blog.published_at.desc(), Blog.created_at.desc())
    query, error = _page(query)
    if error:
        return error
    blogs = db.session.execute(query).scalars().all()
    return jsonify([_blog_output(blog) for blog in blogs])


@public_bp.get("/v1/blog/<string:identifier>")
@public_bp.get("/v1/blogs/<string:identifier>")
@public_bp.get("/public/blog/<string:identifier>")
@public_bp.get("/public/blogs/<string:identifier>")
def get_blog(identifier: str):
    blog = _find_by_slug_or_id(Blog, identifier)
    if blog is None:
        return jsonify(
            error={"code": "NOT_FOUND", "message": "Blog post not found."}
        ), 404
    return jsonify(_blog_output(blog))


@public_bp.get("/v1/experience")
@public_bp.get("/public/experience")
def list_experience():
    entries = db.session.execute(
        select(Experience)
        .order_by(Experience.display_order, Experience.start_year.desc())
    ).scalars().all()
    return jsonify(ExperienceSchema(many=True).dump(entries))


@public_bp.get("/v1/tech-stack")
@public_bp.get("/public/tech-stack")
def list_tech_stack():
    entries = db.session.execute(
        select(TechStack)
        .where(TechStack.appear.is_(True))
        .order_by(TechStack.display_order, TechStack.name)
    ).scalars().all()
    return jsonify(TechStackSchema(many=True).dump(entries))


@public_bp.get("/v1/socials")
@public_bp.get("/v1/social-links")
@public_bp.get("/public/social-links")
def list_socials():
    entries = db.session.execute(
        select(Social)
        .where(Social.is_visible.is_(True))
        .order_by(Social.display_order, Social.platform)
    ).scalars().all()
    return jsonify(SocialSchema(many=True).dump(entries))


@public_bp.get("/v1/testimonials")
@public_bp.get("/public/testimonials")
def list_testimonials():
    entries = db.session.execute(
        select(Testimonial)
        .where(Testimonial.is_visible.is_(True))
        .order_by(Testimonial.display_order, Testimonial.created_at.desc())
    ).scalars().all()
    return jsonify(TestimonialSchema(many=True).dump(entries))


@public_bp.post("/v1/inquiries")
@public_bp.post("/v1/contact")
@public_bp.post("/public/inquiries")
@limiter.limit("5 per hour")
def create_inquiry():
    body, error = _json_body()
    if error:
        return error
    captcha_token, error = _pop_submission_security_fields(body)
    if error:
        return error
    aliases = {
        "Hiring / Full-Time": "hiring",
        "Freelance Project": "freelance",
        "General / Hello": "general",
    }
    if "inquiryType" in body and "inquiry_type" not in body:
        inquiry_type = body.pop("inquiryType")
        if isinstance(inquiry_type, str):
            body["inquiry_type"] = aliases.get(inquiry_type, inquiry_type)
        else:
            body["inquiry_type"] = inquiry_type
    allowed = {"name", "email", "inquiry_type", "message"}
    if set(body) - allowed:
        return jsonify(
            error={
                "code": "VALIDATION_ERROR",
                "message": "Unexpected inquiry fields.",
            }
        ), 400
    if isinstance(body.get("email"), str):
        body["email"] = body["email"].strip().lower()
    try:
        data = InquirySchema().load(body)
    except ValidationError as validation_error:
        return _invalid_request(validation_error)
    error = _verify_submission_captcha(captcha_token, "contact")
    if error:
        return error
    inquiry = Inquiry(id=uuid4(), **data)
    db.session.add(inquiry)
    db.session.commit()
    return jsonify(InquirySchema().dump(inquiry)), 201


@public_bp.post("/v1/followers")
@public_bp.post("/v1/newsletter/subscriptions")
@public_bp.post("/public/followers")
@public_bp.post("/public/newsletter/subscriptions")
@limiter.limit("5 per hour")
def subscribe_follower():
    body, error = _json_body()
    if error:
        return error
    captcha_token, error = _pop_submission_security_fields(body)
    if error:
        return error
    if set(body) != {"email"}:
        return jsonify(
            error={
                "code": "VALIDATION_ERROR",
                "message": "Only email is accepted.",
            }
        ), 400
    if isinstance(body["email"], str):
        body["email"] = body["email"].strip().lower()
    try:
        email = FollowerSchema(only=("email",)).load(body)["email"]
    except ValidationError as validation_error:
        return _invalid_request(validation_error)
    error = _verify_submission_captcha(captcha_token, "newsletter")
    if error:
        return error

    follower = db.session.execute(
        select(Follower).where(func.lower(Follower.email) == email)
    ).scalar_one_or_none()
    if follower is not None:
        if follower.status == "unsubscribed":
            follower.status = "active"
            follower.unsubscribed_at = None
            follower.subscribed_at = datetime.now(timezone.utc)
            db.session.commit()
            return jsonify(FollowerSchema().dump(follower)), 200
        return jsonify(FollowerSchema().dump(follower)), 200

    follower = Follower(id=uuid4(), email=email)
    db.session.add(follower)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        follower = db.session.execute(
            select(Follower).where(func.lower(Follower.email) == email)
        ).scalar_one_or_none()
        if follower is None:
            raise
        if follower.status == "unsubscribed":
            follower.status = "active"
            follower.unsubscribed_at = None
            follower.subscribed_at = datetime.now(timezone.utc)
            db.session.commit()
        return jsonify(FollowerSchema().dump(follower)), 200
    return jsonify(FollowerSchema().dump(follower)), 201
