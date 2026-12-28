"""Accounts, invitations, private and shared collections, shared answers."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

USER_LINKS = {
    "collections": "owner_id",
    "documents": "uploaded_by",
    "conversations": "user_id",
    "api_keys": "user_id",
}


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "login_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_login_sessions_user_id", "login_sessions", ["user_id"])
    op.create_table(
        "invites",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "collection_members",
        sa.Column(
            "collection_id",
            sa.String(36),
            sa.ForeignKey("collections.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )

    for table, column in USER_LINKS.items():
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column(column, sa.String(36), nullable=True))
            batch.create_foreign_key(f"fk_{table}_{column}", "users", [column], ["id"])
            if column != "uploaded_by":
                batch.create_index(f"ix_{table}_{column}", [column])

    # nothing had an owner before, so existing collections stay open to the team
    with op.batch_alter_table("collections") as batch:
        batch.add_column(
            sa.Column("is_team", sa.Boolean(), nullable=False, server_default=sa.true())
        )
    with op.batch_alter_table("collections") as batch:
        batch.alter_column("is_team", server_default=None)
    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("share_token", sa.String(64), nullable=True))
        batch.create_unique_constraint("uq_conversations_share_token", ["share_token"])

    op.create_index("ix_documents_collection_id", "documents", ["collection_id"])
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])


def downgrade() -> None:
    raise NotImplementedError("Restore the backup made before the upgrade instead.")
