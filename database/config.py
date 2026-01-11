# database/config.py

DB_USER = "postgres"
DB_PASSWORD = "0"
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "rpa_db"

DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
