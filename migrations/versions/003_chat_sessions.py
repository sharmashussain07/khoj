"""Add chat_sessions table and session_id foreign key on history."""

from alembic import op
import sqlalchemy as sa

revision = "003"
down_revision = "002"


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not insp.has_table("chat_sessions"):
        op.create_table(
            "chat_sessions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("owner", sa.Integer(), sa.ForeignKey("users.id"), index=True),
            sa.Column("title", sa.String()),
            sa.Column("created_at", sa.String()),
            sa.Column("updated_at", sa.String()),
        )

    if insp.has_table("history"):
        cols = {c["name"] for c in insp.get_columns("history")}
        if "session_id" not in cols:
            op.add_column(
                "history",
                sa.Column("session_id", sa.Integer(), nullable=True),
            )


def downgrade():
    op.drop_table("chat_sessions")
