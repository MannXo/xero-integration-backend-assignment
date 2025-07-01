"""create monthly usage mview

Revision ID: 71d9bc183eaa
Revises: b02f92f4a355
Create Date: 2025-07-01 15:45:02.737169

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '71d9bc183eaa'
down_revision: Union[str, None] = 'b02f92f4a355'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE MATERIALIZED VIEW monthly_usage_view AS
        SELECT
            organization_id,
            DATE_TRUNC('month', timestamp) AS month,
            COUNT(*) AS event_count
        FROM
            usage_events
        WHERE event_type = 'INVOICE_PROCESSED'
        GROUP BY
            organization_id, DATE_TRUNC('month', timestamp);
    """)

    op.execute("""
        CREATE INDEX idx_monthly_usage_view_org_month
        ON monthly_usage_view (organization_id, month);
    """)


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS monthly_usage_view")
