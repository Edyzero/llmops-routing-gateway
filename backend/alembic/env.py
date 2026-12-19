import os

from alembic import context
from app.db import metadata
from sqlalchemy import create_engine

with create_engine(os.getenv("DATABASE_URL", "sqlite:///strata.db")).begin() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    context.run_migrations()
