"""Add tenants, super-admins, user roles and UUID primary keys

Revision ID: f2ea1593b2cf
Revises: d55691343c21
Create Date: 2026-12-18 07:51:48.497762

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "f2ea1593b2cf"
down_revision: Union[str, Sequence[str], None] = "d55691343c21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _drop_user_keys() -> None:
    op.drop_constraint(
        "fk_user_profile_user_id_user", "user_profile", type_="foreignkey"
    )
    op.drop_constraint("uq_user_profile_user_id", "user_profile", type_="unique")
    op.drop_constraint("pk_user_profile", "user_profile", type_="primary")
    op.drop_constraint("pk_user", "user", type_="primary")


def _create_user_keys() -> None:
    op.create_primary_key("pk_user", "user", ["id"])
    op.create_primary_key("pk_user_profile", "user_profile", ["id"])
    op.create_unique_constraint("uq_user_profile_user_id", "user_profile", ["user_id"])
    op.create_foreign_key(
        "fk_user_profile_user_id_user", "user_profile", "user", ["user_id"], ["id"]
    )


def _copy_profile_user_ids() -> None:
    user = sa.table("user", sa.column("id"), sa.column("new_id"))
    profile = sa.table("user_profile", sa.column("user_id"), sa.column("new_user_id"))
    op.execute(
        profile.update()
        .where(profile.c.user_id == user.c.id)
        .values(new_user_id=user.c.new_id)
    )


def _replace_old_ids() -> None:
    _drop_user_keys()
    op.drop_column("user_profile", "user_id")
    op.drop_column("user_profile", "id")
    op.drop_column("user", "id")
    op.alter_column("user", "new_id", new_column_name="id")
    op.alter_column("user_profile", "new_id", new_column_name="id")
    op.alter_column(
        "user_profile", "new_user_id", new_column_name="user_id", nullable=False
    )
    _create_user_keys()


def upgrade() -> None:
    new_uuid = sa.text("gen_random_uuid()")
    op.add_column(
        "user",
        sa.Column("new_id", sa.Uuid(), server_default=new_uuid, nullable=False),
    )
    op.add_column(
        "user_profile",
        sa.Column("new_id", sa.Uuid(), server_default=new_uuid, nullable=False),
    )
    op.add_column("user_profile", sa.Column("new_user_id", sa.Uuid()))
    _copy_profile_user_ids()
    _replace_old_ids()
    op.alter_column("user", "id", server_default=None)
    op.alter_column("user_profile", "id", server_default=None)

    op.create_table(
        "tenant",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("type", sa.String(), server_default="standard", nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant")),
        sa.UniqueConstraint("name", name=op.f("uq_tenant_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_tenant_slug")),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["user.id"],
            name=op.f("fk_tenant_created_by_id_user"),
        ),
        sa.CheckConstraint(
            "type IN ('default', 'standard')", name=op.f("ck_tenant_type")
        ),
        sa.CheckConstraint("name = lower(name)", name=op.f("ck_tenant_name_lowercase")),
    )
    op.create_index(
        "uq_tenant_single_default",
        "tenant",
        ["type"],
        unique=True,
        postgresql_where=sa.text("type = 'default'"),
    )

    op.add_column(
        "user",
        sa.Column("role", sa.String(), server_default="member", nullable=False),
    )
    op.add_column(
        "user",
        sa.Column(
            "is_superadmin", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )
    op.add_column("user", sa.Column("tenant_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_user_tenant_id_tenant"), "user", "tenant", ["tenant_id"], ["id"]
    )
    op.create_index(op.f("ix_user_tenant_id"), "user", ["tenant_id"])
    op.create_check_constraint(
        op.f("ck_user_role"), "user", "role IN ('admin', 'member')"
    )
    op.create_check_constraint(
        op.f("ck_user_tenant_required"),
        "user",
        "is_superadmin OR tenant_id IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_user_tenant_required"), "user", type_="check")
    op.drop_constraint(op.f("ck_user_role"), "user", type_="check")
    op.drop_index(op.f("ix_user_tenant_id"), table_name="user")
    op.drop_constraint(op.f("fk_user_tenant_id_tenant"), "user", type_="foreignkey")
    op.drop_column("user", "tenant_id")
    op.drop_column("user", "is_superadmin")
    op.drop_column("user", "role")
    op.drop_index("uq_tenant_single_default", table_name="tenant")
    op.drop_table("tenant")

    op.add_column(
        "user", sa.Column("new_id", sa.Integer(), sa.Identity(), nullable=False)
    )
    op.add_column(
        "user_profile",
        sa.Column("new_id", sa.Integer(), sa.Identity(), nullable=False),
    )
    op.add_column("user_profile", sa.Column("new_user_id", sa.Integer()))
    _copy_profile_user_ids()
    _replace_old_ids()
