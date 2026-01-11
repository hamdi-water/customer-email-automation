import streamlit as st
import random
import bcrypt
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from database.models import User
from dashboard.auth.roles import get_user_role
from utils.email_sender import send_email_code

DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

def send_2fa_code(email):
    code = random.randint(100000, 999999)
    st.session_state.generated_2fa_code = str(code)
    st.session_state.asked_2fa = True
    st.session_state.code_email = email

    try:
        send_email_code(email, code)
    except Exception as e:
        st.error(f"Erreur lors de l'envoi du code 2FA : {e}")

def check_password(email, password):
    session = Session()
    user = session.query(User).filter_by(email=email).first()
    session.close()
    if user and user.is_active and bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
        return user
    return "inactive" if user and not user.is_active else None

def login():
    st.markdown("<h1 style='text-align:center;'>🔐 Connexion RPA avec 2FA</h1>", unsafe_allow_html=True)

    if "step" not in st.session_state:
        st.session_state.step = "credentials"

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.session_state.step == "credentials":
            email = st.text_input("📧 Email", key="login_email_input")
            password = st.text_input("🔒 Mot de passe", type="password", key="login_password_input")

            btn1, btn2 = st.columns([2, 1])
            with btn1:
                if st.button("✅ Se connecter", key="submit_login_btn"):
                    user_check = check_password(email, password)
                    if user_check == "inactive":
                        st.error("❌ Votre compte est désactivé.")
                    elif user_check:
                        st.session_state.temp_user_id = user_check.id
                        st.session_state.step = "2fa"
                        st.session_state.login_email_value = email
                        st.session_state.login_password_value = password
                        send_2fa_code(email)
                        st.rerun()
                    else:
                        st.error("❌ Email ou mot de passe incorrect.")

            with btn2:
                if st.button("🆕 Créer un compte"):
                    st.session_state.page = "register"
                    st.rerun()

        elif st.session_state.step == "2fa":
            st.subheader("🔐 Vérification 2FA")
            code_input = st.text_input("Entrez le code 2FA reçu", max_chars=6, key="2fa_code_input")

            if st.button("Vérifier le code"):
                if code_input == st.session_state.get("generated_2fa_code"):
                    st.success("✅ Authentification réussie !")
                    st.session_state.logged_in = True
                    st.session_state.user_id = st.session_state.temp_user_id
                    st.session_state.role = get_user_role(st.session_state.user_id)

                    # Nettoyage
                    for key in ["step", "temp_user_id", "generated_2fa_code", "code_email"]:
                        st.session_state.pop(key, None)

                    # Redirection
                    st.session_state.page = "admin_dashboard" if st.session_state.role == "admin" else "user_dashboard"
                    st.rerun()
                else:
                    st.error("❌ Code incorrect.")

            if st.button("🔁 Retour"):
                st.session_state.step = "credentials"
                st.rerun()
