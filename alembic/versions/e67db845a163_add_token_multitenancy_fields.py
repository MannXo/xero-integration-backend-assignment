"""add_token_multitenancy_fields

Revision ID: e67db845a163
Revises: 8feb1b1eb411
Create Date: 2025-06-15 13:30:27.116187

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e67db845a163'
down_revision: Union[str, None] = '8feb1b1eb411'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        'tokens', 'expires_at',
        existing_type=sa.Integer(),
        type_=sa.DateTime(),
        postgresql_using="to_timestamp(expires_at)",
        existing_nullable=False
    )
    op.alter_column('tokens', 'tenant',
                    existing_type=sa.String(length=100),
                    nullable=False)
    op.create_index('ix_tokens_tenant', 'tokens', ['tenant'])
    op.add_column('tokens', sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('tokens', sa.Column('last_used_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('tokens', 'last_used_at')
    op.drop_column('tokens', 'revoked')
    op.drop_index('ix_tokens_tenant', table_name='tokens')
    op.alter_column('tokens', 'tenant',
                    existing_type=sa.String(length=100),
                    nullable=True)

    op.alter_column(
        'tokens', 'expires_at',
        existing_type=sa.DateTime(),
        type_=sa.Integer(),
        postgresql_using="extract(epoch from expires_at)::int",
        existing_nullable=False
    )
