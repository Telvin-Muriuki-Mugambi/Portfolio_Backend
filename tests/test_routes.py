import unittest
from unittest.mock import patch
from uuid import UUID, uuid4

from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import (
    Blog,
    Experience,
    Follower,
    Inquiry,
    Media,
    Newsletter,
    Project,
    Social,
    TechStack,
    User,
    project_blogs,
    project_media,
    project_tech_stack,
)
from app.security import TurnstileUnavailableError


class RouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(
            {
                "DATABASE_URL": "sqlite:///:memory:",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "test-secret",
                "JWT_SECRET_KEY": "test-secret-that-is-long-enough-for-jwt-signing",
                "APP_ENV": "development",
                "CORS_ORIGINS": [],
                "TESTING": True,
                "HONEYPOT_ENABLED": True,
                "TURNSTILE_ENABLED": False,
                "RATELIMIT_STORAGE_URI": "memory://",
                "TRUSTED_PROXY_HOPS": 0,
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            self.admin = User(
                id=uuid4(),
                email="admin@example.com",
                password_hash=generate_password_hash("test-password"),
                role="admin",
            )
            db.session.add(self.admin)
            db.session.commit()
            self.admin_id = self.admin.id
            self.token = create_access_token(identity=str(self.admin.id))

    def tearDown(self) -> None:
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def _admin_headers(self):
        return {"Authorization": f"Bearer {self.token}"}

    def _project(self, status: str, slug: str):
        project = Project(
            id=uuid4(),
            title=slug.title(),
            slug=slug,
            summary="Project summary",
            timeline="2026",
            project_type="Personal",
            category="Web",
            status=status,
        )
        db.session.add(project)
        return project

    def test_public_projects_only_return_published_and_support_slug_lookup(self):
        with self.app.app_context():
            published = self._project("published", "public-project")
            self._project("draft", "draft-project")
            db.session.commit()
            project_id = str(published.id)

        listing = self.client.get("/api/v1/projects")
        by_slug = self.client.get("/api/public/projects/public-project")
        by_id = self.client.get(f"/api/v1/projects/{project_id}")
        draft = self.client.get("/api/v1/projects/draft-project")

        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["slug"] for item in listing.json], ["public-project"])
        self.assertEqual(by_slug.status_code, 200)
        self.assertEqual(by_id.json["slug"], "public-project")
        self.assertEqual(draft.status_code, 404)

    def test_public_filters_only_visible_related_content(self):
        with self.app.app_context():
            db.session.add_all(
                [
                    Experience(
                        id=uuid4(),
                        role_title="Engineer",
                        organization="Visible Co",
                        start_year=2020,
                        impact_statement="Built systems",
                    ),
                    TechStack(id=uuid4(), name="Python", category="Backend"),
                    TechStack(
                        id=uuid4(),
                        name="Hidden",
                        category="Backend",
                        appear=False,
                    ),
                    Social(
                        id=uuid4(),
                        platform="GitHub",
                        url="https://github.com/example",
                        description="Code",
                    ),
                    Social(
                        id=uuid4(),
                        platform="Hidden",
                        url="https://example.com",
                        description="Hidden",
                        is_visible=False,
                    ),
                ]
            )
            db.session.commit()

        experience = self.client.get("/api/v1/experience")
        technologies = self.client.get("/api/v1/tech-stack")
        socials = self.client.get("/api/v1/social-links")

        self.assertEqual([entry["role_title"] for entry in experience.json], ["Engineer"])
        self.assertEqual([entry["name"] for entry in technologies.json], ["Python"])
        self.assertEqual([entry["platform"] for entry in socials.json], ["GitHub"])

    def test_public_blogs_filter_by_topic_and_return_content_blocks(self):
        with self.app.app_context():
            blog = Blog(
                id=uuid4(),
                title="Engineering notes",
                slug="engineering-notes",
                excerpt="A short summary",
                content="# Heading\n\nA paragraph.\n\n> A quote",
                topic="Engineering",
                status="published",
            )
            hidden = Blog(
                id=uuid4(),
                title="Draft",
                slug="draft",
                excerpt="Not public",
                content="Draft body",
                topic="Engineering",
                status="draft",
            )
            db.session.add_all([blog, hidden])
            db.session.commit()

        listing = self.client.get("/api/v1/blog?topic=Engineering")
        detail = self.client.get("/api/public/blog/engineering-notes")

        self.assertEqual([item["slug"] for item in listing.json], ["engineering-notes"])
        self.assertEqual(
            [block["type"] for block in detail.json["content"]],
            ["heading", "paragraph", "quote"],
        )

    def test_public_inquiries_validate_and_accept_documented_camel_case(self):
        invalid = self.client.post(
            "/api/v1/contact",
            json={
                "name": "Jane",
                "email": "not-an-email",
                "inquiryType": "Freelance Project",
                "message": "Hello",
                "website": "",
            },
        )
        valid = self.client.post(
            "/api/v1/contact",
            json={
                "name": "Jane",
                "email": "jane@example.com",
                "inquiryType": "Freelance Project",
                "message": "Hello",
                "website": "",
            },
        )

        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(valid.status_code, 201)
        self.assertEqual(valid.json["inquiry_type"], "freelance")
        self.assertEqual(valid.json["status"], "unread")

    def test_public_inquiry_honeypot_rejects_non_empty_field(self):
        response = self.client.post(
            "/api/v1/contact",
            json={
                "name": "Bot",
                "email": "bot@example.com",
                "inquiry_type": "general",
                "message": "Hello",
                "website": "https://spam.example",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "INVALID_SUBMISSION")
        with self.app.app_context():
            self.assertEqual(db.session.query(Inquiry).count(), 0)

    def test_public_inquiry_checks_turnstile_token(self):
        self.app.config.update(
            TURNSTILE_ENABLED=True,
            TURNSTILE_SECRET_KEY="test-secret",
            TURNSTILE_ALLOWED_HOSTNAMES=["portfolio.example"],
        )
        with patch("app.routes.public.verify_turnstile", return_value=True) as verify:
            response = self.client.post(
                "/api/v1/contact",
                json={
                    "name": "Jane",
                    "email": "jane@example.com",
                    "inquiry_type": "general",
                    "message": "Hello",
                    "website": "",
                    "captcha_token": "valid-token",
                },
            )

        self.assertEqual(response.status_code, 201)
        verify.assert_called_once_with("valid-token", "contact")

    def test_public_inquiry_requires_turnstile_token(self):
        self.app.config.update(TURNSTILE_ENABLED=True)
        response = self.client.post(
            "/api/v1/contact",
            json={
                "name": "Jane",
                "email": "jane@example.com",
                "inquiry_type": "general",
                "message": "Hello",
                "website": "",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "CAPTCHA_REQUIRED")

    def test_public_inquiry_fails_closed_when_turnstile_is_unavailable(self):
        self.app.config.update(
            TURNSTILE_ENABLED=True,
            TURNSTILE_SECRET_KEY="test-secret",
            TURNSTILE_ALLOWED_HOSTNAMES=["portfolio.example"],
        )
        with patch(
            "app.routes.public.verify_turnstile",
            side_effect=TurnstileUnavailableError,
        ):
            response = self.client.post(
                "/api/v1/contact",
                json={
                    "name": "Jane",
                    "email": "jane@example.com",
                    "inquiry_type": "general",
                    "message": "Hello",
                    "website": "",
                    "captcha_token": "unverifiable-token",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"]["code"], "CAPTCHA_UNAVAILABLE")
        with self.app.app_context():
            self.assertEqual(db.session.query(Inquiry).count(), 0)

    def test_newsletter_verifies_newsletter_action(self):
        self.app.config.update(
            TURNSTILE_ENABLED=True,
            TURNSTILE_SECRET_KEY="test-secret",
            TURNSTILE_ALLOWED_HOSTNAMES=["portfolio.example"],
        )
        with patch("app.routes.public.verify_turnstile", return_value=True) as verify:
            response = self.client.post(
                "/api/v1/newsletter/subscriptions",
                json={
                    "email": "reader@example.com",
                    "website": "",
                    "captcha_token": "valid-token",
                },
            )

        self.assertEqual(response.status_code, 201)
        verify.assert_called_once_with("valid-token", "newsletter")

    def test_public_inquiry_rate_limit_returns_json_429(self):
        rate_limit_app = create_app(
            {
                "APP_ENV": "development",
                "DATABASE_URL": "sqlite:///:memory:",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "test-secret",
                "JWT_SECRET_KEY": "test-secret-that-is-long-enough-for-jwt-signing",
                "TESTING": True,
                "CORS_ORIGINS": [],
                "HONEYPOT_ENABLED": True,
                "TURNSTILE_ENABLED": False,
                "RATELIMIT_ENABLED": True,
                "RATELIMIT_STORAGE_URI": "memory://",
                "TRUSTED_PROXY_HOPS": 0,
            }
        )

        def cleanup_rate_limit_app():
            with rate_limit_app.app_context():
                db.session.remove()
                db.drop_all()
                db.engine.dispose()

        self.addCleanup(cleanup_rate_limit_app)
        with rate_limit_app.app_context():
            db.create_all()
        client = rate_limit_app.test_client()
        body = {
            "name": "Jane",
            "email": "jane@example.com",
            "inquiry_type": "general",
            "message": "Hello",
            "website": "",
        }
        responses = [
            client.post(
                "/api/v1/contact",
                json=body,
                environ_overrides={"REMOTE_ADDR": "198.51.100.10"},
            )
            for _ in range(6)
        ]

        self.assertEqual(
            [response.status_code for response in responses[:5]], [201] * 5
        )
        self.assertEqual(responses[5].status_code, 429)
        self.assertEqual(responses[5].json["error"]["code"], "RATE_LIMITED")

    def test_follower_duplicate_and_unsubscribe_resubscribe(self):
        initial = self.client.post(
            "/api/v1/newsletter/subscriptions",
            json={"email": " Reader@Example.com ", "website": ""},
        )
        duplicate = self.client.post(
            "/api/v1/followers",
            json={"email": "reader@example.com", "website": ""},
        )
        with self.app.app_context():
            follower = db.session.query(Follower).one()
            follower.status = "unsubscribed"
            db.session.commit()
        reactivated = self.client.post(
            "/api/v1/followers",
            json={"email": "reader@example.com", "website": ""},
        )

        self.assertEqual(initial.status_code, 201)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(reactivated.status_code, 200)
        self.assertEqual(reactivated.json["status"], "active")
        with self.app.app_context():
            self.assertEqual(db.session.query(Follower).count(), 1)

    def test_admin_crud_requires_token_and_supports_create_patch_publish_delete(self):
        unauthenticated = self.client.get("/api/admin/projects")
        created = self.client.post(
            "/api/admin/projects",
            headers=self._admin_headers(),
            json={
                "title": "New Project",
                "slug": "new-project",
                "summary": "A summary",
                "timeline": "2026",
                "project_type": "Personal",
                "category": "Web",
                "narrative": {
                    "context": "Context",
                    "challenge": "Challenge",
                    "solution": "Solution",
                    "outcome": "Outcome",
                },
                "testimonial": {
                    "quote": "Excellent work",
                    "name": "Jane",
                    "role": "Director",
                    "company": "Example Co",
                },
            },
        )
        project_id = created.json["id"]
        updated = self.client.patch(
            f"/api/admin/projects/{project_id}",
            headers=self._admin_headers(),
            json={"summary": "Updated"},
        )
        published = self.client.post(
            f"/api/admin/projects/{project_id}/publish",
            headers=self._admin_headers(),
        )
        deleted = self.client.delete(
            f"/api/admin/projects/{project_id}", headers=self._admin_headers()
        )

        self.assertEqual(unauthenticated.status_code, 401)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json["case_study"]["outcome"], "Outcome")
        self.assertEqual(created.json["testimonials"][0]["author_name"], "Jane")
        self.assertEqual(updated.json["summary"], "Updated")
        self.assertEqual(published.json["status"], "published")
        self.assertIsNotNone(published.json["published_at"])
        self.assertEqual(deleted.status_code, 204)

    def test_admin_relations_attach_and_detach(self):
        with self.app.app_context():
            project = self._project("published", "linked")
            blog = Blog(
                id=uuid4(),
                title="Post",
                slug="post",
                excerpt="Excerpt",
                content="Content",
                topic="Engineering",
                status="published",
            )
            technology = TechStack(id=uuid4(), name="Flask", category="Backend")
            media = Media(
                id=uuid4(),
                url="https://example.com/diagram.png",
                media_type="diagram",
            )
            db.session.add_all([blog, technology, media])
            db.session.commit()
            ids = (str(project.id), str(blog.id), str(technology.id), str(media.id))

        project_id, blog_id, technology_id, media_id = ids
        links = (
            (f"/api/admin/projects/{project_id}/blogs/{blog_id}", "project_blogs"),
            (
                f"/api/admin/projects/{project_id}/tech-stack/{technology_id}",
                "project_tech_stack",
            ),
            (f"/api/admin/projects/{project_id}/media/{media_id}", "project_media"),
        )
        for path, _table in links:
            response = self.client.put(path, headers=self._admin_headers())
            self.assertEqual(response.status_code, 204)
        public_detail = self.client.get(f"/api/v1/projects/{project_id}")
        self.assertEqual(public_detail.json["blogs"][0]["slug"], "post")
        self.assertEqual(public_detail.json["tech_stack"][0]["name"], "Flask")
        self.assertEqual(
            self.client.delete(links[0][0], headers=self._admin_headers()).status_code,
            204,
        )
        ordered_media = self.client.patch(
            links[2][0],
            headers=self._admin_headers(),
            json={"display_order": 5},
        )
        self.assertEqual(ordered_media.status_code, 204)
        with self.app.app_context():
            self.assertEqual(db.session.query(project_blogs).count(), 0)
            self.assertEqual(db.session.query(project_tech_stack).count(), 1)
            self.assertEqual(db.session.query(project_media).count(), 1)
            self.assertEqual(
                db.session.execute(project_media.select()).mappings().one()[
                    "display_order"
                ],
                5,
            )

    def test_newsletter_publish_reports_missing_delivery_without_marking_sent(self):
        with self.app.app_context():
            newsletter = Newsletter(
                id=uuid4(),
                subject="Issue",
                preview_text="Preview",
                content="Body",
                status="draft",
            )
            db.session.add(newsletter)
            db.session.commit()
            newsletter_id = str(newsletter.id)

        response = self.client.post(
            f"/api/admin/newsletters/{newsletter_id}/publish",
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 501)
        with self.app.app_context():
            newsletter = db.session.get(Newsletter, UUID(newsletter_id))
            self.assertEqual(newsletter.status, "draft")
            self.assertIsNone(newsletter.sent_at)

    def test_inquiry_management_status_and_unavailable_reply_are_explicit(self):
        with self.app.app_context():
            inquiry = Inquiry(
                id=uuid4(),
                name="Jane",
                email="jane@example.com",
                inquiry_type="general",
                message="Hello",
            )
            db.session.add(inquiry)
            db.session.commit()
            inquiry_id = str(inquiry.id)

        updated = self.client.patch(
            f"/api/admin/inquiries/{inquiry_id}",
            headers=self._admin_headers(),
            json={"read": True},
        )
        marked = self.client.patch(
            "/api/admin/inquiries/mark-all-read",
            headers=self._admin_headers(),
        )
        reply = self.client.post(
            f"/api/admin/inquiries/{inquiry_id}/replies",
            headers=self._admin_headers(),
            json={"body": "Thanks for reaching out."},
        )

        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json["status"], "read")
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(marked.json["updated"], 0)
        self.assertEqual(reply.status_code, 501)

    def test_api_errors_use_a_consistent_json_envelope(self):
        validation = self.client.post(
            "/api/v1/inquiries",
            json={
                "name": "Jane",
                "email": "invalid",
                "inquiry_type": "general",
                "message": "Hello",
                "website": "",
            },
        )
        unauthorized = self.client.get("/api/admin/projects")
        missing = self.client.get("/api/v1/projects/not-found")
        first = self.client.post(
            "/api/admin/tech-stack",
            headers=self._admin_headers(),
            json={"name": "Unique Tool", "category": "Backend"},
        )
        conflict = self.client.post(
            "/api/admin/tech-stack",
            headers=self._admin_headers(),
            json={"name": "Unique Tool", "category": "Backend"},
        )
        with self.app.app_context():
            admin = db.session.get(User, self.admin_id)
            admin.role = "editor"
            db.session.commit()
        forbidden = self.client.get(
            "/api/admin/projects",
            headers=self._admin_headers(),
        )
        unknown_route = self.client.get("/api/unknown")

        self.assertEqual(first.status_code, 201)
        for response, code, status in (
            (validation, "VALIDATION_ERROR", 400),
            (unauthorized, "UNAUTHORIZED", 401),
            (forbidden, "FORBIDDEN", 403),
            (missing, "NOT_FOUND", 404),
            (conflict, "CONFLICT", 409),
            (unknown_route, "NOT_FOUND", 404),
        ):
            with self.subTest(status=status):
                self.assertEqual(response.status_code, status)
                self.assertIsInstance(response.json["error"], dict)
                self.assertEqual(response.json["error"]["code"], code)
                self.assertIn("message", response.json["error"])

    def test_admin_crud_routes_cover_each_managed_entity(self):
        project = self.client.post(
            "/api/admin/projects",
            headers=self._admin_headers(),
            json={
                "title": "CRUD Project",
                "slug": "crud-project",
                "summary": "Summary",
                "timeline": "2026",
                "project_type": "Personal",
                "category": "Web",
            },
        )
        self.assertEqual(project.status_code, 201)

        payloads = {
            "case-studies": {
                "project_id": project.json["id"],
                "context": "Context",
                "the_challenge": "Challenge",
                "the_solution": "Solution",
                "outcome": "Outcome",
            },
            "blogs": {
                "title": "CRUD Blog",
                "slug": "crud-blog",
                "excerpt": "Excerpt",
                "content": "Content",
                "topic": "Engineering",
            },
            "experiences": {
                "role_title": "Engineer",
                "organization": "Example",
                "start_year": 2020,
                "impact_statement": "Impact",
            },
            "tech-stack": {"name": "Flask", "category": "Backend"},
            "socials": {
                "platform": "GitHub",
                "url": "https://github.com/example",
                "description": "Code",
            },
            "testimonials": {"author_name": "Jane", "quote": "Great work"},
            "media": {
                "url": "https://example.com/image.png",
                "media_type": "image",
            },
            "inquiries": {
                "name": "Jane",
                "email": "jane@example.com",
                "inquiry_type": "general",
                "message": "Hello",
            },
            "followers": {"email": "reader@example.com"},
            "newsletters": {
                "subject": "Issue",
                "preview_text": "Preview",
                "content": "Body",
            },
        }

        for resource, payload in payloads.items():
            with self.subTest(resource=resource):
                created = self.client.post(
                    f"/api/admin/{resource}",
                    headers=self._admin_headers(),
                    json=payload,
                )
                self.assertEqual(created.status_code, 201, created.json)
                entity_id = created.json["id"]
                detail = self.client.get(
                    f"/api/admin/{resource}/{entity_id}",
                    headers=self._admin_headers(),
                )
                self.assertEqual(detail.status_code, 200)
                listing = self.client.get(
                    f"/api/admin/{resource}", headers=self._admin_headers()
                )
                self.assertEqual(listing.status_code, 200)
                if resource == "tech-stack":
                    self.assertIn("Backend", listing.json)
                deleted = self.client.delete(
                    f"/api/admin/{resource}/{entity_id}",
                    headers=self._admin_headers(),
                )
                self.assertEqual(deleted.status_code, 204)

        incomplete_put = self.client.put(
            f"/api/admin/projects/{project.json['id']}",
            headers=self._admin_headers(),
            json={"summary": "Incomplete replacement"},
        )
        self.assertEqual(incomplete_put.status_code, 400)


if __name__ == "__main__":
    unittest.main()
