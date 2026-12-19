from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import BadRequest

from app.auth import admin_required
from app.extensions import db
from app.models import (
    Blog,
    CaseStudy,
    Experience,
    Follower,
    Inquiry,
    Media,
    Newsletter,
    Project,
    Social,
    TechStack,
    Testimonial,
    blog_media,
    project_media,
)
from app.schemas import (
    BlogSchema,
    CaseStudySchema,
    ExperienceSchema,
    FollowerSchema,
    InquirySchema,
    MediaSchema,
    NewsletterSchema,
    ProjectSchema,
    SocialSchema,
    TechStackSchema,
    TestimonialSchema,
)


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

RESOURCE_CONFIG = {
    "projects": (Project, ProjectSchema),
    "blogs": (Blog, BlogSchema),
    "case-studies": (CaseStudy, CaseStudySchema),
    "experiences": (Experience, ExperienceSchema),
    "tech-stack": (TechStack, TechStackSchema),
    "socials": (Social, SocialSchema),
    "testimonials": (Testimonial, TestimonialSchema),
    "media": (Media, MediaSchema),
    "inquiries": (Inquiry, InquirySchema),
    "followers": (Follower, FollowerSchema),
    "newsletters": (Newsletter, NewsletterSchema),
}

RESOURCE_ALIASES = {
    "blog": "blogs",
    "experience": "experiences",
    "social-links": "socials",
}

FIELD_ALIASES = {
    "projects": {
        "type": "project_type",
        "year": "timeline",
        "liveUrl": "live_url",
        "sourceUrl": "repo_url",
        "featured": "is_featured",
        "techStack": "tech_stack_ids",
        "techStackIds": "tech_stack_ids",
        "relatedBlogIds": "blog_ids",
    },
    "blogs": {
        "publishDate": "published_at",
        "body": "content",
        "readingTimeMinutes": "read_time_minutes",
        "relatedProjectIds": "project_ids",
    },
    "experiences": {
        "role": "role_title",
        "company": "organization",
        "startYear": "start_year",
        "endYear": "end_year",
        "impact": "impact_statement",
    },
    "tech-stack": {"showOnHome": "appear"},
    "socials": {"label": "platform", "href": "url"},
    "inquiries": {"category": "inquiry_type", "type": "inquiry_type"},
    "testimonials": {
        "name": "author_name",
        "role": "author_role",
        "company": "organization",
    },
    "newsletters": {"previewText": "preview_text", "body": "content"},
}

RELATION_FIELDS = {
    "projects": {
        "tech_stack_ids": (TechStack, "tech_stack"),
        "blog_ids": (Blog, "blogs"),
        "media_ids": (Media, "media"),
    },
    "blogs": {"project_ids": (Project, "projects"), "media_ids": (Media, "media")},
}


def _error(code: str, message: str, status: int, details: Any = None):
    payload: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        payload["details"] = details
    return jsonify(error=payload), status


def _body():
    if not request.is_json:
        return None, _error(
            "UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json.", 415
        )
    try:
        body = request.get_json()
    except BadRequest:
        return None, _error("INVALID_JSON", "Malformed JSON request body.", 400)
    if not isinstance(body, dict):
        return None, _error("INVALID_BODY", "A JSON object is required.", 400)
    return body, None


def _normalize_fields(resource: str, body: dict[str, Any]) -> dict[str, Any]:
    aliases = FIELD_ALIASES.get(resource, {})
    normalized = dict(body)
    if resource in {"inquiries", "followers"} and isinstance(
        normalized.get("email"), str
    ):
        normalized["email"] = normalized["email"].strip().lower()
    for source, target in aliases.items():
        if source in normalized:
            if target not in normalized:
                normalized[target] = normalized[source]
            del normalized[source]
    if resource == "inquiries" and isinstance(normalized.get("inquiry_type"), str):
        normalized["inquiry_type"] = {
            "Hiring": "hiring",
            "Hiring / Full-Time": "hiring",
            "Freelance": "freelance",
            "Freelance Project": "freelance",
            "General": "general",
            "General / Hello": "general",
        }.get(normalized["inquiry_type"], normalized["inquiry_type"].lower())
    if resource == "newsletters" and normalized.get("status") == "published":
        normalized["status"] = "scheduled"
    if resource == "experiences" and isinstance(normalized.get("current"), bool):
        if normalized.pop("current"):
            normalized["end_year"] = None
    if resource == "inquiries":
        archived = normalized.get("archived")
        read = normalized.get("read")
        if isinstance(archived, bool):
            normalized.pop("archived")
            normalized["status"] = "archived" if archived else "unread"
        elif isinstance(read, bool):
            normalized.pop("read")
            normalized["status"] = "read" if read else "unread"
    if resource == "projects" and isinstance(normalized.get("tech_stack_ids"), list):
        technology_ids = []
        for value in normalized["tech_stack_ids"]:
            if not isinstance(value, str):
                technology_ids.append(value)
                continue
            try:
                technology_ids.append(str(UUID(value)))
            except ValueError:
                technology = db.session.execute(
                    select(TechStack).where(TechStack.name == value)
                ).scalar_one_or_none()
                technology_ids.append(str(technology.id) if technology else str(value))
        normalized["tech_stack_ids"] = technology_ids
    return normalized


def _load_schema(schema_class, body: dict[str, Any], partial: bool = False):
    try:
        return schema_class().load(body, partial=partial), None
    except ValidationError as error:
        return None, _error(
            "VALIDATION_ERROR", "Request data is invalid.", 400, error.messages
        )


def _get_model(model, identifier: str):
    try:
        entity_id = UUID(identifier)
    except ValueError:
        return None
    return db.session.get(model, entity_id)


def _relationships_for(resource: str, data: dict[str, Any]):
    relationships = {}
    for field_name, (related_model, relationship_name) in RELATION_FIELDS.get(
        resource, {}
    ).items():
        if field_name not in data:
            continue
        related_ids = data.pop(field_name)
        related_items = []
        for related_id in related_ids:
            try:
                normalized_id = UUID(str(related_id))
            except ValueError:
                return None, _error(
                    "VALIDATION_ERROR",
                    f"{field_name} must contain valid UUIDs.",
                    400,
                )
            related = db.session.get(related_model, normalized_id)
            if related is None:
                return None, _error(
                    "RELATED_RESOURCE_NOT_FOUND",
                    f"A referenced {related_model.__tablename__} record was not found.",
                    404,
                )
            related_items.append(related)
        relationships[relationship_name] = related_items
    return relationships, None


def _write_resource(resource: str, model, schema_class, identifier: str | None, partial: bool):
    body, error = _body()
    if error:
        return error
    has_narrative = "narrative" in body if resource == "projects" else False
    has_testimonial = "testimonial" in body if resource == "projects" else False
    narrative = body.pop("narrative", None) if has_narrative else None
    testimonial = body.pop("testimonial", None) if has_testimonial else None
    if has_narrative and not isinstance(narrative, dict):
        return _error("VALIDATION_ERROR", "narrative must be an object.", 400)
    if has_testimonial and not isinstance(testimonial, dict):
        return _error("VALIDATION_ERROR", "testimonial must be an object.", 400)
    if resource == "projects" and has_narrative:
        if set(narrative) - {
            "context",
            "challenge",
            "the_challenge",
            "solution",
            "the_solution",
            "outcome",
        }:
            return _error("VALIDATION_ERROR", "narrative contains unsupported fields.", 400)
        narrative = {
            "context": narrative.get("context"),
            "the_challenge": narrative.get(
                "challenge", narrative.get("the_challenge")
            ),
            "the_solution": narrative.get(
                "solution", narrative.get("the_solution")
            ),
            "outcome": narrative.get("outcome"),
        }
    if resource == "projects" and has_testimonial:
        if set(testimonial) - {
            "quote",
            "name",
            "author_name",
            "role",
            "author_role",
            "company",
            "organization",
            "is_visible",
            "display_order",
        }:
            return _error(
                "VALIDATION_ERROR",
                "testimonial contains unsupported fields.",
                400,
            )
        testimonial = {
            "author_name": testimonial.get(
                "name", testimonial.get("author_name")
            ),
            "author_role": testimonial.get(
                "role", testimonial.get("author_role")
            ),
            "organization": testimonial.get(
                "company", testimonial.get("organization")
            ),
            "quote": testimonial.get("quote"),
            "is_visible": testimonial.get("is_visible", True),
            "display_order": testimonial.get("display_order", 0),
        }
    body = _normalize_fields(resource, body)
    data, error = _load_schema(schema_class, body, partial=partial)
    if error:
        return error
    relationships, error = _relationships_for(resource, data)
    if error:
        return error

    entity = _get_model(model, identifier) if identifier else model(id=uuid4())
    if entity is None:
        return _error("NOT_FOUND", "Resource not found.", 404)

    if resource == "newsletters" and data.get("status") == "sent":
        return _error(
            "DELIVERY_UNAVAILABLE",
            "Newsletter delivery is not configured; the issue was not marked as sent.",
            501,
        )

    previous_status = getattr(entity, "status", None)
    for field_name, value in data.items():
        setattr(entity, field_name, value)
    for relationship_name, related_items in relationships.items():
        setattr(entity, relationship_name, related_items)

    if resource in {"projects", "blogs"} and entity.status == "published":
        if entity.published_at is None:
            entity.published_at = datetime.now(timezone.utc)
    if resource == "followers":
        if entity.status == "unsubscribed" and previous_status != "unsubscribed":
            entity.unsubscribed_at = datetime.now(timezone.utc)
        elif entity.status == "active" and previous_status == "unsubscribed":
            entity.unsubscribed_at = None
            entity.subscribed_at = datetime.now(timezone.utc)
    if hasattr(entity, "updated_at"):
        entity.updated_at = datetime.now(timezone.utc)

    if identifier is None:
        db.session.add(entity)
    try:
        if has_narrative:
            narrative_data, error = _load_schema(
                CaseStudySchema,
                {"project_id": entity.id, **narrative},
                partial=False,
            )
            if error:
                db.session.rollback()
                return error
            case_study = entity.case_study
            if case_study is None:
                case_study = CaseStudy(id=uuid4(), **narrative_data)
                db.session.add(case_study)
            else:
                for field_name, value in narrative_data.items():
                    if field_name != "project_id":
                        setattr(case_study, field_name, value)
        if has_testimonial:
            testimonial_data, error = _load_schema(
                TestimonialSchema,
                {"project_id": entity.id, **testimonial},
                partial=False,
            )
            if error:
                db.session.rollback()
                return error
            existing_testimonial = next(
                (
                    item
                    for item in entity.testimonials
                    if item.id is not None
                    and item.author_name == testimonial_data["author_name"]
                ),
                None,
            )
            if existing_testimonial is None:
                db.session.add(Testimonial(id=uuid4(), **testimonial_data))
            else:
                for field_name, value in testimonial_data.items():
                    if field_name != "project_id":
                        setattr(existing_testimonial, field_name, value)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _error(
            "CONFLICT", "The resource conflicts with an existing record.", 409
        )
    status_code = 201 if identifier is None else 200
    return jsonify(schema_class().dump(entity)), status_code


def _list_resources(resource: str, model, schema_class):
    query = select(model)
    for key in ("status", "category", "topic"):
        value = request.args.get(key)
        if value and hasattr(model, key):
            query = query.where(getattr(model, key) == value)
    project_type = request.args.get("type")
    if project_type and hasattr(model, "project_type"):
        query = query.where(model.project_type == project_type)
    if resource == "inquiries" and request.args.get("category"):
        query = query.where(Inquiry.inquiry_type == request.args["category"].lower())

    order_column = getattr(model, "display_order", None)
    if order_column is not None:
        query = query.order_by(order_column, model.id)
    elif hasattr(model, "created_at"):
        query = query.order_by(model.created_at.desc())

    try:
        page = int(request.args.get("page", "1"))
        limit = int(request.args.get("limit", "50"))
    except ValueError:
        return _error(
            "INVALID_PAGINATION", "page and limit must be integers.", 400
        )
    if page < 1 or limit < 1 or limit > 100:
        return _error(
            "INVALID_PAGINATION",
            "page must be positive and limit must be between 1 and 100.",
            400,
        )
    entities = db.session.execute(
        query.offset((page - 1) * limit).limit(limit)
    ).scalars().all()
    if resource == "tech-stack":
        grouped: dict[str, list[dict[str, Any]]] = {}
        for entity in entities:
            grouped.setdefault(entity.category, []).append(schema_class().dump(entity))
        return jsonify(grouped)
    return jsonify(schema_class(many=True).dump(entities))


def _register_resource_routes(resource: str, url_resource: str | None = None) -> None:
    canonical = RESOURCE_ALIASES.get(resource, resource)
    model, schema_class = RESOURCE_CONFIG[canonical]
    path = url_resource or resource
    endpoint = f"resource_{path.replace('-', '_')}"

    def list_view():
        return _list_resources(canonical, model, schema_class)

    def create_view():
        return _write_resource(canonical, model, schema_class, None, False)

    def detail_view(resource_id: str):
        entity = _get_model(model, resource_id)
        if entity is None:
            return _error("NOT_FOUND", "Resource not found.", 404)
        return jsonify(schema_class().dump(entity))

    def update_view(resource_id: str, partial: bool):
        return _write_resource(
            canonical, model, schema_class, resource_id, partial=partial
        )

    def delete_view(resource_id: str):
        entity = _get_model(model, resource_id)
        if entity is None:
            return _error("NOT_FOUND", "Resource not found.", 404)
        db.session.delete(entity)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return _error(
                "CONFLICT",
                "The resource cannot be deleted while it is in use.",
                409,
            )
        return "", 204

    admin_bp.add_url_rule(
        f"/{path}",
        endpoint=f"{endpoint}_list",
        view_func=admin_required(list_view),
        methods=["GET"],
    )
    admin_bp.add_url_rule(
        f"/{path}",
        endpoint=f"{endpoint}_create",
        view_func=admin_required(create_view),
        methods=["POST"],
    )
    admin_bp.add_url_rule(
        f"/{path}/<string:resource_id>",
        endpoint=f"{endpoint}_detail",
        view_func=admin_required(detail_view),
        methods=["GET"],
    )
    admin_bp.add_url_rule(
        f"/{path}/<string:resource_id>",
        endpoint=f"{endpoint}_patch",
        view_func=admin_required(lambda resource_id: update_view(resource_id, True)),
        methods=["PATCH"],
    )
    admin_bp.add_url_rule(
        f"/{path}/<string:resource_id>",
        endpoint=f"{endpoint}_put",
        view_func=admin_required(lambda resource_id: update_view(resource_id, False)),
        methods=["PUT"],
    )
    admin_bp.add_url_rule(
        f"/{path}/<string:resource_id>",
        endpoint=f"{endpoint}_delete",
        view_func=admin_required(delete_view),
        methods=["DELETE"],
    )


for resource_name in RESOURCE_CONFIG:
    _register_resource_routes(resource_name)
for alias in RESOURCE_ALIASES:
    _register_resource_routes(alias)


@admin_bp.patch("/experiences/order")
@admin_required
def update_experience_order():
    body, error = _body()
    if error:
        return error
    ids = body.get("ids")
    if not isinstance(ids, list):
        return _error("VALIDATION_ERROR", "ids must be an array.", 400)
    entries = []
    for order, entry_id in enumerate(ids):
        entry = _get_model(Experience, str(entry_id))
        if entry is None:
            return _error("NOT_FOUND", "An experience entry was not found.", 404)
        entry.display_order = order
        entries.append(entry)
    db.session.commit()
    return jsonify(ExperienceSchema(many=True).dump(entries))


@admin_bp.patch("/inquiries/mark-all-read")
@admin_required
def mark_all_inquiries_read():
    inquiries = db.session.execute(
        select(Inquiry).where(Inquiry.status == "unread")
    ).scalars().all()
    for inquiry in inquiries:
        inquiry.status = "read"
    db.session.commit()
    return jsonify({"updated": len(inquiries)})


@admin_bp.post("/inquiries/<string:inquiry_id>/replies")
@admin_required
def reply_to_inquiry(inquiry_id: str):
    if _get_model(Inquiry, inquiry_id) is None:
        return _error("NOT_FOUND", "Inquiry not found.", 404)
    body, error = _body()
    if error:
        return error
    message = body.get("body")
    if not isinstance(message, str) or not message.strip():
        return _error("VALIDATION_ERROR", "body is required.", 400)
    return _error(
        "DELIVERY_UNAVAILABLE",
        "Inquiry reply delivery and reply-history storage are not configured.",
        501,
    )


def _link_resources(model, relationship_name: str, left_id: str, right_model, right_id: str):
    left = _get_model(model, left_id)
    right = _get_model(right_model, right_id)
    if left is None or right is None:
        return _error("NOT_FOUND", "A linked resource was not found.", 404)
    relationship = getattr(left, relationship_name)
    if request.method == "PUT":
        if right not in relationship:
            relationship.append(right)
    else:
        if right in relationship:
            relationship.remove(right)
    db.session.commit()
    return "", 204


@admin_bp.route(
    "/projects/<string:project_id>/blogs/<string:blog_id>",
    methods=["PUT", "DELETE"],
)
@admin_required
def link_project_blog(project_id: str, blog_id: str):
    return _link_resources(Project, "blogs", project_id, Blog, blog_id)


@admin_bp.route(
    "/projects/<string:project_id>/tech-stack/<string:technology_id>",
    methods=["PUT", "DELETE"],
)
@admin_required
def link_project_technology(project_id: str, technology_id: str):
    return _link_resources(Project, "tech_stack", project_id, TechStack, technology_id)


@admin_bp.route(
    "/projects/<string:project_id>/media/<string:media_id>",
    methods=["PUT", "DELETE"],
)
@admin_required
def link_project_media(project_id: str, media_id: str):
    return _link_resources(Project, "media", project_id, Media, media_id)


@admin_bp.route(
    "/blogs/<string:blog_id>/media/<string:media_id>",
    methods=["PUT", "DELETE"],
)
@admin_required
def link_blog_media(blog_id: str, media_id: str):
    return _link_resources(Blog, "media", blog_id, Media, media_id)


def _set_media_order(link_table, owner_column, owner_id: str, media_id: str):
    body, error = _body()
    if error:
        return error
    order = body.get("display_order")
    if isinstance(order, bool) or not isinstance(order, int) or order < 0:
        return _error(
            "VALIDATION_ERROR", "display_order must be a non-negative integer.", 400
        )
    try:
        normalized_owner_id = UUID(owner_id)
        normalized_id = UUID(media_id)
    except ValueError:
        return _error("NOT_FOUND", "Media link not found.", 404)
    result = db.session.execute(
        link_table.update()
        .where(
            owner_column == normalized_owner_id,
            link_table.c.media_id == normalized_id,
        )
        .values(display_order=order)
    )
    if result.rowcount == 0:
        return _error("NOT_FOUND", "Media link not found.", 404)
    db.session.commit()
    return "", 204


@admin_bp.patch("/projects/<string:owner_id>/media/<string:media_id>")
@admin_required
def set_project_media_order(owner_id: str, media_id: str):
    return _set_media_order(
        project_media, project_media.c.project_id, owner_id, media_id
    )


@admin_bp.patch("/blogs/<string:owner_id>/media/<string:media_id>")
@admin_required
def set_blog_media_order(owner_id: str, media_id: str):
    return _set_media_order(blog_media, blog_media.c.blog_id, owner_id, media_id)


@admin_bp.post(
    "/<any(projects,blogs,blog,newsletters):resource>/<string:resource_id>/publish"
)
@admin_required
def publish_content(resource: str, resource_id: str):
    canonical = RESOURCE_ALIASES.get(resource, resource)
    if canonical == "newsletters":
        if _get_model(Newsletter, resource_id) is None:
            return _error("NOT_FOUND", "Resource not found.", 404)
        return _error(
            "DELIVERY_UNAVAILABLE",
            "Newsletter delivery is not configured; the issue was not "
            "published or marked as sent.",
            501,
        )
    if canonical not in {"projects", "blogs"}:
        return _error("NOT_FOUND", "Resource not found.", 404)
    model, schema_class = RESOURCE_CONFIG[canonical]
    entity = _get_model(model, resource_id)
    if entity is None:
        return _error("NOT_FOUND", "Resource not found.", 404)
    entity.status = "published"
    entity.published_at = datetime.now(timezone.utc)
    if hasattr(entity, "updated_at"):
        entity.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify(schema_class().dump(entity))


@admin_bp.get("/dashboard")
@admin_required
def dashboard():
    def count(model, *conditions):
        return db.session.execute(
            select(func.count()).select_from(model).where(*conditions)
        ).scalar_one()

    recent_inquiries = db.session.execute(
        select(Inquiry).order_by(Inquiry.created_at.desc()).limit(5)
    ).scalars().all()
    recent_projects = db.session.execute(
        select(Project).order_by(Project.created_at.desc()).limit(5)
    ).scalars().all()
    recent_blogs = db.session.execute(
        select(Blog).order_by(Blog.created_at.desc()).limit(5)
    ).scalars().all()
    return jsonify(
        counts={
            "projects": count(Project),
            "blogs": count(Blog),
            "inquiries": count(Inquiry),
            "unreadInquiries": count(Inquiry, Inquiry.status == "unread"),
            "followers": count(Follower),
            "activeFollowers": count(Follower, Follower.status == "active"),
        },
        recentInquiries=InquirySchema(many=True).dump(recent_inquiries),
        recentProjects=ProjectSchema(many=True).dump(recent_projects),
        recentBlogs=BlogSchema(many=True).dump(recent_blogs),
    )
