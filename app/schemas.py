from marshmallow import Schema, fields, validate


PROJECT_STATUSES = ("draft", "published", "archived")
BLOG_STATUSES = PROJECT_STATUSES
INQUIRY_TYPES = ("hiring", "freelance", "general")
INQUIRY_STATUSES = ("unread", "read", "replied", "archived")
FOLLOWER_STATUSES = ("active", "unsubscribed")
NEWSLETTER_STATUSES = ("draft", "scheduled", "sent")
MEDIA_TYPES = ("image", "video", "diagram")


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.String(required=True, validate=validate.Length(min=1))


class UserSchema(Schema):
    id = fields.UUID(dump_only=True)
    email = fields.Email(required=True)
    password = fields.String(
        required=True, load_only=True, validate=validate.Length(min=12)
    )
    role = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)


class ExperienceSchema(Schema):
    id = fields.UUID(dump_only=True)
    role_title = fields.String(required=True, validate=validate.Length(min=1))
    organization = fields.String(required=True, validate=validate.Length(min=1))
    start_year = fields.Integer(required=True)
    end_year = fields.Integer(allow_none=True)
    impact_statement = fields.String(required=True, validate=validate.Length(min=1))
    display_order = fields.Integer()
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class TechStackSchema(Schema):
    id = fields.UUID(dump_only=True)
    name = fields.String(required=True, validate=validate.Length(min=1))
    category = fields.String(required=True, validate=validate.Length(min=1))
    appear = fields.Boolean()
    display_order = fields.Integer()


class SocialSchema(Schema):
    id = fields.UUID(dump_only=True)
    platform = fields.String(required=True, validate=validate.Length(min=1))
    url = fields.Url(required=True)
    description = fields.String(required=True, validate=validate.Length(min=1))
    display_order = fields.Integer()
    is_visible = fields.Boolean()


class TestimonialSummarySchema(Schema):
    id = fields.UUID(dump_only=True)
    author_name = fields.String()
    author_role = fields.String(allow_none=True)
    organization = fields.String(allow_none=True)
    quote = fields.String()
    is_visible = fields.Boolean()
    display_order = fields.Integer()


class ProjectSummarySchema(Schema):
    id = fields.UUID(dump_only=True)
    title = fields.String()
    slug = fields.String()
    summary = fields.String()
    category = fields.String()
    status = fields.String()


class BlogSummarySchema(Schema):
    id = fields.UUID(dump_only=True)
    title = fields.String()
    slug = fields.String()
    excerpt = fields.String()
    topic = fields.String()
    status = fields.String()
    published_at = fields.DateTime(allow_none=True)


class MediaSchema(Schema):
    id = fields.UUID(dump_only=True)
    url = fields.Url(required=True)
    media_type = fields.String(
        required=True, validate=validate.OneOf(MEDIA_TYPES)
    )
    alt_text = fields.String(allow_none=True)
    caption = fields.String(allow_none=True)
    uploaded_at = fields.DateTime(dump_only=True)


class CaseStudyDetailSchema(Schema):
    id = fields.UUID(dump_only=True)
    context = fields.String()
    the_challenge = fields.String()
    the_solution = fields.String()
    outcome = fields.String()
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class CaseStudySchema(CaseStudyDetailSchema):
    project_id = fields.UUID(required=True)
    context = fields.String(required=True, validate=validate.Length(min=1))
    the_challenge = fields.String(required=True, validate=validate.Length(min=1))
    the_solution = fields.String(required=True, validate=validate.Length(min=1))
    outcome = fields.String(required=True, validate=validate.Length(min=1))
    project = fields.Nested(ProjectSummarySchema, dump_only=True)


class ProjectSchema(Schema):
    id = fields.UUID(dump_only=True)
    title = fields.String(required=True, validate=validate.Length(min=1))
    slug = fields.String(required=True, validate=validate.Length(min=1))
    summary = fields.String(required=True, validate=validate.Length(min=1))
    timeline = fields.String(required=True, validate=validate.Length(min=1))
    content = fields.String(allow_none=True)
    project_type = fields.String(required=True, validate=validate.Length(min=1))
    category = fields.String(required=True, validate=validate.Length(min=1))
    live_url = fields.Url(allow_none=True)
    repo_url = fields.Url(allow_none=True)
    status = fields.String(validate=validate.OneOf(PROJECT_STATUSES))
    is_featured = fields.Boolean()
    published_at = fields.DateTime(allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    tech_stack_ids = fields.List(fields.UUID(), load_only=True)
    media_ids = fields.List(fields.UUID(), load_only=True)
    blog_ids = fields.List(fields.UUID(), load_only=True)
    tech_stack = fields.Nested(TechStackSchema, many=True, dump_only=True)
    case_study = fields.Nested(
        CaseStudyDetailSchema, allow_none=True, dump_only=True
    )
    media = fields.Nested(MediaSchema, many=True, dump_only=True)
    blogs = fields.Nested(BlogSummarySchema, many=True, dump_only=True)
    testimonials = fields.Nested(
        TestimonialSummarySchema, many=True, dump_only=True
    )


class BlogSchema(Schema):
    id = fields.UUID(dump_only=True)
    title = fields.String(required=True, validate=validate.Length(min=1))
    slug = fields.String(required=True, validate=validate.Length(min=1))
    excerpt = fields.String(required=True, validate=validate.Length(min=1))
    content = fields.String(required=True, validate=validate.Length(min=1))
    topic = fields.String(required=True, validate=validate.Length(min=1))
    read_time_minutes = fields.Integer(allow_none=True, validate=validate.Range(min=1))
    status = fields.String(validate=validate.OneOf(BLOG_STATUSES))
    published_at = fields.DateTime(allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    project_ids = fields.List(fields.UUID(), load_only=True)
    media_ids = fields.List(fields.UUID(), load_only=True)
    projects = fields.Nested(ProjectSummarySchema, many=True, dump_only=True)
    media = fields.Nested(MediaSchema, many=True, dump_only=True)


class TestimonialSchema(TestimonialSummarySchema):
    author_name = fields.String(required=True, validate=validate.Length(min=1))
    quote = fields.String(required=True, validate=validate.Length(min=1))
    project_id = fields.UUID(allow_none=True)
    project = fields.Nested(ProjectSummarySchema, dump_only=True)
    created_at = fields.DateTime(dump_only=True)


class InquirySchema(Schema):
    id = fields.UUID(dump_only=True)
    name = fields.String(required=True, validate=validate.Length(min=1))
    email = fields.Email(required=True)
    inquiry_type = fields.String(
        required=True, validate=validate.OneOf(INQUIRY_TYPES)
    )
    message = fields.String(required=True, validate=validate.Length(min=1))
    status = fields.String(validate=validate.OneOf(INQUIRY_STATUSES))
    created_at = fields.DateTime(dump_only=True)


class FollowerSchema(Schema):
    id = fields.UUID(dump_only=True)
    email = fields.Email(required=True)
    status = fields.String(validate=validate.OneOf(FOLLOWER_STATUSES))
    subscribed_at = fields.DateTime(dump_only=True)
    unsubscribed_at = fields.DateTime(dump_only=True, allow_none=True)


class NewsletterSchema(Schema):
    id = fields.UUID(dump_only=True)
    subject = fields.String(required=True, validate=validate.Length(min=1))
    preview_text = fields.String(required=True, validate=validate.Length(min=1))
    content = fields.String(required=True, validate=validate.Length(min=1))
    status = fields.String(validate=validate.OneOf(NEWSLETTER_STATUSES))
    sent_at = fields.DateTime(dump_only=True, allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
