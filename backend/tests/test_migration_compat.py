from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import User, UserRole

MIGRATION_USERS_DDL = """
CREATE TABLE users (
    id INTEGER NOT NULL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255),
    role VARCHAR(20) DEFAULT 'employee' NOT NULL
)
"""


def make_migrated_schema_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as connection:
        connection.execute(text(MIGRATION_USERS_DDL))
    return engine


def test_migration_created_lowercase_employee_role_is_loadable():
    engine = make_migrated_schema_engine()
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (name, email, password_hash, role) "
                    "VALUES (:name, :email, :password_hash, :role)"
                ),
                {
                    "name": "Migrated Employee",
                    "email": "migrated@example.test",
                    "password_hash": "not-a-real-hash",
                    "role": "employee",
                },
            )

        with Session(engine) as session:
            user = session.scalar(
                select(User).where(User.email == "migrated@example.test")
            )

        assert user is not None
        assert user.role is UserRole.EMPLOYEE
        assert user.role.value == "employee"
    finally:
        engine.dispose()


def test_orm_writes_lowercase_role_values_for_migration_compatibility():
    engine = make_migrated_schema_engine()
    try:
        with Session(engine) as session:
            session.add(
                User(
                    name="New Agent",
                    email="new-agent@example.test",
                    password_hash="not-a-real-hash",
                    role=UserRole.AGENT,
                )
            )
            session.commit()

            stored_role = session.execute(
                text(
                    "SELECT role FROM users WHERE email = :email"
                ),
                {"email": "new-agent@example.test"},
            ).scalar_one()

        assert stored_role == "agent"
    finally:
        engine.dispose()
