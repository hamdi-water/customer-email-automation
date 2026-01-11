import streamlit as st
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from datetime import datetime
import socketio

from database.models import Workflow, User, WorkflowExecution, RPALog

# Connexion DB
DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

# WebSocket pour notifications
sio = socketio.Client()

def connect_socket():
    try:
        sio.connect("http://localhost:5000")
    except Exception as e:
        st.warning(f"WebSocket non connecté : {e}")

def send_notification(message):
    try:
        sio.emit("send_notification", {"message": message})
    except:
        pass

# Charger tous les workflows disponibles
def load_workflows():
    session = Session()
    workflows = session.query(Workflow).all()
    session.close()
    return workflows

# Affichage des détails d’un workflow
def show_workflow_details(workflow):
    st.write(f"📄 **Nom** : {workflow.name}")
    st.write(f"📝 **Description** : {workflow.description}")
    st.write(f"📅 **Créé le** : {workflow.created_at}")
    st.write(f"🕓 **Mis à jour le** : {workflow.updated_at}")

# Ajouter un workflow à un utilisateur
def add_to_profile(user_id, workflow_id):
    session = Session()

    # Vérifier si ce workflow est déjà assigné à l'utilisateur
    existing = session.query(WorkflowExecution).filter_by(
        user_id=user_id, workflow_id=workflow_id
    ).first()

    if existing:
        st.info("✅ Ce workflow est déjà dans votre profil.")
        session.close()
        return

    # Créer l'exécution planifiée
    execution = WorkflowExecution(
        user_id=user_id,
        workflow_id=workflow_id,
        status="pending",
        started_at=datetime.utcnow()
    )
    session.add(execution)

    # Log de l'action
    log = RPALog(
        user_id=user_id,
        action="add_workflow",
        description=f"Ajout du workflow ID {workflow_id} depuis le marketplace",
        timestamp=datetime.utcnow()
    )
    session.add(log)

    session.commit()
    session.close()

    send_notification(f"Workflow ID {workflow_id} ajouté depuis le marketplace")
    st.success("🎉 Workflow ajouté à votre profil avec succès.")

# Recherche par nom
def search_workflows(workflows, search_term):
    return [w for w in workflows if search_term.lower() in w.name.lower()]

# Interface principale
def workflow_marketplace(user_id):
    st.title("🛒 Marketplace de Workflows")
    connect_socket()

    workflows = load_workflows()
    search_term = st.text_input("🔍 Rechercher un workflow", "")
    if search_term:
        workflows = search_workflows(workflows, search_term)

    if not workflows:
        st.warning("Aucun workflow trouvé.")
        return

    per_page = 5
    page = st.number_input("Page", min_value=1, max_value=(len(workflows) - 1) // per_page + 1, step=1)
    start = (page - 1) * per_page
    end = start + per_page
    paginated = workflows[start:end]

    for workflow in paginated:
        with st.expander(f"🧩 {workflow.name}"):
            show_workflow_details(workflow)
            if st.button(f"📥 Ajouter à mon profil", key=f"add_{workflow.id}"):
                add_to_profile(user_id, workflow.id)

# Lancement si exécution directe
if __name__ == "__main__":
    if 'logged_in' in st.session_state and st.session_state.logged_in:
        workflow_marketplace(st.session_state.user_id)
    else:
        st.warning("🔐 Veuillez vous connecter pour accéder au Marketplace.")
