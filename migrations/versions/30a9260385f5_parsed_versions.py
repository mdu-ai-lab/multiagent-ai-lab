"""What the upload worker read from each uploaded version

Revision ID: 30a9260385f5
Revises: 4b9e2f7a1c3d
Create Date: 2026-12-21

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "30a9260385f5"
down_revision: str | Sequence[str] | None = "4b9e2f7a1c3d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Times are stored in UTC. mrag.db.UtcDateTime adds the time zone back when SQLite reads them.
# Migrations use the plain column type, so they never depend on the current app code
UTC_TIME = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "parsed_versions",
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.Column("parser", sa.String(length=40), nullable=False),
        sa.Column("document", sa.JSON(), nullable=False),
        sa.Column("created_at", UTC_TIME, nullable=False),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["document_versions.id"],
            name=op.f("fk_parsed_versions_version_id_document_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("version_id", name=op.f("pk_parsed_versions")),
    )


def downgrade() -> None:
    op.drop_table("parsed_versions")
