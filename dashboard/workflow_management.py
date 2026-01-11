import streamlit as st
from datetime import datetime
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
import socketio
import json
from database.models import Workflow, WorkflowExecution, RPALog

# Configuration de la base de données
DB_URL = "postgresql+psycopg2://postgres:0@localhost:5432/rpa_db"
engine = create_engine(DB_URL)
Session = sessionmaker(bind=engine)

# Configuration du client WebSocket
sio = socketio.Client()

def connect_socket():
    try:
        if not sio.connected:
            sio.connect("http://localhost:5000")
    except Exception as e:
        st.warning(f"WebSocket non connecté : {e}")

def send_notification(message):
    try:
        sio.emit("send_notification", {"message": message})
    except:
        pass

# Actions disponibles dans la toolbox
TOOLBOX_ACTIONS = {
    "Standard": [
        {"name": "Envoyer Email", "type": "email", "details": {"recipient": "", "subject": "", "body": ""}},
        {"name": "Télécharger Fichier", "type": "file_download", "details": {"url": "", "save_path": ""}},
        {"name": "OCR Document", "type": "ocr", "details": {"image_path": ""}},
    ],
    "Interaction": [
        {"name": "Ouvrir Application", "type": "open_app", "details": {"element": None}},
    ]
}

def reset_workflow_state():
    st.session_state.steps = []
    st.session_state.workflow_name = ""
    st.session_state.workflow_desc = ""
    st.session_state.selected_element_json = {}

def top_bar():
    st.markdown("### 🛠️ OpenRPA - Studio")
    cols = st.columns(7)

    if cols[0].button("🆕 Nouveau Projet"):
        reset_workflow_state()
        st.success("Nouveau projet initialisé.")

    if cols[1].button("📁 Sélectionner Projet"):
        st.info("Fonctionnalité de sélection de projet en cours...")

    if cols[2].button("🆕 Nouveau Workflow"):
        if st.session_state.get("workflow_name"):
            reset_workflow_state()
            st.success("Nouveau workflow créé.")
        else:
            st.warning("Veuillez d'abord créer un projet.")

    if cols[3].button("💾 Sauvegarder"):
        if st.session_state.get("user_id"):
            save_workflow(st.session_state.user_id)
        else:
            st.warning("Utilisateur non connecté.")

    if cols[4].button("▶️ Exécuter"):
        st.info("Simulation d'exécution...")

    if cols[5].button("📄 Exporter"):
        st.download_button("Télécharger JSON", json.dumps(st.session_state.steps, indent=2), file_name="workflow.json")

    cols[6].file_uploader("📅 Importer", label_visibility="collapsed", type=["json"], key="import_json")

def display_dynamic_properties(step, i):
    if step["type"] == "open_app":
        st.button("Select Element", key=f"select_{i}", on_click=start_spy)

        if st.button("Open Selector", key=f"selector_{i}"):
            open_selector_ui()

        is_selected = step.get("element")
        btn_disabled = not bool(is_selected)
        st.button("Highlight", key=f"highlight_{i}", disabled=btn_disabled, on_click=highlight_element)

        if is_selected:
            st.json(is_selected)
    else:
        for key, val in step.items():
            if key not in ["name", "type", "description"]:
                step[key] = st.text_input(key, value=val, key=f"prop_{key}_{i}")

def uipath_style_editor():
    st.markdown("---")
    cols = st.columns([1.5, 4, 1.5])

    if "steps" not in st.session_state:
        st.session_state.steps = []
    if "workflow_name" not in st.session_state:
        st.session_state.workflow_name = ""
    if "workflow_desc" not in st.session_state:
        st.session_state.workflow_desc = ""

    with cols[0]:
        st.markdown("#### 📦 Toolbox")
        for section, tools in TOOLBOX_ACTIONS.items():
            with st.expander(section):
                for tool in tools:
                    if st.button(tool["name"], key=f"tool_{section}_{tool['type']}"):
                        step = {
                            "name": tool["name"],
                            "type": tool["type"],
                            "description": f"Étape : {tool['name']}",
                        }
                        step.update(tool["details"])
                        st.session_state.steps.append(step)
                        st.rerun()

    with cols[1]:
        st.markdown("#### 🧱 Workflow")
        for i, step in enumerate(st.session_state.steps):
            with st.expander(f"Étape {i+1} - {step['name']}"):
                step["name"] = st.text_input("Nom", step["name"], key=f"name_{i}")
                step["description"] = st.text_area("Description", step["description"], key=f"desc_{i}")
                display_dynamic_properties(step, i)
                if st.button("🗑️ Supprimer", key=f"delete_{i}"):
                    st.session_state.steps.pop(i)
                    st.rerun()

    with cols[2]:
        st.markdown("#### ⚙️ Propriétés")
        st.session_state.workflow_name = st.text_input("Nom du Workflow", st.session_state.workflow_name)
        st.session_state.workflow_desc = st.text_area("Description", st.session_state.workflow_desc)

def start_spy():
    st.session_state.selected_element_json = {
        "filename": "%ProgramFiles%\\Google\\Chrome\\Application\\chrome.exe",
        "processname": "chrome",
        "arguments": " ",
        "Selector": "Windows",
        "search_descendants": "True",
        "mouse_over_search": "False"
    }
    st.success("Élément sélectionné !")

def highlight_element():
    st.info("Highlight de l'élément en cours...")

def open_selector_ui():
    st.session_state.selected_element_json = {
        "filename": "%ProgramFiles%\\Google\\Chrome\\Application\\chrome.exe",
        "processname": "chrome",
        "arguments": " ",
        "Selector": "Windows",
        "search_descendants": "True",
        "mouse_over_search": "False"
    }
    st.success("Sélecteur ouvert et données JSON chargées")

def save_workflow(user_id):
    session = Session()
    try:
        workflow = Workflow(
            name=st.session_state.workflow_name,
            description=st.session_state.workflow_desc
        )
        session.add(workflow)
        session.commit()

        workflow_exec = WorkflowExecution(
            user_id=user_id,
            workflow_id=workflow.id,
            status='pending',
            custom_steps=st.session_state.steps,
            started_at=datetime.utcnow()
        )
        session.add(workflow_exec)

        log = RPALog(
            user_id=user_id,
            action="create_workflow",
            status="success",
            details=f"Workflow créé avec {len(st.session_state.steps)} étapes.",
            timestamp=datetime.utcnow()
        )
        session.add(log)
        session.commit()

        name = workflow.name
        send_notification(f"Nouveau workflow '{name}' sauvegardé.")
        st.success("✅ Workflow sauvegardé avec succès.")

    except Exception as e:
        st.error(f"Erreur lors de l’enregistrement : {e}")
    finally:
        session.close()

def workflow_management_page(user_id):
    st.session_state.user_id = user_id
    connect_socket()
    top_bar()
    uipath_style_editor()
