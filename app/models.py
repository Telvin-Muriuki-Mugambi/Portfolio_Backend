from sqlalchemy import CheckConstraint, ForeignKey, Index, func, text
from sqlalchemy.dialects.postgresql import UUID

from app.extensions import db


project_blogs = db.Table(
    "project_blogs",
    db.Column(
        "project_id",
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "blog_id",
        UUID(as_uuid=True),
        ForeignKey("blogs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

project_tech_stack = db.Table(
    "project_tech_stack",
    db.Column(
        "project_id",
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "tech_id",
        UUID(as_uuid=True),
        ForeignKey("tech_stack.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)

project_media = db.Table(
    "project_media",
    db.Column(
        "project_id",
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "media_id",
        UUID(as_uuid=True),
        ForeignKey("media.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column("display_order", db.Integer, nullable=False, server_default=text("0")),
)

blog_media = db.Table(
    "blog_media",
    db.Column(
        "blog_id",
        UUID(as_uuid=True),
        ForeignKey("blogs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "media_id",
        UUID(as_uuid=True),
        ForeignKey("media.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column("display_order", db.Integer, nullable=False, server_default=text("0")),
)


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("singleton_key IS TRUE", name="ck_users_singleton_key_true"),
    )

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    singleton_key = db.Column(
        db.Boolean, nullable=False, unique=True, server_default=text("true")
    )
    email = db.Column(db.String, nullable=False, unique=True)
    password_hash = db.Column(db.String, nullable=False)
    role = db.Column(db.String, nullable=False, server_default=text("'admin'"))
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Experience(db.Model):
    __tablename__ = "experiences"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    role_title = db.Column(db.String, nullable=False)
    organization = db.Column(db.String, nullable=False)
    start_year = db.Column(db.Integer, nullable=False)
    end_year = db.Column(db.Integer)
    impact_statement = db.Column(db.Text, nullable=False)
    display_order = db.Column(
        db.Integer, nullable=False, server_default=text("0")
    )
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TechStack(db.Model):
    __tablename__ = "tech_stack"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    name = db.Column(db.String, nullable=False, unique=True)
    category = db.Column(db.String, nullable=False)
    appear = db.Column(db.Boolean, nullable=False, server_default=text("true"))
    display_order = db.Column(
        db.Integer, nullable=False, server_default=text("0")
    )

    projects = db.relationship(
        "Project", secondary=project_tech_stack, back_populates="tech_stack"
    )


class Social(db.Model):
    __tablename__ = "socials"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    platform = db.Column(db.String, nullable=False)
    url = db.Column(db.String, nullable=False)
    description = db.Column(db.String, nullable=False)
    display_order = db.Column(
        db.Integer, nullable=False, server_default=text("0")
    )
    is_visible = db.Column(db.Boolean, nullable=False, server_default=text("true"))


class Testimonial(db.Model):
    __tablename__ = "testimonials"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    project_id = db.Column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL")
    )
    author_name = db.Column(db.String, nullable=False)
    author_role = db.Column(db.String)
    organization = db.Column(db.String)
    quote = db.Column(db.Text, nullable=False)
    is_visible = db.Column(db.Boolean, nullable=False, server_default=text("true"))
    display_order = db.Column(
        db.Integer, nullable=False, server_default=text("0")
    )
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    project = db.relationship("Project", back_populates="testimonials")


class Project(db.Model):
    __tablename__ = "projects"
    __table_args__ = (
        Index("ix_projects_slug", "slug"),
        Index("ix_projects_status", "status"),
    )

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    title = db.Column(db.String, nullable=False)
    slug = db.Column(db.String, nullable=False, unique=True)
    summary = db.Column(db.Text, nullable=False)
    timeline = db.Column(db.String, nullable=False)
    content = db.Column(db.Text)
    project_type = db.Column(db.String, nullable=False)
    category = db.Column(db.String, nullable=False)
    live_url = db.Column(db.String)
    repo_url = db.Column(db.String)
    status = db.Column(db.String, nullable=False, server_default=text("'draft'"))
    is_featured = db.Column(db.Boolean, nullable=False, server_default=text("false"))
    published_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    case_study = db.relationship(
        "CaseStudy",
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
        single_parent=True,
    )
    testimonials = db.relationship("Testimonial", back_populates="project")
    blogs = db.relationship(
        "Blog", secondary=project_blogs, back_populates="projects"
    )
    tech_stack = db.relationship(
        "TechStack", secondary=project_tech_stack, back_populates="projects"
    )
    media = db.relationship(
        "Media",
        secondary=project_media,
        back_populates="projects",
        order_by=project_media.c.display_order,
    )


class Blog(db.Model):
    __tablename__ = "blogs"
    __table_args__ = (
        Index("ix_blogs_slug", "slug"),
        Index("ix_blogs_status", "status"),
    )

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    title = db.Column(db.String, nullable=False)
    slug = db.Column(db.String, nullable=False, unique=True)
    excerpt = db.Column(db.Text, nullable=False)
    content = db.Column(db.Text, nullable=False)
    topic = db.Column(db.String, nullable=False)
    read_time_minutes = db.Column(db.Integer)
    status = db.Column(db.String, nullable=False, server_default=text("'draft'"))
    published_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    projects = db.relationship(
        "Project", secondary=project_blogs, back_populates="blogs"
    )
    media = db.relationship(
        "Media",
        secondary=blog_media,
        back_populates="blogs",
        order_by=blog_media.c.display_order,
    )


class CaseStudy(db.Model):
    __tablename__ = "case_studies"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    project_id = db.Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    context = db.Column(db.Text, nullable=False)
    the_challenge = db.Column(db.Text, nullable=False)
    the_solution = db.Column(db.Text, nullable=False)
    outcome = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    project = db.relationship("Project", back_populates="case_study")


class Media(db.Model):
    __tablename__ = "media"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    url = db.Column(db.String, nullable=False)
    media_type = db.Column(db.String, nullable=False)
    alt_text = db.Column(db.String)
    caption = db.Column(db.String)
    uploaded_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    projects = db.relationship(
        "Project", secondary=project_media, back_populates="media"
    )
    blogs = db.relationship("Blog", secondary=blog_media, back_populates="media")


class Inquiry(db.Model):
    __tablename__ = "inquiries"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    name = db.Column(db.String, nullable=False)
    email = db.Column(db.String, nullable=False)
    inquiry_type = db.Column(db.String, nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String, nullable=False, server_default=text("'unread'"))
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Follower(db.Model):
    __tablename__ = "followers"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    email = db.Column(db.String, nullable=False, unique=True)
    status = db.Column(db.String, nullable=False, server_default=text("'active'"))
    subscribed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    unsubscribed_at = db.Column(db.DateTime(timezone=True))


class Newsletter(db.Model):
    __tablename__ = "newsletters"

    id = db.Column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    subject = db.Column(db.String, nullable=False)
    preview_text = db.Column(db.String, nullable=False)
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String, nullable=False, server_default=text("'draft'"))
    sent_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, server_default=func.now()
    )
