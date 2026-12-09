"""Add employee and agent roles to users."""

from alembic import op
import sqlalchemy as sa

revision = "0003_user_role"
down_revision = "0002_user_password_hash"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column(
            "role",
            sa.String(length=20),
            nullable=False,
            server_default="employee",
        ),
    )


def downgrade():
    op.drop_column("users", "role")
