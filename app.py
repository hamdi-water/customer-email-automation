import streamlit as st

st.set_page_config(page_title="RPA Platform", layout="wide")

import os
from dotenv import load_dotenv
import subprocess
import threading

#  Modules
import dashboard.user_dashboard as user_dashboard

from dashboard.login import login
from dashboard.register import show_register_form
import dashboard.admin_dashboard as admin_dashboard

# Chargement des variables d'environnement
load_dotenv()
DB_URL = os.getenv('DB_URL', 'postgresql+psycopg2://postgres:0@localhost:5432/rpa_db')
os.environ['DATABASE_URL'] = DB_URL

# Lancement serveur WebSocket
def start_websocket_server():
    subprocess.run(["python", "websocket/server.py"])

threading.Thread(target=start_websocket_server, daemon=True).start()

# Navigation
if "page" not in st.session_state:
    st.session_state.page = "login"
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

#  Routage
if not st.session_state.logged_in:
    if st.session_state.page == "login":
        login()
    elif st.session_state.page == "register":
        show_register_form()
else:
    role = st.session_state.get("role", "user")
    user_id = st.session_state.get("user_id")
    user_name = st.session_state.get("user_name")
    if role == "admin":
        admin_dashboard.admin_dashboard(user_id)
    else:
        user_dashboard.user_dashboard(user_id)
