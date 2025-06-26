"""Switch to enum for invoice statuses

Revision ID: 989c445369cf
Revises: 9e5b06caa148
Create Date: 2025-06-26 09:58:31.637997

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '989c445369cf'
down_revision: Union[str, None] = '9e5b06caa148'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


invoice_status_enum = sa.Enum(
    'IN_PROGRESS', 'READY', 'REVIEW', 'PUBLISHED', 'FAILED',
    name='invoicestatus'
)


def upgrade() -> None:
    """Upgrade schema."""
    invoice_status_enum.create(op.get_bind(), checkfirst=True)

    op.drop_column('uploaded_files', 'status')

    op.add_column(
        'uploaded_files',
        sa.Column(
            'status',
            invoice_status_enum,
            nullable=False,
            server_default='IN_PROGRESS',
        ),
    )
    # ### end Alembic commands ###


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('uploaded_files', 'status')

    invoice_status_enum.drop(op.get_bind(), checkfirst=True)

    op.add_column(
        'uploaded_files',
        sa.Column('status', sa.String(), nullable=True)
    )
    # ### end Alembic commands ###
