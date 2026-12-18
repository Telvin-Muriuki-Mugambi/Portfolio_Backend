import getpass

from sqlalchemy import select
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import TechStack, User


INITIAL_TECH_STACK = (
    ("Python", "Backend"),
    ("Flask", "Backend"),
    ("PostgreSQL", "Database"),
)


def main() -> None:
    email = input("Admin email: ").strip().lower()
    if not email or "@" not in email:
        raise ValueError("Enter a valid admin email address.")

    password = getpass.getpass("Admin password (minimum 12 characters): ")
    if len(password) < 12:
        raise ValueError("The admin password must be at least 12 characters.")

    confirm_password = getpass.getpass("Confirm admin password: ")
    if password != confirm_password:
        raise ValueError("The passwords do not match.")

    app = create_app()
    with app.app_context():
        existing_admin = db.session.execute(select(User)).scalar_one_or_none()
        if existing_admin is not None and existing_admin.email != email:
            raise RuntimeError(
                "An admin already exists with a different email. "
                "The single-admin account was not changed."
            )

        if existing_admin is None:
            db.session.add(
                User(email=email, password_hash=generate_password_hash(password))
            )

        for name, category in INITIAL_TECH_STACK:
            exists = db.session.execute(
                select(TechStack.id).where(TechStack.name == name)
            ).scalar_one_or_none()
            if exists is None:
                db.session.add(TechStack(name=name, category=category))

        db.session.commit()

    print("Initial admin and baseline technology records are ready.")


if __name__ == "__main__":
    main()
