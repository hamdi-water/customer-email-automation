import streamlit as st
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from dashboard.auth.roles import is_admin
from database.models import User, WorkflowExecution, RPALog
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
import random
import time
import socketio

# Connexion à la base PostgreSQL
DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

# Chargement des données
def load_users(filter_by_status=None):
    session = Session()
    query = session.query(User)
    if filter_by_status is not None:
        query = query.filter_by(is_active=filter_by_status)
    users = query.all()
    session.close()
    return users
from sqlalchemy.orm import joinedload

def load_workflows(filter_by_status=None):
    session = Session()
    query = session.query(WorkflowExecution).options(joinedload(WorkflowExecution.workflow))
    if filter_by_status:
        query = query.filter_by(status=filter_by_status)
    workflows = query.all()
    session.close()
    return workflows

def load_rpa_logs():
    session = Session()
    logs = session.query(RPALog).all()
    session.close()
    return logs

def generate_workflow_statistics(workflows):
    statuses = [wf.status for wf in workflows]
    durations = [(wf.finished_at - wf.started_at).total_seconds()
                 for wf in workflows if wf.finished_at]
    return statuses, durations

def send_real_time_notification(message):
    try:
        sio = socketio.Client()
        sio.connect("http://localhost:5000")
        sio.emit('send_notification', message)
        sio.disconnect()
    except Exception as e:
        st.warning(f"Échec de la notification WebSocket : {e}")
    time.sleep(1)

def reset_user_password(user_id):
    new_password = str(random.randint(100000, 999999))
    session = Session()
    user = session.query(User).filter_by(id=user_id).first()
    if user:
        user.password_hash = new_password  # ⚠️ À remplacer par un vrai hash
        session.commit()
    session.close()
    return new_password

def update_user_role(user_id, new_role):
    session = Session()
    user = session.query(User).filter_by(id=user_id).first()
    if user:
        user.role = new_role
        session.commit()
    session.close()

# Fonction principale
def admin_dashboard(user_id=None):
    # En-tête avec bouton de déconnexion
    col1, col2 = st.columns([8, 1])
    with col1:
        st.title("🛠️ Dashboard Administrateur RPA")
    with col2:
         if st.button("🔒 Déconnexion"):
            st.session_state.clear()
            st.success("Déconnecté avec succès.")
            st.rerun()


    if user_id and is_admin(user_id):
        # ✅ Message de bienvenue temporaire
        welcome_placeholder = st.empty()
        welcome_placeholder.success("Bienvenue, Administrateur !")
        time.sleep(2)
        welcome_placeholder.empty()

        with st.sidebar:
            user_filter = st.selectbox("📋 Filtrer utilisateurs", ["Tous", "Actifs", "Inactifs"])
            workflow_filter = st.selectbox("⚙️ Filtrer workflows", ["Tous", "En cours", "Terminé", "Échoué"])

        user_status = None if user_filter == "Tous" else (user_filter == "Actifs")
        workflow_status = None if workflow_filter == "Tous" else workflow_filter

        with st.container():
            st.subheader("👥 Gestion des Utilisateurs")
            users = load_users(user_status)
            user_df = pd.DataFrame([{
                "Email": u.email,
                "Nom d'utilisateur": u.username,
                "Rôle": u.role,
                "Statut": "Actif" if u.is_active else "Inactif"
            } for u in users])
            st.dataframe(user_df, use_container_width=True)

        with st.container():
            st.subheader("📊 Surveillance des Workflows")
            workflows = load_workflows(workflow_status)
            statuses, durations = generate_workflow_statistics(workflows)

            st.markdown(f"**Nombre total de workflows :** {len(workflows)}")
            if durations:
                avg_duration = sum(durations) / len(durations)
                st.markdown(f"**Durée moyenne :** {avg_duration:.2f} secondes")

            wf_df = pd.DataFrame([{
                "Nom du Workflow": w.workflow.name if w.workflow else "Inconnu",
                "Statut": w.status,
                "Démarré à": w.started_at,
                "Terminé à": w.finished_at
            } for w in workflows])
            st.dataframe(wf_df, use_container_width=True)

            if statuses:
                st.markdown("**Répartition des Statuts**")
                fig, ax = plt.subplots()
                pd.Series(statuses).value_counts().plot(kind='bar', ax=ax, color='lightblue')
                ax.set_xlabel("Statut")
                ax.set_ylabel("Nombre")
                st.pyplot(fig)

        with st.container():
            st.subheader("📁 Logs des Agents RPA")
            logs = load_rpa_logs()
            log_df = pd.DataFrame([{
                "Agent": l.agent_name,
                "Action": l.action,
                "Statut": l.status,
                "Détails": l.details,
                "Timestamp": l.timestamp
            } for l in logs])
            st.dataframe(log_df, use_container_width=True)

        with st.container():
            st.subheader("🧰 Actions Administratives")

            users = load_users()
            emails = [u.email for u in users]
            selected_user_email = st.selectbox("📌 Sélectionner un utilisateur", emails)
            action = st.selectbox("🔧 Action", ["Activer", "Désactiver", "Réinitialiser le mot de passe", "Supprimer", "Modifier le rôle"])

            if action == "Modifier le rôle":
                new_role = st.selectbox("🎭 Nouveau rôle", ["admin", "user"])
                if st.button("✅ Appliquer le changement de rôle"):
                    session = Session()
                    user = session.query(User).filter_by(email=selected_user_email).first()
                    if user:
                        update_user_role(user.id, new_role)
                        send_real_time_notification(f"Rôle de {selected_user_email} changé en {new_role}")
                        st.success("✅ Rôle mis à jour avec succès.")
                    session.close()
            elif st.button("✅ Appliquer l'action"):
                session = Session()
                user = session.query(User).filter_by(email=selected_user_email).first()
                if user:
                    if action == "Activer":
                        user.is_active = True
                        msg = f"{selected_user_email} activé."
                    elif action == "Désactiver":
                        user.is_active = False
                        msg = f"{selected_user_email} désactivé."
                    elif action == "Réinitialiser le mot de passe":
                        new_pwd = reset_user_password(user.id)
                        msg = f"Mot de passe réinitialisé : {new_pwd}"
                    elif action == "Supprimer":
                        session.delete(user)
                        msg = f"{selected_user_email} supprimé."
                    session.commit()
                    send_real_time_notification(msg)
                    st.success(f"✅ {msg}")
                session.close()
                st.rerun()
    else:
        st.error("🔒 Accès refusé : réservée aux administrateurs.")
