from alembic import op
from backend.db import meta

revision = "001"
down_revision = None


def upgrade():
    meta.create_all(op.get_bind())
