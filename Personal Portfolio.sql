CREATE TABLE "users" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "email" varchar UNIQUE NOT NULL,
  "password_hash" varchar NOT NULL,
  "role" varchar NOT NULL DEFAULT 'admin',
  "created_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "experiences" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "role_title" varchar NOT NULL,
  "organization" varchar NOT NULL,
  "start_year" int NOT NULL,
  "end_year" int,
  "impact_statement" text NOT NULL,
  "display_order" int NOT NULL DEFAULT 0,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "tech_stack" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "name" varchar UNIQUE NOT NULL,
  "category" varchar NOT NULL,
  "appear" boolean NOT NULL DEFAULT true,
  "display_order" int NOT NULL DEFAULT 0
);

CREATE TABLE "socials" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "platform" varchar NOT NULL,
  "url" varchar NOT NULL,
  "description" varchar NOT NULL,
  "display_order" int NOT NULL DEFAULT 0,
  "is_visible" boolean NOT NULL DEFAULT true
);

CREATE TABLE "testimonials" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "project_id" uuid,
  "author_name" varchar NOT NULL,
  "author_role" varchar,
  "organization" varchar,
  "quote" text NOT NULL,
  "is_visible" boolean NOT NULL DEFAULT true,
  "display_order" int NOT NULL DEFAULT 0,
  "created_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "projects" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "title" varchar NOT NULL,
  "slug" varchar UNIQUE NOT NULL,
  "summary" text NOT NULL,
  "timeline" varchar NOT NULL,
  "content" text,
  "project_type" varchar NOT NULL,
  "category" varchar NOT NULL,
  "live_url" varchar,
  "repo_url" varchar,
  "status" varchar NOT NULL DEFAULT 'draft',
  "is_featured" boolean NOT NULL DEFAULT false,
  "published_at" timestamptz,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "blogs" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "title" varchar NOT NULL,
  "slug" varchar UNIQUE NOT NULL,
  "excerpt" text NOT NULL,
  "content" text NOT NULL,
  "topic" varchar NOT NULL,
  "read_time_minutes" int,
  "status" varchar NOT NULL DEFAULT 'draft',
  "published_at" timestamptz,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "case_studies" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "project_id" uuid UNIQUE NOT NULL,
  "context" text NOT NULL,
  "the_challenge" text NOT NULL,
  "the_solution" text NOT NULL,
  "outcome" text NOT NULL,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "media" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "url" varchar NOT NULL,
  "media_type" varchar NOT NULL,
  "alt_text" varchar,
  "caption" varchar,
  "uploaded_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "inquiries" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "name" varchar NOT NULL,
  "email" varchar NOT NULL,
  "inquiry_type" varchar NOT NULL,
  "message" text NOT NULL,
  "status" varchar NOT NULL DEFAULT 'unread',
  "created_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "followers" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "email" varchar UNIQUE NOT NULL,
  "status" varchar NOT NULL DEFAULT 'active',
  "subscribed_at" timestamptz NOT NULL DEFAULT (now()),
  "unsubscribed_at" timestamptz
);

CREATE TABLE "newsletters" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "subject" varchar NOT NULL,
  "preview_text" varchar NOT NULL,
  "content" text NOT NULL,
  "status" varchar NOT NULL DEFAULT 'draft',
  "sent_at" timestamptz,
  "created_at" timestamptz NOT NULL DEFAULT (now()),
  "updated_at" timestamptz NOT NULL DEFAULT (now())
);

CREATE TABLE "project_blogs" (
  "project_id" uuid NOT NULL,
  "blog_id" uuid NOT NULL,
  PRIMARY KEY ("project_id", "blog_id")
);

CREATE TABLE "project_tech_stack" (
  "project_id" uuid NOT NULL,
  "tech_id" uuid NOT NULL,
  PRIMARY KEY ("project_id", "tech_id")
);

CREATE TABLE "project_media" (
  "project_id" uuid NOT NULL,
  "media_id" uuid NOT NULL,
  "display_order" int NOT NULL DEFAULT 0,
  PRIMARY KEY ("project_id", "media_id")
);

CREATE TABLE "blog_media" (
  "blog_id" uuid NOT NULL,
  "media_id" uuid NOT NULL,
  "display_order" int NOT NULL DEFAULT 0,
  PRIMARY KEY ("blog_id", "media_id")
);

CREATE INDEX ON "projects" ("slug");

CREATE INDEX ON "projects" ("status");

CREATE INDEX ON "blogs" ("slug");

CREATE INDEX ON "blogs" ("status");

COMMENT ON TABLE "experiences" IS 'Work experience entries shown on the portfolio';

COMMENT ON COLUMN "experiences"."end_year" IS 'Null indicates current / Present role';

COMMENT ON COLUMN "tech_stack"."name" IS 'Technology or tool name';

COMMENT ON COLUMN "tech_stack"."category" IS 'e.g. Frontend, Backend, Database, DevOps';

COMMENT ON COLUMN "tech_stack"."appear" IS 'Whether to display on Home page';

COMMENT ON TABLE "socials" IS 'Powers the Elsewhere links on Contact and footer';

COMMENT ON COLUMN "socials"."platform" IS 'e.g. GitHub, LinkedIn, X, RSS';

COMMENT ON COLUMN "testimonials"."project_id" IS 'Optional link to a specific project';

COMMENT ON COLUMN "projects"."content" IS 'Full case study in Markdown';

COMMENT ON COLUMN "projects"."project_type" IS 'e.g. Personal, Freelance, Client, Open Source';

COMMENT ON COLUMN "projects"."category" IS 'e.g. Web App, API, Design System';

COMMENT ON COLUMN "projects"."status" IS 'draft | published | archived';

COMMENT ON COLUMN "blogs"."content" IS 'Article body in Markdown';

COMMENT ON COLUMN "blogs"."topic" IS 'e.g. Engineering, Design, Career';

COMMENT ON COLUMN "blogs"."status" IS 'draft | published | archived';

COMMENT ON TABLE "case_studies" IS 'Structured case study breakdown belonging exclusively to a single project';

COMMENT ON COLUMN "media"."url" IS 'Hosted image, diagram, or video/embed URL';

COMMENT ON COLUMN "media"."media_type" IS 'image | video | diagram';

COMMENT ON COLUMN "inquiries"."inquiry_type" IS 'hiring | freelance | general';

COMMENT ON COLUMN "inquiries"."status" IS 'unread | read | replied | archived';

COMMENT ON COLUMN "followers"."status" IS 'active | unsubscribed';

COMMENT ON COLUMN "newsletters"."status" IS 'draft | scheduled | sent';

COMMENT ON TABLE "project_blogs" IS 'Many-to-many links allowing projects and blog posts to reference each other';

ALTER TABLE "project_blogs" ADD FOREIGN KEY ("project_id") REFERENCES "projects" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "project_blogs" ADD FOREIGN KEY ("blog_id") REFERENCES "blogs" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "project_tech_stack" ADD FOREIGN KEY ("project_id") REFERENCES "projects" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "project_tech_stack" ADD FOREIGN KEY ("tech_id") REFERENCES "tech_stack" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "project_media" ADD FOREIGN KEY ("project_id") REFERENCES "projects" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "project_media" ADD FOREIGN KEY ("media_id") REFERENCES "media" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "blog_media" ADD FOREIGN KEY ("blog_id") REFERENCES "blogs" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "blog_media" ADD FOREIGN KEY ("media_id") REFERENCES "media" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "projects" ADD FOREIGN KEY ("id") REFERENCES "case_studies" ("project_id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "testimonials" ADD FOREIGN KEY ("project_id") REFERENCES "projects" ("id") ON DELETE SET NULL DEFERRABLE INITIALLY IMMEDIATE;
