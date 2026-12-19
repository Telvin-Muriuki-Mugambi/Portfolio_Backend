import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from marshmallow import ValidationError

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
    UserSchema,
)


class SchemaTests(unittest.TestCase):
    def test_user_serialization_never_exposes_password_fields(self) -> None:
        user = SimpleNamespace(
            id=uuid4(),
            email="admin@example.com",
            password_hash="stored-hash",
            role="admin",
            created_at=datetime.now(timezone.utc),
        )

        result = UserSchema().dump(user)

        self.assertEqual(result["email"], "admin@example.com")
        self.assertNotIn("password", result)
        self.assertNotIn("password_hash", result)

    def test_inquiry_and_follower_validate_email_and_allowed_values(self) -> None:
        with self.assertRaises(ValidationError):
            InquirySchema().load(
                {
                    "name": "Visitor",
                    "email": "not-an-email",
                    "inquiry_type": "hiring",
                    "message": "Hello",
                }
            )
        with self.assertRaises(ValidationError):
            InquirySchema().load(
                {
                    "name": "Visitor",
                    "email": "visitor@example.com",
                    "inquiry_type": "support",
                    "message": "Hello",
                }
            )
        with self.assertRaises(ValidationError):
            InquirySchema().load(
                {
                    "name": "Visitor",
                    "email": "visitor@example.com",
                    "inquiry_type": "hiring",
                    "message": "Hello",
                    "status": "pending",
                }
            )
        with self.assertRaises(ValidationError):
            FollowerSchema().load({"email": "not-an-email"})
        with self.assertRaises(ValidationError):
            FollowerSchema().load(
                {"email": "visitor@example.com", "status": "pending"}
            )

    def test_blog_newsletter_and_media_values_are_constrained(self) -> None:
        blog_data = {
            "title": "Notes",
            "slug": "notes",
            "excerpt": "Summary",
            "content": "Article",
            "topic": "Engineering",
        }
        self.assertEqual(
            BlogSchema().load({**blog_data, "status": "archived"})["status"],
            "archived",
        )
        with self.assertRaises(ValidationError):
            BlogSchema().load({**blog_data, "status": "private"})

        with self.assertRaises(ValidationError):
            NewsletterSchema().load(
                {
                    "subject": "Update",
                    "preview_text": "Preview",
                    "content": "Newsletter",
                    "status": "published",
                }
            )
        with self.assertRaises(ValidationError):
            MediaSchema().load(
                {"url": "https://example.com/image.png", "media_type": "audio"}
            )

    def test_patch_partiality_does_not_skip_field_validation(self) -> None:
        with self.assertRaises(ValidationError):
            ProjectSchema().load({})
        self.assertEqual(
            ProjectSchema().load({"status": "published"}, partial=True),
            {"status": "published"},
        )
        with self.assertRaises(ValidationError):
            ProjectSchema().load({"status": "private"}, partial=True)

    def test_case_study_and_testimonial_require_content_on_create(self) -> None:
        with self.assertRaises(ValidationError):
            CaseStudySchema().load({"project_id": str(uuid4())})
        with self.assertRaises(ValidationError):
            TestimonialSchema().load({"author_name": "Visitor"})

    def test_project_and_blog_relationships_are_nested_without_recursion(self) -> None:
        project_id = uuid4()
        blog_id = uuid4()
        tech = SimpleNamespace(id=uuid4(), name="Python", category="Backend")
        image = SimpleNamespace(
            id=uuid4(),
            url="https://example.com/image.png",
            media_type="image",
            alt_text=None,
            caption=None,
            uploaded_at=datetime.now(timezone.utc),
        )
        project = SimpleNamespace(
            id=project_id,
            title="Portfolio",
            slug="portfolio",
            summary="A portfolio project",
            timeline="2026",
            content=None,
            project_type="Personal",
            category="Web",
            live_url=None,
            repo_url=None,
            status="published",
            is_featured=True,
            published_at=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            tech_stack=[tech],
            case_study=SimpleNamespace(
                id=uuid4(),
                context="Context",
                the_challenge="Challenge",
                the_solution="Solution",
                outcome="Outcome",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            ),
            media=[image],
            blogs=[
                SimpleNamespace(
                    id=blog_id,
                    title="Build notes",
                    slug="build-notes",
                    excerpt="A short excerpt",
                    topic="Engineering",
                    status="published",
                    published_at=None,
                )
            ],
            testimonials=[],
        )
        blog = SimpleNamespace(
            id=blog_id,
            title="Build notes",
            slug="build-notes",
            excerpt="A short excerpt",
            content="Full article",
            topic="Engineering",
            read_time_minutes=4,
            status="published",
            published_at=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            projects=[project],
            media=[],
        )

        project_result = ProjectSchema().dump(project)
        blog_result = BlogSchema().dump(blog)

        self.assertEqual(project_result["tech_stack"][0]["name"], "Python")
        self.assertEqual(project_result["case_study"]["outcome"], "Outcome")
        self.assertEqual(project_result["media"][0]["media_type"], "image")
        self.assertEqual(project_result["blogs"][0]["slug"], "build-notes")
        self.assertNotIn("projects", project_result["blogs"][0])
        self.assertEqual(blog_result["projects"][0]["slug"], "portfolio")
        self.assertNotIn("blogs", blog_result["projects"][0])

    def test_each_entity_schema_can_be_instantiated(self) -> None:
        schemas = (
            UserSchema,
            ExperienceSchema,
            TechStackSchema,
            SocialSchema,
            TestimonialSchema,
            ProjectSchema,
            BlogSchema,
            CaseStudySchema,
            MediaSchema,
            InquirySchema,
            FollowerSchema,
            NewsletterSchema,
        )

        for schema in schemas:
            with self.subTest(schema=schema.__name__):
                schema()


if __name__ == "__main__":
    unittest.main()
