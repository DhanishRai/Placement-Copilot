"""Create the student account table."""
from alembic import op
import sqlalchemy as sa

revision = "0001_users"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("email <> '' AND email = lower(btrim(email))", name="ck_users_email"),
        sa.CheckConstraint("btrim(full_name) <> ''", name="ck_users_full_name"),
        sa.CheckConstraint("btrim(password_hash) <> ''", name="ck_users_password_hash"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)


def downgrade():
    raise RuntimeError("Removing account data requires a separately reviewed migration.")
