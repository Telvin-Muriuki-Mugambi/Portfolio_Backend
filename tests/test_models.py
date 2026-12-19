import unittest

from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import configure_mappers

from app import create_app
from app.models import (
    CaseStudy,
    Project,
    Testimonial,
    User,
    blog_media,
    project_blogs,
    project_media,
    project_tech_stack,
)


class ModelTests(unittest.TestCase):
    def test_create_app_registers_model_metadata(self) -> None:
        app = create_app(
            {
                "DATABASE_URL": "sqlite:///:memory:",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "session-secret",
                "JWT_SECRET_KEY": "jwt-secret",
                "APP_ENV": "development",
                "CORS_ORIGINS": [],
                "TESTING": True,
                "RATELIMIT_STORAGE_URI": "memory://",
                "TRUSTED_PROXY_HOPS": 0,
            }
        )

        self.assertIn("projects", app.extensions["sqlalchemy"].metadata.tables)

    def test_uuid_timestamps_and_project_relationships_are_mapped(self) -> None:
        configure_mappers()

        self.assertIsInstance(Project.__table__.c.id.type, UUID)
        self.assertTrue(Project.__table__.c.id.type.as_uuid)
        self.assertTrue(Project.__table__.c.created_at.type.timezone)
        self.assertFalse(inspect(Project).relationships.case_study.uselist)

        case_study_fk = next(iter(CaseStudy.__table__.c.project_id.foreign_keys))
        self.assertEqual(case_study_fk.target_fullname, "projects.id")
        self.assertEqual(case_study_fk.ondelete, "CASCADE")
        self.assertTrue(CaseStudy.__table__.c.project_id.unique)

        testimonial_fk = next(iter(Testimonial.__table__.c.project_id.foreign_keys))
        self.assertTrue(Testimonial.__table__.c.project_id.nullable)
        self.assertEqual(testimonial_fk.ondelete, "SET NULL")

    def test_association_tables_have_cascading_foreign_keys(self) -> None:
        for association in (
            project_blogs,
            project_tech_stack,
            project_media,
            blog_media,
        ):
            with self.subTest(table=association.name):
                self.assertEqual(len(association.primary_key.columns), 2)
                self.assertTrue(
                    all(
                        foreign_key.ondelete == "CASCADE"
                        for column in association.columns
                        for foreign_key in column.foreign_keys
                    )
                )

        self.assertIn("display_order", project_media.c)
        self.assertIn("display_order", blog_media.c)

    def test_user_table_allows_at_most_one_admin(self) -> None:
        singleton_key = User.__table__.c.singleton_key
        self.assertTrue(singleton_key.unique)
        self.assertFalse(singleton_key.nullable)
        self.assertTrue(
            any(
                constraint.name == "ck_users_singleton_key_true"
                for constraint in User.__table__.constraints
            )
        )
