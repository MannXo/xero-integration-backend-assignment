"""add_uuid_keys

Revision ID: 35a42566282c
Revises: 4ad44bd27a05
Create Date: 2025-06-16 10:38:40.132569

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '35a42566282c'
down_revision: Union[str, None] = '4ad44bd27a05'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # USERS
    op.add_column('users', sa.Column('uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    conn.execute(sa.text("UPDATE users SET uuid = gen_random_uuid()"))
    op.alter_column('users', 'uuid', nullable=False)

    # TOKENS
    op.add_column('tokens', sa.Column('uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    conn.execute(sa.text("UPDATE tokens SET uuid = gen_random_uuid()"))
    op.alter_column('tokens', 'uuid', nullable=False)

    # TENANTS
    op.add_column('tenants', sa.Column('token_uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    conn.execute(sa.text("UPDATE tenants SET token_uuid = gen_random_uuid()"))
    op.alter_column('tenants', 'token_uuid', nullable=False)

    # UPLOADED FILES
    op.add_column('uploaded_files', sa.Column('uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    op.add_column('uploaded_files', sa.Column('user_uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    conn.execute(sa.text("UPDATE uploaded_files SET uuid = gen_random_uuid(), user_uuid = gen_random_uuid()"))
    op.alter_column('uploaded_files', 'uuid', nullable=False)
    op.alter_column('uploaded_files', 'user_uuid', nullable=False)

    # INVOICE DATA
    op.add_column('invoice_data', sa.Column('uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    op.add_column('invoice_data', sa.Column('uploaded_file_uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    conn.execute(sa.text("UPDATE invoice_data SET uuid = gen_random_uuid(), uploaded_file_uuid = gen_random_uuid()"))
    op.alter_column('invoice_data', 'uuid', nullable=False)
    op.alter_column('invoice_data', 'uploaded_file_uuid', nullable=False)

    # INVOICE LINE ITEMS
    op.add_column('invoice_line_items', sa.Column('uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    op.add_column('invoice_line_items', sa.Column('invoice_uuid', sa.dialects.postgresql.UUID(as_uuid=True), unique=True, nullable=True))
    conn.execute(sa.text("UPDATE invoice_line_items SET uuid = gen_random_uuid(), invoice_uuid = gen_random_uuid()"))
    op.alter_column('invoice_line_items', 'uuid', nullable=False)
    op.alter_column('invoice_line_items', 'invoice_uuid', nullable=False)



def downgrade() -> None:
    op.drop_column('invoice_line_items', 'invoice_uuid')
    op.drop_column('invoice_line_items', 'uuid')
    op.drop_column('invoice_data', 'uploaded_file_uuid')
    op.drop_column('invoice_data', 'uuid')
    op.drop_column('uploaded_files', 'user_uuid')
    op.drop_column('uploaded_files', 'uuid')
    op.drop_column('tenants', 'token_uuid')
    op.drop_column('tokens', 'uuid')
    op.drop_column('users', 'uuid')