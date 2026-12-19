"""Add voter hash to each vote record so users can later change/cancel their vote.

Revision ID: 0003_add_voter_hash_to_votes
Revises: 0002_voter_roles
Create Date: 2026-12-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_add_voter_hash_to_votes"
down_revision: Union[str, None] = "0002_voter_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add voter_hash column to track which user currently holds a vote
    op.add_column("votes", sa.Column("voter_hash", sa.String(64)))
    # Ensure one vote per (event, voter) pair
    op.create_index("uq_votes_event_voter_hash", "votes", ["event_id", "voter_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_votes_event_voter_hash", table_name="votes")
    with op.batch_alter_table("votes") as batch_op:
        batch_op.drop_column("voter_hash", create_order=True)
