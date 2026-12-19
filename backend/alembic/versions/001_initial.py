"""Initial relational schema."""

import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.create_table(
        "traces",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("tenant", sa.String, index=True),
        sa.Column("created", sa.String, index=True),
        sa.Column("data", sa.JSON, nullable=False),
    )
    op.create_table(
        "spans",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("trace_id", sa.String, index=True),
        sa.Column("parent", sa.String),
        sa.Column("name", sa.String),
        sa.Column("start", sa.Float),
        sa.Column("duration_ms", sa.Float),
    )
    op.create_table(
        "usage",
        sa.Column("tenant", sa.String, primary_key=True),
        sa.Column("day", sa.String, primary_key=True),
        sa.Column("tokens", sa.Integer),
        sa.Column("usd", sa.Float),
    )
    op.create_table(
        "policies",
        sa.Column("tenant", sa.String, primary_key=True),
        sa.Column("policy", sa.String),
        sa.Column("threshold", sa.Float),
    )
    op.create_table(
        "shadows",
        sa.Column("trace_id", sa.String, primary_key=True),
        sa.Column("tier", sa.String),
        sa.Column("matched", sa.Integer),
        sa.Column("candidate", sa.String),
    )


def downgrade():
    for table in ["shadows", "policies", "usage", "spans", "traces"]:
        op.drop_table(table)
