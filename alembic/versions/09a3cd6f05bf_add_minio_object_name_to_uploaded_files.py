"""Add minio_object_name to uploaded_files

Revision ID: 09a3cd6f05bf
Revises: 1c9e6b95580a
Create Date: 2025-06-12 11:22:43.634354

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '09a3cd6f05bf'
down_revision: Union[str, None] = '1c9e6b95580a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('uploaded_files', sa.Column('minio_object_name', sa.String(), nullable=True))



def downgrade() -> None:
    op.drop_column('uploaded_files', 'minio_object_name')
