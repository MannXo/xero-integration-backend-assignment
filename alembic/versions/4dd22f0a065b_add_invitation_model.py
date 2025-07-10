"""add invitation model

Revision ID: 4dd22f0a065b
Revises: 48e0855e26a3
Create Date: 2025-07-09 07:34:11.303042

"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4dd22f0a065b'
down_revision: Union[str, None] = '48e0855e26a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'invitations',
        sa.Column('id', sa.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('email', sa.String(length=255), nullable=False, unique=True),
        sa.Column('token', sa.String(length=255), nullable=False, unique=True),
        sa.Column('client_id', sa.UUID(as_uuid=True), sa.ForeignKey('client.id'), nullable=False),
        sa.Column('invited_by', sa.UUID(as_uuid=True), sa.ForeignKey('users.id')),
        sa.Column('used', sa.Boolean(), nullable=False, default=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("timezone('utc', now())"))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('invitations')
