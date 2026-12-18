"""replace nomination voting with voter roles

Revision ID: 0002_voter_roles
Revises: 0001_initial
Create Date: 2026-12-16
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0002_voter_roles"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("votes") as batch_op:
        batch_op.add_column(
            sa.Column("voter_role", sa.String(length=32), nullable=False, server_default="guest")
        )
        batch_op.alter_column("nomination_id", existing_type=sa.Integer(), nullable=True)
    op.create_index("ix_votes_event_role_project", "votes", ["event_id", "voter_role", "project_id"])


def downgrade() -> None:
    op.drop_index("ix_votes_event_role_project", table_name="votes")
    with op.batch_alter_table("votes") as batch_op:
        batch_op.alter_column("nomination_id", existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column("voter_role")
