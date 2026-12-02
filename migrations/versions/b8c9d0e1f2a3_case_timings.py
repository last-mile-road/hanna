"""case timings: HANNA number issue time and the capture-to-number view

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-02
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


VIEW = """
CREATE OR REPLACE VIEW case_timings AS
SELECT c.id AS case_id,
       c.country_id,
       min(cap.captured_at) AS submitted_at,
       max(r.finished_at) AS extraction_finished_at,
       max(r.review_finished_at) AS review_finished_at,
       c.hanna_number,
       c.hanna_number_at,
       EXTRACT(EPOCH FROM (c.hanna_number_at - min(cap.captured_at)))::int AS total_seconds,
       EXTRACT(EPOCH FROM (max(r.finished_at) - min(cap.captured_at)))::int
           AS extraction_seconds,
       EXTRACT(EPOCH FROM (c.hanna_number_at - max(r.finished_at)))::int
           AS review_seconds
  FROM cases c
  JOIN captures cap ON cap.case_id = c.id
  LEFT JOIN capture_pages p ON p.capture_id = cap.id
  LEFT JOIN runs r ON r.id = p.run_id
 GROUP BY c.id, c.country_id, c.hanna_number, c.hanna_number_at
"""


def upgrade() -> None:
    op.add_column(
        "cases",
        sa.Column("hanna_number_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(VIEW)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS case_timings")
    op.drop_column("cases", "hanna_number_at")
