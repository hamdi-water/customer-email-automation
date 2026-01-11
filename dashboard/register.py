import streamlit as st
import re
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from passlib.context import CryptContext
from database.models import User

DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def is_valid_email(email: str) -> bool:
    return re.match(r"[^@]+@[^@]+\.[^@]+", email)

def is_strong_password(password: str) -> bool:
    return (
        len(password) >= 8
        and re.search(r"[A-Z]", password)
        and re.search(r"[a-z]", password)
        and re.search(r"[0-9]", password)
        and re.search(r"[!@#$%^&*()_+=\-{}[\]|\\:;\"'<>,.?/]", password)
    )

def register_user(email: str, username: str, password: str):
    role = 'admin' if email.strip().lower() == 'toxxfire1@gmail.com' else 'user'
    hashed_password = hash_password(password)
    new_user = User(email=email, username=username, password_hash=hashed_password, role=role)
    
    session = Session()
    try:
        session.add(new_user)
        session.commit()
        st.success("✅ Inscription réussie ! Vous pouvez maintenant vous connecter.")
        st.session_state.page = "login"
        st.rerun()
    except IntegrityError:
        session.rollback()
        st.error("❌ L'email ou le nom d'utilisateur existe déjà.")
    except Exception as e:
        session.rollback()
        st.error(f"Erreur inattendue : {e}")
    finally:
        session.close()

def validate_email():
    email = st.session_state.register_email
    st.session_state.valid_email = is_valid_email(email)

def validate_password_strength():
    password = st.session_state.register_password
    st.session_state.strong_password = is_strong_password(password)

def show_register_form():
    st.markdown("<h2 style='text-align:center;'>📝 Créer un compte</h2>", unsafe_allow_html=True)

    st.session_state.setdefault("valid_email", True)
    st.session_state.setdefault("strong_password", True)

    email = st.text_input("📧 Email", key="register_email", on_change=validate_email)
    if email and not st.session_state.valid_email:
        st.warning("⚠️ Email invalide.")

    username = st.text_input("👤 Nom d'utilisateur", key="register_username")

    password = st.text_input("🔑 Mot de passe", type="password", key="register_password", on_change=validate_password_strength)
    if password and not st.session_state.strong_password:
        st.warning("🔒 Mot de passe faible : min 8 caractères, 1 majuscule, 1 chiffre, 1 caractère spécial.")

    confirm_password = st.text_input("🔑 Confirmer le mot de passe", type="password", key="register_confirm_password")

    if st.button("✅ S'inscrire", key="submit_register"):
        if not email or not username or not password or not confirm_password:
            st.warning("❗ Veuillez remplir tous les champs.")
        elif not st.session_state.valid_email:
            st.error("❌ Email invalide.")
        elif password != confirm_password:
            st.error("❌ Les mots de passe ne correspondent pas.")
        elif not st.session_state.strong_password:
            st.error("🔒 Mot de passe non sécurisé.")
        else:
            register_user(email, username, password)

    st.markdown("---")
    if st.button("🔙 Retour à la connexion", key="back_to_login_from_register"):
        st.session_state.page = "login"
        st.rerun()
