from logging.config import fileConfig
from database.models import Base  # Assure-toi que ce chemin correspond à l'emplacement de tes modèles
target_metadata = Base.metadata  # Ceci permet à Alembic de trouver les métadonnées

from sqlalchemy import engine_from_config
from sqlalchemy import pool
from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
# Connexion à la base de données
config = context.config
section = config.config_ini_section
# target_metadata est déjà défini correctement ci-dessus

# Interpréter le fichier de configuration pour la journalisation Python
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Pas besoin de cette ligne : target_metadata = None

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,  # Cela doit être bien défini
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata  # Ici aussi
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
