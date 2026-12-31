"""Add reply links, history flag and original answers to messages

Revision ID: 516b5894426d
Revises: bee95392d71c
Create Date: 2026-12-31 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "516b5894426d"
down_revision: Union[str, Sequence[str], None] = "bee95392d71c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LINK_ANSWERS_TO_QUESTIONS = """
UPDATE message AS answer
SET reply_to_id = ordered.previous_id
FROM (
    SELECT
        id,
        role,
        LAG(id) OVER timeline AS previous_id,
        LAG(role) OVER timeline AS previous_role
    FROM message
    WINDOW timeline AS (PARTITION BY conversation_id ORDER BY created_at, role DESC)
) AS ordered
WHERE answer.id = ordered.id
  AND ordered.role = 'assistant'
  AND ordered.previous_role = 'user'
"""

HIDE_FLAGGED_QUESTIONS = """
UPDATE message SET in_history = false
WHERE role = 'user' AND moderation_flagged IS TRUE
"""

UNMARK_REFUSALS_TO_FLAGGED_QUESTIONS = """
UPDATE message AS refusal
SET in_history = false, moderation_flagged = NULL, moderation_categories = NULL
FROM message AS question
WHERE refusal.reply_to_id = question.id AND question.moderation_flagged IS TRUE
"""

REMARK_REFUSALS_TO_FLAGGED_QUESTIONS = """
UPDATE message SET moderation_flagged = true
WHERE role = 'assistant' AND in_history IS FALSE
"""


def upgrade() -> None:
    op.add_column("message", sa.Column("original_content", sa.Text()))
    op.add_column(
        "message",
        sa.Column("in_history", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.add_column("message", sa.Column("reply_to_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_message_reply_to_id_message"),
        "message",
        "message",
        ["reply_to_id"],
        ["id"],
    )
    op.create_unique_constraint(
        op.f("uq_message_reply_to_id"), "message", ["reply_to_id"]
    )

    op.execute(LINK_ANSWERS_TO_QUESTIONS)
    op.execute(HIDE_FLAGGED_QUESTIONS)
    op.execute(UNMARK_REFUSALS_TO_FLAGGED_QUESTIONS)

    op.create_check_constraint(
        op.f("ck_message_reply_to_matches_role"),
        "message",
        "(role = 'assistant') = (reply_to_id IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_message_reply_to_matches_role"), "message", type_="check"
    )
    op.execute(REMARK_REFUSALS_TO_FLAGGED_QUESTIONS)
    op.drop_constraint(op.f("uq_message_reply_to_id"), "message", type_="unique")
    op.drop_constraint(
        op.f("fk_message_reply_to_id_message"), "message", type_="foreignkey"
    )
    op.drop_column("message", "reply_to_id")
    op.drop_column("message", "in_history")
    op.drop_column("message", "original_content")
