from alembic import context
from sqlalchemy.exc import OperationalError

from migrations.legacy.models import Base
from migrations.legacy.session import get_engine


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
elif (connection := context.config.attributes.get("connection")) is not None:
    migrate(connection)
else:
    try:
        with get_engine().connect() as connection:
            migrate(connection)
    except OperationalError:
        raise RuntimeError("Migration connection or execution failed. Check database access.") from None
