"""remove path column from uploadedfile

Revision ID: 8feb1b1eb411
Revises: 09a3cd6f05bf
Create Date: 2025-06-12 12:58:23.834448

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8feb1b1eb411'
down_revision: Union[str, None] = '09a3cd6f05bf'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column('uploaded_files', 'path')


def downgrade() -> None:
    op.add_column('uploaded_files', sa.Column('path', sa.String(), nullable=False))
