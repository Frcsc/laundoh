"""Clean up indexes, date_of_birth type and constraint names

Revision ID: d55691343c21
Revises: f6ad63018c9b
Create Date: 2026-12-16 08:10:45.635005

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "d55691343c21"
down_revision: Union[str, Sequence[str], None] = "f6ad63018c9b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RENAMES = [
    ("user", "user_pkey", "pk_user"),
    ("user", "user_email_key", "uq_user_email"),
    ("user_profile", "user_profile_pkey", "pk_user_profile"),
    ("user_profile", "user_profile_user_id_fkey", "fk_user_profile_user_id_user"),
]


def upgrade() -> None:
    op.drop_index("idx_user_email_phone", table_name="user")
    op.drop_index("ix_user_id", table_name="user")
    op.drop_index("ix_user_profile_id", table_name="user_profile")

    for table, old, new in RENAMES:
        op.execute(f'ALTER TABLE "{table}" RENAME CONSTRAINT {old} TO {new}')

    op.alter_column(
        "user_profile",
        "date_of_birth",
        existing_type=sa.String(),
        type_=sa.Date(),
        postgresql_using="date_of_birth::date",
    )


def downgrade() -> None:
    op.alter_column(
        "user_profile",
        "date_of_birth",
        existing_type=sa.Date(),
        type_=sa.String(),
        postgresql_using="date_of_birth::varchar",
    )

    for table, old, new in RENAMES:
        op.execute(f'ALTER TABLE "{table}" RENAME CONSTRAINT {new} TO {old}')

    op.create_index("ix_user_profile_id", "user_profile", ["id"])
    op.create_index("ix_user_id", "user", ["id"])
    op.create_index("idx_user_email_phone", "user", ["email"])
