from datetime import datetime, timedelta
import streamlit as st
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from database.models import User
from dashboard.auth.roles import get_user_role  # Gestion des rôles
import socketio

# Connexion à la base PostgreSQL
DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

# Configuration de WebSocket
sio = socketio.Client()

# Connexion WebSocket pour notifications en temps réel
def connect_socket():
    try:
        sio.connect("http://localhost:5000")
    except Exception as e:
        st.error(f"Erreur de connexion WebSocket : {e}")

def send_notification(message):
    sio.emit('send_notification', {'message': message})

def set_preferences(user_id):
    st.subheader("Préférences utilisateur")
    session = Session()
    user = session.query(User).filter_by(id=user_id).first()
    
    notifications_enabled = st.checkbox("Activer les notifications", value=user.notifications_enabled)
    theme = st.selectbox("Choisir un thème", ['light', 'dark'], index=0 if user.theme == 'light' else 1)
    
    user.notifications_enabled = notifications_enabled
    user.theme = theme
    session.commit()
    
    send_notification("Préférences mises à jour avec succès.")
    st.success("Préférences mises à jour avec succès.")

def manage_roles():
    st.subheader("Gestion des rôles des utilisateurs")
    session = Session()
    users = session.query(User).all()
    
    user_email = st.selectbox("Choisir un utilisateur", [user.email for user in users])
    new_role = st.selectbox("Attribuer un nouveau rôle", ['admin', 'user'])
    
    if st.button("Attribuer rôle"):
        user = session.query(User).filter_by(email=user_email).first()
        user.role = new_role
        session.commit()
        send_notification(f"Le rôle de {user.email} a été changé en {new_role}.")
        st.success(f"Le rôle de {user.email} a été changé en {new_role}.")
    
def enable_2fa(user_id):
    """Activer l'authentification à deux facteurs pour un utilisateur."""
    session = Session()
    user = session.query(User).filter_by(id=user_id).first()
    
    if user:
        user.two_factor_enabled = True
        session.commit()
        st.success("L'authentification à deux facteurs a été activée.")
    else:
        st.error("Utilisateur non trouvé.")

def check_session_timeout(last_activity_time, timeout_duration):
    """Vérifie si la session a expiré."""
    if datetime.now() - last_activity_time > timedelta(seconds=timeout_duration):
        st.warning("Votre session a expiré. Vous serez déconnecté.")
        st.session_state.logged_in = False
        st.experimental_rerun()

def logout():
    """Permet à un utilisateur de se déconnecter."""
    st.session_state.logged_in = False
    st.session_state.clear()  # Efface les données de session
    st.success("Vous avez été déconnecté.")
    st.experimental_rerun()

def settings_page(user_id):
    """Page des paramètres de l'utilisateur."""
    st.title("⚙️ Paramètres de l'utilisateur")

    # Connexion à WebSocket pour notifications
    connect_socket()

    # Gérer les rôles si l'utilisateur est un administrateur
    role = get_user_role(user_id)
    if role == "admin":
        manage_roles()
    
    # Paramètres de l'utilisateur
    set_preferences(user_id)

    # Activer ou désactiver 2FA
    enable_2fa(user_id)

    # Bouton de déconnexion
    if st.button("Se déconnecter"):
        logout()

if __name__ == "__main__":
    if 'logged_in' in st.session_state and st.session_state.logged_in:
        settings_page(st.session_state.user_id)
    else:
        st.warning("Vous devez être connecté pour accéder à cette page.")
