from sqlalchemy import create_engine
from sqlalchemy_utils import database_exists, create_database
from database.models import Base

# URL PostgreSQL (ajuste si nécessaire)
DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"

def create_db():
    # Vérifie si la base existe, sinon la crée
    if not database_exists(DB_URL):
        print("🚀 Base de données 'rpa_db' non trouvée, création en cours...")
        create_database(DB_URL)
    else:
        print("✅ La base de données 'rpa_db' existe déjà.")

    # Création des tables
    engine = create_engine(DB_URL)
    Base.metadata.create_all(engine)
    print("📦 Toutes les tables ont été créées avec succès.")

if __name__ == "__main__":
    create_db()
