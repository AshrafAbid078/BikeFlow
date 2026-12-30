"""Run schema migrations with a connection selected by the migration command."""

from alembic import context

from backend.app.db import Base

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError(
        "Use python -m backend.app.migrate to select the database explicitly."
    )

context.configure(connection=connection, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
