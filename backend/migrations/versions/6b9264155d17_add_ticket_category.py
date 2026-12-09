from alembic import op
import sqlalchemy as sa

revision = "0004_ticket_category"
down_revision = "0003_user_role"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column(
        "tickets",
        sa.Column("category", sa.String(length=50), nullable=False, server_default="Other"),
    )

def downgrade():
    op.drop_column("tickets", "category")
