# Portfolio_Backend

## Local setup

1. Install the project dependencies:

   ```sh
   pipenv install
   ```

2. Copy `.env.example` to `.env`, set unique `SECRET_KEY` and `JWT_SECRET_KEY`
   values, and update `CORS_ORIGINS` with the exact origins of your portfolio
   and admin app. Comma-separate multiple origins; do not include URL paths.
3. Set `DATABASE_URL` to your PostgreSQL connection string, then start the app:

   ```sh
   pipenv run python run.py
   ```

For a local PostgreSQL database and containerized API, copy `.env.example` to
`.env` and run:

```sh
docker compose up --build
```

Compose overrides `DATABASE_URL` so the API connects to the `db` service. The
example PostgreSQL credentials are for local development only. Stop the
services with `docker compose down`; add `-v` only when you intend to delete the
local database volume.

The application factory is `app.create_app()`. `APP_ENV`, `FLASK_DEBUG`, and
`TESTING` control the runtime flags. Debug mode is always disabled when
`APP_ENV=production`. The `DATABASE_URL`, both secrets, and allowed CORS origins
are read from the process environment (or `.env` for local development).

For production, start the factory with a WSGI server:

```sh
pipenv run gunicorn 'app:create_app()'
```

Schema migration commands are available through Flask-Migrate once database
models have been added. Initialize the migration repository once, then create
and apply migrations with:

```sh
pipenv run flask --app app:create_app db init
pipenv run flask --app app:create_app db migrate -m "Initial schema"
pipenv run flask --app app:create_app db upgrade
```

Back up the target database before applying migrations. For a fresh local
database, create the initial admin and baseline technology records with:

```sh
pipenv run python scripts/seed_initial_data.py
```

The script prompts for the admin email and password; it does not put credentials
in command arguments or source code. It hashes the password, creates an admin
only when one does not exist, and refuses to replace an existing admin with a
different email. Re-running it for the same admin does not change the password
or duplicate the baseline technology records. The `users` table also enforces
at most one row at the database level.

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
authentication and `403` for an authenticated non-admin. No content-management
routes exist yet; apply this guard when adding write/delete, draft, subscriber,
or inquiry-management handlers.

Database writes in the seed script use SQLAlchemy's ORM, which binds values
separately from SQL rather than interpolating them into SQL statements. Use the
same parameterized-query approach for future database code.
