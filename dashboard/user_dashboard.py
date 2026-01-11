import streamlit as st
from streamlit_autorefresh import st_autorefresh
import pandas as pd
from datetime import datetime
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode

from sqlalchemy import func
from modules.email_manager.email_utils import (
    fetch_unread_emails,
    EmailSession,
    EmailConnectionError,
    EmailSessionError,
    send_real_email_reply
)
from database import SessionLocal
from modules.chatbot.orchestrator import process_new_email
from database.models import ConversationThread, EmailLog

# Liste des états possibles pour le filtre
CATEGORY_LIST = [
    "devis_envoyé", "en_attente_confirmation", "commande_confirmée",
    "facture_envoyée", "livraison_programmée", "réclamation",
    "devis_refusé", "commande_annulée", "paiement_partiel",
    "réclamation_livraison", "réclamation_produit",
    "demande_information", "terminé"
]

# Icônes de statut pour l’onglet E-mails
STATUS_ICON = {
    'devis_envoyé':            '🕒 En cours',
    'en_attente_confirmation': '🕒 En cours',
    'commande_confirmée':      '🕒 En cours',
    'facture_envoyée':         '✅ Traité',
    'livraison_programmée':    '✅ Traité',
    'terminé':                 '✅ Traité',
    'réclamation':             '❓ En attente',
    'devis_refusé':            '❌ Erreur',
    'commande_annulée':        '❌ Erreur',
    'paiement_partiel':        '❌ Erreur',
    'demande_information':     '🕒 En cours',
    'réclamation_livraison':   '❓ En attente',
    'réclamation_produit':     '❓ En attente'
}
ERROR_STATES = ['commande_annulée', 'devis_refusé', 'paiement_partiel']

def user_dashboard(user_id):
    # Auto-refresh toutes les 7 secondes
    st_autorefresh(interval=7000, key='auto_refresh')
    st.session_state.setdefault('emails', [])
    st.session_state.setdefault('processed_ids', set())
    st.session_state.setdefault('logs', [])

    st.title("📥 Tableau de bord utilisateur")
    tab1, tab2, tab3 = st.tabs(["E-mails", "Conversations", "Rapports"])

    # --- Onglet 1 : E-mails ---
    with tab1:
        # Sidebar pour les filtres
        with st.sidebar:
            cat_filter    = st.selectbox("Filtrer par état", ['Toutes'] + CATEGORY_LIST)
            thread_filter = st.text_input("Filtrer par Thread ID")

        # Si pas encore connecté, afficher le formulaire de connexion IMAP
        if not st.session_state.get("connected", False):
            st.subheader("🔐 Connexion à la messagerie")
            with st.form("login_form"):
                account = st.text_input("Adresse e-mail")
                pwd     = st.text_input("Mot de passe", type="password")
                submit  = st.form_submit_button("Se connecter")
            if submit:
                if account and pwd:
                    try:
                        session = EmailSession(account, pwd)
                        session.connect()
                        st.session_state.session   = session
                        st.session_state.connected = True
                        st.session_state.mail_user = account
                        st.success("✅ Connecté avec succès !")
                    except (EmailConnectionError, EmailSessionError) as e:
                        st.error(f"❌ Erreur IMAP : {e}")
                else:
                    st.error("Veuillez remplir tous les champs.")
            return

        # Récupération des e-mails non lus (limités à 5 par appel)
        raw_emails = fetch_unread_emails(st.session_state.session, limit=5)
        new_processed = False

        # Pour chaque e-mail non lu, on le traite s'il n'a pas déjà été traité
        for parsed in raw_emails:
            uid = parsed.get('imap_id')
            if uid in st.session_state.processed_ids:
                continue

            st.session_state.processed_ids.add(uid)

            # --- Traitement de l'e-mail via l'orchestrator ---
            db = SessionLocal()
            result = process_new_email(parsed, db)
            db.close()

            # On assemble l'objet e-mail enrichi
            email_obj = {
                **parsed,
                **result,
                'received_at': datetime.utcnow()
            }
            # On l'insère en tête de liste
            st.session_state.emails.insert(0, email_obj)
            new_processed = True

        # Si de nouveaux e-mails ont été traités, on relance le rerun pour rafraîchir l'affichage
        if new_processed:
            st.rerun()

        # === Mise à jour du thread_state depuis la base pour chaque e-mail en session ===
        db = SessionLocal()
        for e in st.session_state.emails:
            thr = db.query(ConversationThread).get(e['thread_id'])
            if thr:
                e['thread_state'] = thr.current_state
        db.close()
        # =================================================

        # Application des filtres mémoires
        if cat_filter != 'Toutes':
            filtered = [e for e in st.session_state.emails if e.get('thread_state') == cat_filter]
        else:
            filtered = st.session_state.emails

        if thread_filter:
            filtered = [e for e in filtered if str(e.get('thread_id', '')).startswith(thread_filter)]

        # Construction du DataFrame pour AgGrid
        df = pd.DataFrame([{
            "Thread ID": e.get("thread_id"),
            "État":      e.get("thread_state"),
            "Sujet":     e.get("subject"),
            "De":        e.get("from"),
            "Reçu":      e.get("received_at"),
            "Statut":    (
                '❌ Erreur' if e.get('thread_state') in ERROR_STATES else
                STATUS_ICON.get(e.get('thread_state'), '🕒 En cours')
            )
        } for e in filtered])

        st.subheader("📬 E-mails traités")
        if df.empty:
            st.info("Aucun e-mail traité pour le moment.")

        # Configuration de la grille AgGrid
        gb = GridOptionsBuilder.from_dataframe(df)
        gb.configure_selection("single")
        grid_response = AgGrid(
            df,
            gridOptions=gb.build(),
            update_mode=GridUpdateMode.SELECTION_CHANGED,
            fit_columns_on_grid_load=True,
            height=300
        )

        # Affichage du journal détaillé pour le thread sélectionné
        selected = grid_response.get("selected_rows", [])
        if isinstance(selected, list) and selected:
            sel_id = selected[0].get("Thread ID")
            st.markdown("### 📘 Journal du Thread sélectionné")
            db = SessionLocal()
            logs = (
                db.query(EmailLog)
                  .filter_by(thread_id=sel_id)
                  .order_by(EmailLog.timestamp)
                  .all()
            )
            db.close()
            for log in logs:
                with st.expander(f"{log.timestamp} — État : {log.category}"):
                    st.markdown(f"- **Timestamp** : {log.timestamp}")
                    st.markdown(f"- **Catégorie prédite** : `{log.category}`")
                    st.markdown(f"- **Réponse générée** : {'✅ Oui' if log.response_generated else '❌ Non'}")

        st.subheader("📄 Journal global des étapes")
        for line in st.session_state.logs[-50:]:
            st.text(line)

    # --- Onglet 2 : Conversations ---
    with tab2:
        db = SessionLocal()
        threads = db.query(ConversationThread).all()

        st.subheader("📂 Conversations existantes")
        if not threads:
            st.info("Aucun fil de conversation n’a encore été créé.")
        else:
            df_t = pd.DataFrame([{
                "Thread ID":    t.id,
                "Client":       t.customer_email,
                "État courant": t.current_state,
                "MàJ":          t.updated_at,
                "Nb messages":  len(t.messages)
            } for t in threads])
            st.dataframe(df_t, use_container_width=True)

            sel = st.selectbox("Sélectionner un Thread", df_t["Thread ID"].tolist())
            if sel is not None:
                thread = db.get(ConversationThread, sel)
                st.markdown(f"## Fil de discussion du Thread {sel}")
                for msg in sorted(thread.messages, key=lambda m: m.received_at):
                    st.write(f"**{msg.received_at} — {msg.sender}**")
                    st.write(msg.body)
        db.close()

    # --- Onglet 3 : Rapports ---
    with tab3:
        db = SessionLocal()
        count_devis        = db.query(ConversationThread).filter_by(current_state='devis_envoyé').count()
        count_commandes    = db.query(ConversationThread).filter_by(current_state='commande_confirmée').count()
        count_factures     = db.query(ConversationThread).filter_by(current_state='facture_envoyée').count()
        count_reclamations = db.query(ConversationThread).filter_by(current_state='réclamation').count()
        count_ruptures     = db.query(EmailLog).filter(
                                EmailLog.category=='Commande',
                                EmailLog.response_generated==False
                             ).count()

        st.subheader("📊 Indicateurs clés")
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Devis générés", count_devis)
        c2.metric("Commandes confirmées", count_commandes)
        c3.metric("Factures émises", count_factures)
        c4.metric("Réclamations", count_reclamations)
        c5.metric("Ruptures de stock", count_ruptures)

        history = db.query(
            func.date(ConversationThread.created_at).label('date'),
            func.count().label('nb')
        ).group_by('date').order_by('date').all()
        hist_df = pd.DataFrame(history, columns=['Date','Nouveaux threads']).set_index('Date')
        st.subheader("📈 Évolution journalière des threads")
        st.bar_chart(hist_df)

        state_counts = db.query(
            ConversationThread.current_state,
            func.count().label('nombre')
        ).group_by(ConversationThread.current_state).all()
        df_states = pd.DataFrame(state_counts, columns=['État','Nombre'])
        st.subheader("📋 Répartition des threads par état")
        st.table(df_states)
        db.close()
