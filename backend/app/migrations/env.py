"""Alembic environment. init_db() hands over an open connection."""

from alembic import context

from app.models.database import Base

context.configure(
    connection=context.config.attributes["connection"],
    target_metadata=Base.metadata,
    render_as_batch=True,
)
with context.begin_transaction():
    context.run_migrations()
