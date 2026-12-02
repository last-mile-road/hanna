"""timing views: per form (capture) and per case

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-12-02

extraction_seconds = last run finished - capture submitted
review_seconds     = last review finished - last run finished
total_seconds      = HANNA number issued - capture submitted
total_to_review    = last review finished - capture submitted (works without a number)
"""

from typing import Sequence, Union

from alembic import op


revision: str = "c9d0e1f2a3b4"
down_revision: Union[str, Sequence[str], None] = "b8c9d0e1f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CASE_VIEW = """
CREATE OR REPLACE VIEW case_timings AS
SELECT c.id AS case_id,
       c.country_id,
       min(cap.captured_at) AS submitted_at,
       max(r.finished_at) AS extraction_finished_at,
       max(r.review_finished_at) AS review_finished_at,
       c.hanna_number,
       c.hanna_number_at,
       EXTRACT(EPOCH FROM (c.hanna_number_at - min(cap.captured_at)))::int
           AS total_seconds,
       EXTRACT(EPOCH FROM (max(r.finished_at) - min(cap.captured_at)))::int
           AS extraction_seconds,
       EXTRACT(EPOCH FROM (max(r.review_finished_at) - max(r.finished_at)))::int
           AS review_seconds,
       EXTRACT(EPOCH FROM (max(r.review_finished_at) - min(cap.captured_at)))::int
           AS total_to_review_seconds
  FROM cases c
  JOIN captures cap ON cap.case_id = c.id
  LEFT JOIN capture_pages p ON p.capture_id = cap.id
  LEFT JOIN runs r ON r.id = p.run_id
 GROUP BY c.id, c.country_id, c.hanna_number, c.hanna_number_at
"""

CAPTURE_VIEW = """
CREATE OR REPLACE VIEW capture_timings AS
SELECT cap.id AS capture_id,
       cap.case_id,
       cap.captured_at AS submitted_at,
       max(r.finished_at) AS extraction_finished_at,
       max(r.review_finished_at) AS review_finished_at,
       c.hanna_number,
       c.hanna_number_at,
       EXTRACT(EPOCH FROM (c.hanna_number_at - cap.captured_at))::int
           AS total_seconds,
       EXTRACT(EPOCH FROM (max(r.finished_at) - cap.captured_at))::int
           AS extraction_seconds,
       EXTRACT(EPOCH FROM (max(r.review_finished_at) - max(r.finished_at)))::int
           AS review_seconds,
       EXTRACT(EPOCH FROM (max(r.review_finished_at) - cap.captured_at))::int
           AS total_to_review_seconds
  FROM captures cap
  JOIN cases c ON c.id = cap.case_id
  LEFT JOIN capture_pages p ON p.capture_id = cap.id
  LEFT JOIN runs r ON r.id = p.run_id
 GROUP BY cap.id, cap.case_id, cap.captured_at, c.hanna_number, c.hanna_number_at
"""


def upgrade() -> None:
    op.execute(CASE_VIEW)
    op.execute(CAPTURE_VIEW)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS capture_timings")
    op.execute("DROP VIEW IF EXISTS case_timings")
