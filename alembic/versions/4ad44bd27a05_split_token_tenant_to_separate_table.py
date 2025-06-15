"""split token tenant to separate table

Revision ID: 4ad44bd27a05
Revises: e67db845a163
Create Date: 2025-06-15 15:44:39.713755

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4ad44bd27a05'
down_revision: Union[str, None] = 'e67db845a163'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column('tokens', 'tenant')

    op.create_table(
        'tenants',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('token_id', sa.Integer, sa.ForeignKey('tokens.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('tenant_id', sa.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column('auth_event_id', sa.UUID(as_uuid=True), nullable=True),
        sa.Column('tenant_type', sa.String(length=50), nullable=True),
        sa.Column('tenant_name', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
def downgrade() -> None:
    op.drop_table('tenants')
    op.add_column('tokens', sa.Column('tenant', sa.String(length=100), nullable=True, index=True))

