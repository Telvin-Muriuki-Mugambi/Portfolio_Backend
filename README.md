# Portfolio_Backend

## Local setup

1. Install the project dependencies:

   ```sh
   pipenv install
   ```

2. Copy `.env.example` to `.env`, set unique `SECRET_KEY` and `JWT_SECRET_KEY`
   values, and update `CORS_ORIGINS` with the exact origins of your portfolio
   and admin app. Comma-separate multiple origins; do not include URL paths or
   use `*`. Credentialed CORS is enabled for those origins, with JSON and
   bearer-token headers allowed.
3. Set `DATABASE_URL` to your PostgreSQL connection string, then start the app:

   ```sh
   pipenv run python run.py
   ```

The local development API is available at `http://localhost:5001`.

For local PostgreSQL and a containerized API, copy `.env.example` to `.env`,
then start the database, apply migrations, and start the API:

```sh
docker compose -f docker-compose.yml up --build -d db
./scripts/run_migrations.sh
docker compose -f docker-compose.yml up --build -d api
./scripts/bootstrap_admin.sh
```

The API is available at `http://localhost:8000`. Compose overrides
`DATABASE_URL` so the API connects to the `db` service, and binds both
development services to localhost. The example PostgreSQL credentials are for
local development only. Stop services with
`docker compose -f docker-compose.yml down`; add `-v` only when you intend to
delete the local database volume.

## Public form security

The contact and newsletter POST routes accept only JSON and have a 64 KiB
request-body limit. Both are limited to 5 requests per client IP per hour.
The admin login endpoint is limited to 5 requests per client IP per minute.
Rate-limit state is held in memory, so counters reset on restart and are only
accurate with one worker process and one instance. Before scaling beyond that,
set `RATELIMIT_STORAGE_URI` (or `REDIS_URL`) to a shared Redis URL.

Both POST requests must include an empty `website` honeypot field. In
production, they must also include `captcha_token`, a Cloudflare Turnstile
token. The frontend must render Turnstile with action `contact` for contact
submissions and `newsletter` for subscriptions. The backend verifies the token
server-side and checks its action and hostname. Invalid/missing tokens return
400, provider outages fail closed with 503, and rate-limited requests return
429. The client must not treat a CAPTCHA verification failure as a successful
submission. The frontend needs the public Turnstile sitekey; only the private
secret belongs in the backend environment.

For local development, `.env.example` disables Turnstile while keeping the
honeypot and rate limiting enabled. For production (including the planned Railway deployment):

- Set `APP_ENV=production` and `TURNSTILE_ENABLED=true`.
- Store the Turnstile secret in `TURNSTILE_SECRET_KEY` in the host's secret
  environment settings; do not commit it. Set the hostname in
  `TURNSTILE_ALLOWED_HOSTNAMES` without scheme or path, and restrict the
  Turnstile sitekey to that hostname in Cloudflare.
- Run one replica with one Gunicorn worker (the Dockerfile default) unless
  shared Redis rate-limit storage is configured.
- On Railway, set the *pre-deploy* command to
  `flask --app app:create_app db upgrade`. Leave the start command empty so the
  Dockerfile starts the API.
- Set `TRUSTED_PROXY_HOPS=1` when deployed behind one trusted reverse proxy so
  per-IP limits use the client address. Do not trust forwarded headers from
  arbitrary direct clients.
- Set `CORS_ORIGINS` to the exact deployed origins only. The current public
  site origin is `https://telvin-muriuki-mugambi.github.io` (the GitHub Pages
  repository path is not part of an origin); the admin origin is
  `https://admin-seven-kappa-13.vercel.app`. Add `http://localhost:5173` and
  `http://localhost:5174` only for local browser development; the app refuses
  to start with them when `APP_ENV=production`. Origins must not include paths or wildcards;
  if a full page URL is supplied, the app canonicalizes it to its origin.

CORS controls whether browsers expose responses to a listed origin; it does
not authenticate callers or stop scripts and bots from sending requests.
CAPTCHA, the honeypot, rate limits, backend validation, and deployment
configuration are separate controls.

Create a compressed PostgreSQL backup with:

```sh
./scripts/backup_database.sh
```

By default, backups are timestamped under `backups/` and are excluded from Git.
An optional output path can be supplied. The script refuses to overwrite an
existing destination.

The application factory is `app.create_app()`. `APP_ENV`, `FLASK_DEBUG`, and
`TESTING` control the runtime flags. Debug mode is always disabled when
`APP_ENV=production`. The `DATABASE_URL`, both secrets, and allowed CORS origins
are read from the process environment (or `.env` for local development).

For production, start the factory with a WSGI server:

```sh
pipenv run gunicorn 'app:create_app()'
```

Database migrations are versioned under `migrations/`. Apply the current
migrations to the Docker Compose database with:

```sh
./scripts/run_migrations.sh
```

Back up the target database before applying migrations. To create a new
migration after changing models, use Flask-Migrate's `db migrate` command,
review the generated file, and then apply it with the helper above. For a fresh
local database, create the initial admin and baseline technology records with:

```sh
pipenv run python -m app.scripts.seed_initial_data
```

The script prompts for the admin email and password; it does not put credentials
in command arguments or source code. It hashes the password, creates an admin
only when one does not exist, and refuses to replace an existing admin with a
different email. Re-running it for the same admin does not change the password
or duplicate the baseline technology records. The `users` table also enforces
at most one row at the database level.

To inspect the database from the terminal, run:

```sh
pipenv run python -m app.scripts.print_data
```

The script lists every table, its row count, and up to 20 sample rows. Use
`--limit 0` to print every row, or `--limit N` to choose another per-table
limit. It uses generated `SELECT` queries only; password and password-hash
columns are redacted in the output.

## Request validation and serialization

Marshmallow schemas for the portfolio entities are defined in
`app/schemas.py`. Load request JSON with the matching schema to validate
required fields, email addresses, and enumerated values. Use the same required
field checks for `POST` and `PUT`; for `PATCH`, pass `partial=True`:

```python
from app.schemas import ProjectSchema

validated_data = ProjectSchema().load(request.get_json(), partial=True)
```

Schema validation raises `marshmallow.ValidationError` for invalid input.
Serialize model instances with `.dump()`. User serialization omits both
`password` and `password_hash`; when creating a user, hash the validated
password before storing it in `password_hash`. Project/blog relationship
summaries are intentionally shallow to avoid recursive response structures.

## Admin authentication

`POST /api/auth/login` accepts a JSON `email` and `password`, verifies the
password against the stored hash, and returns a JWT access token. Send the
token in an `Authorization: Bearer <token>` header. Protect admin-only route
handlers with `@admin_required` from `app.auth`; it checks both the token and
the user's current database role, returning `401` for missing or invalid
authentication and `403` for an authenticated non-admin.

## API routes

Public routes are available under both `/api/v1` and `/api/public`:

- `GET /projects[?category=...&type=...]` and `GET /projects/<slug-or-id>` return
  published projects only.
- `GET /blog` and `GET /blog/<slug-or-id>` return published articles; filter
  with `?topic=…` (or `?category=…`).
- `GET /experience`, `/tech-stack`, `/social-links`, and `/testimonials`
  return portfolio-visible records.
- `POST /inquiries` (also `/contact`) accepts a validated contact submission.
- `POST /newsletter/subscriptions` (also `/followers`) subscribes an email.
  Active duplicates return the existing subscription; unsubscribed addresses
  are reactivated instead of duplicated.

Admin CRUD is under `/api/admin` for `projects`, `blogs`, `case-studies`,
`experiences`, `tech-stack`, `socials`, `testimonials`, `media`, `inquiries`,
`followers`, and `newsletters`. Collection/detail routes support `GET`, `POST`,
`PATCH`, `PUT`, and `DELETE` as applicable. Blog, experience, and social links
also have the admin-screen aliases `/blog`, `/experience`, and `/social-links`.
Admin technologies are grouped by category in collection responses.
Project/blog publication uses `POST /<resource>/<id>/publish`. Attach or detach
project/blog, project/technology, and project/blog media with `PUT` or `DELETE`
on the corresponding `/projects/<id>/blogs/<id>`,
`/projects/<id>/tech-stack/<id>`, or `/.../<id>/media/<id>` link route;
`PATCH` on media links changes display order.
The inquiry manager also supports `PATCH /inquiries/mark-all-read`; replies
return `501` until email delivery and reply-history storage are configured.

Newsletter delivery is not configured. Its publish action returns `501` and
does not mark an issue as sent; CRUD can still create and update drafts and
scheduled issues. Admin list endpoints accept `page` and `limit` (maximum 100),
with resource-appropriate status/category/type/topic filters.

Errors use a JSON envelope of the form
`{"error":{"code":"...","message":"..."}}`; validation errors also include
`details`. HTTP errors, including `400`, `401`, `403`, `404`, and `409`, use the
same envelope.

Database writes in the seed script use SQLAlchemy's ORM, which binds values
separately from SQL rather than interpolating them into SQL statements. Use the
same parameterized-query approach for future database code.
