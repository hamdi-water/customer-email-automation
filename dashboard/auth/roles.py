from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from database.models import User
from sqlalchemy.orm.exc import NoResultFound  # Pour gérer les erreurs

# Connexion à la base PostgreSQL
DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)


def get_user_role(user_id: int) -> str:
    """Retourne le rôle d'un utilisateur à partir de son ID."""
    session = Session()
    try:
        user = session.query(User).filter_by(id=user_id).one()  # `.one()` lèvera une exception s'il n'y a pas exactement un résultat
        return user.role
    except NoResultFound:
        return "unknown"  # Retourne un rôle "inconnu" si l'utilisateur n'est pas trouvé
    finally:
        session.close()


def is_admin(user_id: int) -> bool:
    """Vérifie si l'utilisateur est un admin."""
    return get_user_role(user_id) == "admin"


def is_user(user_id: int) -> bool:
    """Vérifie si l'utilisateur est un utilisateur normal."""
    return get_user_role(user_id) == "user"
