"""Add aggregate_crimes table and dataset provenance columns."""

from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"


def _existing_cols(bind, table_name: str) -> set[str]:
    insp = sa.inspect(bind)
    if not insp.has_table(table_name):
        return set()
    return {c["name"] for c in insp.get_columns(table_name)}


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if insp.has_table("datasets"):
        cols = _existing_cols(bind, "datasets")
        for col_name, default_val in [
            ("data_mode", "synthetic"),
            ("source_name", None),
            ("year_range", None),
            ("granularity", None),
            ("limitations", None),
            ("attribution", None),
        ]:
            if col_name not in cols:
                op.add_column(
                    "datasets",
                    sa.Column(col_name, sa.String(), nullable=True, server_default=default_val),
                )

    if not insp.has_table("aggregate_crimes"):
        op.create_table(
            "aggregate_crimes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("datasets.id"), index=True),
            sa.Column("source_id", sa.String(), index=True),
            sa.Column("year", sa.Integer(), index=True),
            sa.Column("month", sa.Integer(), nullable=True, index=True),
            sa.Column("state", sa.String(), index=True),
            sa.Column("district", sa.String(), index=True),
            sa.Column("reporting_unit", sa.String(), nullable=True),
            sa.Column("unit_type", sa.String(), nullable=True),
            sa.Column("crime_category", sa.String(), index=True),
            sa.Column("original_category", sa.String(), nullable=True),
            sa.Column("legal_code", sa.String(), nullable=True),
            sa.Column("crime_count", sa.Integer()),
            sa.Column("data_granularity", sa.String(), index=True),
            sa.Column("source_url", sa.String(), nullable=True),
        )


def downgrade():
    op.drop_table("aggregate_crimes")
