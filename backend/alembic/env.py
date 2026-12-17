from alembic import context

from backend.app.core.config import Settings
from backend.app.infrastructure.db import Base, make_engine

config = context.config
url = config.attributes.get("database_url") or Settings().database_url
engine = make_engine(url)

if context.is_offline_mode():
    context.configure(url=engine.url.render_as_string(hide_password=False), target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, transaction_per_migration=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()

