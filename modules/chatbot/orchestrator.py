import numpy as np
import streamlit as st
from sqlalchemy.orm import Session
import transformers
from database import SessionLocal
from modules.email_manager.email_utils import send_real_email_reply
from modules.memory.memory import store_memory, retrieve_context, embedder
from modules.integrations.erpnext_catalog import list_items, get_item_details
from modules.integrations.erpnext_connector import (
    extract_all_data,
    send_to_erpnext,
    check_stock_availability
)
from modules.llm_engine.hf_llm import MODEL, TOKENIZER
from modules.email_manager.classifier import predict_email, train_or_load_model
from database.models import (
    MemoryEntry,
    EmailLog,
    ConversationThread,
    ConversationStateHistory,
    Message
)
from datetime import datetime
from modules.ocr_module.ocr_processor import smart_extract_text_from_pdf

from transitions import Machine

# --------------------------------------------------------
# 1. États et transitions du workflow (déjà définis dans workflow.py)
# --------------------------------------------------------

STATES = [
    'nouvelle_demande',
    'devis_envoyé',
    'en_attente_confirmation',
    'commande_confirmée',
    'facture_envoyée',
    'livraison_programmée',
    'réclamation',
    'devis_refusé',
    'commande_annulée',
    'paiement_partiel',
    'réclamation_livraison',
    'réclamation_produit',
    'demande_information',
    'terminé'
]

TRANSITIONS = [
    { 'trigger': 'to_devis_envoyé',            'source': 'nouvelle_demande',                  'dest': 'devis_envoyé' },
    { 'trigger': 'to_en_attente_confirmation', 'source': 'devis_envoyé',                       'dest': 'en_attente_confirmation' },
    { 'trigger': 'to_devis_refusé',            'source': ['en_attente_confirmation', 'devis_envoyé'], 'dest': 'devis_refusé' },
    { 'trigger': 'to_commande_confirmée',      'source': ['en_attente_confirmation', 'devis_envoyé'],         'dest': 'commande_confirmée' },
    { 'trigger': 'to_facture_envoyée',         'source': 'commande_confirmée',                'dest': 'facture_envoyée' },
    { 'trigger': 'to_paiement_partiel',        'source': 'facture_envoyée',                   'dest': 'paiement_partiel' },
    { 'trigger': 'to_livraison_programmée',    'source': ['facture_envoyée','commande_confirmée'], 'dest': 'livraison_programmée' },
    { 'trigger':'to_réclamation',              'source':['commande_confirmée','facture_envoyée'],   'dest':'réclamation' },
    { 'trigger':'to_réclamation_livraison',    'source':['commande_confirmée','livraison_programmée','facture_envoyée'],'dest':'réclamation_livraison' },
    { 'trigger':'to_réclamation_produit',      'source':'réclamation',                            'dest':'réclamation_produit' },
    { 'trigger': 'to_demande_information',     'source': '*',                                     'dest': 'demande_information' },
    { 'trigger': 'to_devis_envoyé',            'source': 'demande_information',                   'dest': 'devis_envoyé' },
    { 'trigger': 'to_commande_annulée',        'source': ['commande_confirmée','facture_envoyée'], 'dest': 'commande_annulée' },
    { 'trigger': 'to_terminé',                 'source': ['devis_refusé','commande_annulée','paiement_partiel','livraison_programmée','facture_envoyée','demande_information'], 'dest': 'terminé' }
]


class ConversationWorkflow:
    def __init__(self, thread: ConversationThread, session: Session):
        """
        Initialise la machine à états pour le fil de discussion donné.
        Le paramètre `model_attribute='current_state'` lie l’état du thread
        à `thread.current_state` pour la mise à jour automatique.
        """
        self.thread  = thread
        self.session = session

        self.machine = Machine(
            model=self,
            states=STATES,
            transitions=TRANSITIONS,
            initial=thread.current_state or 'nouvelle_demande',
            model_attribute='current_state'
        )

    def advance(self, new_state: str, message: Message):
        """
        Exécute la transition vers `new_state` si elle est valide, puis :
         1. Met à jour thread.current_state et thread.updated_at.
         2. Crée une entrée ConversationStateHistory(thread_id, state, message_id).
         3. Commit la session.
        """
        trigger = f"to_{new_state}"
        if not hasattr(self, trigger):
            raise ValueError(f"Transition invalide : {self.thread.current_state} → {new_state}")  # :contentReference[oaicite:7]{index=7}

        # On appelle la méthode de transition (déjà validée par `hasattr`)
        getattr(self, trigger)()

        # Mise à jour du thread
        self.thread.current_state = self.current_state
        self.thread.updated_at   = datetime.utcnow()
        self.session.add(self.thread)

        # Historique de la transition
        history = ConversationStateHistory(
            thread_id=  self.thread.id,
            state=      new_state,
            message_id= message.id
        )
        self.session.add(history)
        self.session.commit()  # :contentReference[oaicite:8]{index=8}


# --------------------------------------------------------
# 2. Chargement du modèle de classification et mapping
# --------------------------------------------------------

model, tokenizer_cls, category_to_id = train_or_load_model()  # 

CATEGORY_STATE_MAP = {
    'Devis':       'devis_envoyé',
    'Commande':    'commande_confirmée',
    'Facturation': 'facture_envoyée',
    'Livraison':   'livraison_programmée',
    'Réclamation': 'réclamation',
    'Autres':      'demande_information',
    'Clôture':     'terminé',
}


# Mots‑clés pour détection des scénarios
CLOSURE_KEYWORDS    = ['merci', 'cordialement', 'bonne journée', 'au revoir']
CATALOGUE_KEYWORDS  = ['catalogue', 'liste des produits']
COMPARISON_KEYWORDS = ['comparer', 'vs']

KEYWORD_SCENARIOS = {
    'Clôture': CLOSURE_KEYWORDS,
    'Catalogue': CATALOGUE_KEYWORDS,
    'Comparaison': COMPARISON_KEYWORDS
}


def llm_response(
    prompt: str,
    max_tokens: int = 100,
    model=MODEL,
    tokenizer=TOKENIZER,
    no_repeat_ngram_size: int = 2,
    repetition_penalty: float = 1.2,
    temperature: float = 0.7,
    top_p: float = 0.9,
    eos_token_id=None,
    stop_sequences: list[str] | None = None
) -> str:
    """
    Génère une réponse textuelle à partir du prompt donné, en utilisant le LLM Hugging Face.
    """
    inputs = tokenizer(prompt, return_tensors="pt")
    inputs = {k: v.to(model.device) for k, v in inputs.items()}
    eos_token_id = eos_token_id or model.config.eos_token_id
    output = model.generate(
        **inputs,
        max_new_tokens=max_tokens,
        no_repeat_ngram_size=no_repeat_ngram_size,
        repetition_penalty=repetition_penalty,
        temperature=temperature,
        top_p=top_p,
        eos_token_id=eos_token_id,
        pad_token_id=eos_token_id,
    )
    text = tokenizer.decode(output[0], skip_special_tokens=True)
    if stop_sequences:
        for seq in stop_sequences:
            if seq in text:
                text = text.split(seq)[0].strip()
                break
    return text  # 


def generate_llm_reply(prompt: str, stop_sequences: list[str] | None = None) -> str:
    """
    Wrapper simple autour de llm_response pour faciliter les appels.
    """
    return llm_response(prompt, stop_sequences=stop_sequences)


def detect_keyword_scenario(text: str) -> list[str]:
    """
    Renvoie la liste des scénarios (Clôture, Catalogue, Comparaison)
    détectés dans `text`, triés par nombre d’occurrences (décroissant).
    """
    scores: dict[str, int] = {}
    for scen, keys in KEYWORD_SCENARIOS.items():
        count = sum(text.count(k) for k in keys)
        if count:
            scores[scen] = count  # 
    return sorted(scores.keys(), key=lambda s: -scores[s])


def get_or_create_thread(db: Session, customer_email: str) -> ConversationThread:
    """
    Renvoie un ConversationThread existant non terminé pour ce client,
    ou crée un nouveau thread si aucun n’est disponible.
    """
    thr = (
        db.query(ConversationThread)
        .filter_by(customer_email=customer_email)
        .order_by(ConversationThread.updated_at.desc())
        .first()
    )
    if thr and thr.current_state not in ['terminé', 'facture_envoyée']:
        return thr  # 

    new_thr = ConversationThread(customer_email=customer_email, current_state='nouvelle_demande')
    db.add(new_thr)
    db.commit()
    return new_thr  # :contentReference[oaicite:13]{index=13}


def safe_advance(workflow: ConversationWorkflow, new_state: str, message: Message):
    """
    Avance vers new_state uniquement si l'état courant est différent de new_state.
    Cela évite la MachineError lorsque la même transition est invoquée deux fois.
    """
    if workflow.current_state != new_state:  # :contentReference[oaicite:14]{index=14}
        workflow.advance(new_state, message)


def handle_stock_and_generate_reply(
    email_data: dict,
    sd_items: list[dict],
    current_state: str,
    operations: list[tuple[str, str]],
    workflow: ConversationWorkflow,
    message: Message
) -> tuple[list[str], list[dict]]:
    """
    Vérifie la disponibilité en stock pour `sd_items`. 
    - Si rupture, renvoie un message LLM, sans changer l’état.  
    - Sinon, exécute successivement les opérations ERP (devis, commande, facturation, livraison). 
      À chaque opération, on appelle `safe_advance(workflow, "<nouvel_état>", message)` 
      pour tracer la transition, uniquement si l’état est différent.
    Renvoie la liste des parties de réponse (`reply_parts`) et la liste des `attachments`.
    """
    reply_parts: list[str] = []
    attachments: list[dict] = []

    issues, detail = check_stock_availability(sd_items)  # :contentReference[oaicite:15]{index=15}
    if issues:
        # Rupture de stock → on ne change PAS l’état, on renvoie un seul message LLM
        text = f"Stock insuffisant: {detail}."
        reply_parts.append(generate_llm_reply(text, stop_sequences=["."]))  # :contentReference[oaicite:16]{index=16}
        return reply_parts, attachments

    # Stock OK : on enchaîne les opérations ERP et transitions
    for op_code, prompt_tpl in operations:
        erp = send_to_erpnext(email_data, op_code)  # 

        new_state = CATEGORY_STATE_MAP[op_code.capitalize()]
        safe_advance(workflow, new_state, message)  # :contentReference[oaicite:18]{index=18}

        # Génération de la partie de réponse associée
        reply_parts.append(generate_llm_reply(
            prompt_tpl.format(doc_name=erp['doc_name']),
            stop_sequences=["."]
        ))
        # Ajout du PDF en pièce jointe
        attachments.append({
            'filename': f"{op_code.capitalize()}_{erp['doc_name']}.pdf",
            'content': erp['pdf_bytes'],
            'mimetype': 'application/pdf'
        })  # 

    return reply_parts, attachments


def process_new_email(parsed_email: dict, db: Session, user_id=None) -> dict:
    """
    Orchestrator principal pour traiter un nouvel e‑mail. 
    1. Classification LLM.  
    2. Récupération/création du thread (`get_or_create_thread`).  
    3. Instanciation de `ConversationWorkflow`.  
    4. Enregistrement du message dans `Message`.  
    5. Extraction (OCR ou parsing).  
    6. Stockage éventuel en mémoire.  
    7. Création de l’EmailLog.  
    8. Détection et traitement de tous les scénarios par mots‑clés (Clôture, Catalogue, Comparaison).  
    9. Sinon, traitement selon la catégorie LLM (Devis, Commande, Réclamation, Fallback).  
    10. Mise à jour des états du thread et de l’EmailLog.  
    11. Envoi de la réponse.
    """
    # Initialisation logs Streamlit
    if 'logs' not in st.session_state:
        st.session_state.logs = []

    def log(msg: str):
        ts = datetime.utcnow().isoformat()
        st.session_state.logs.append(f"[{ts}] {msg}")  # 

    log(f"Début traitement email #{parsed_email.get('id', '?')}")

    # --- 1) Données brutes et classification LLM ---
    subject = parsed_email.get('subject', '')
    body    = parsed_email.get('body', '')
    cust    = parsed_email.get('from', '')
    text    = f"{subject} {body}".lower()

    try:
        _, pred_cat = predict_email(text, model, tokenizer_cls, category_to_id)
        log(f"Catégorie prédite : {pred_cat}")  # 
    except Exception as e:
        pred_cat = 'Autres'
        log(f"Erreur classification, fallback Autres: {e}")  # :contentReference[oaicite:22]{index=22}

    # --- 2) Récupérer ou créer le thread pour ce client ---
    thr = get_or_create_thread(db, parsed_email.get('from', ''))
    if thr.current_state is None:
            thr.current_state = 'nouvelle_demande'
            db.add(thr); db.commit()
            st.session_state.logs.append(f"Nouveau thread #{thr.id}")
    else:
            st.session_state.logs.append(f"Rattachement thread #{thr.id} (état {thr.current_state})")
    # --- 3) Instanciation de la machine à états pour le thread ---
    workflow = ConversationWorkflow(thr, db)  # :contentReference[oaicite:25]{index=25}

    # --- 4) Persistance du message reçu ---
    try:
        msg = Message(
            thread_id=thr.id,
            sender=cust,
            recipient=parsed_email.get('to', ''),
            subject=subject,
            body=body,
            received_at=datetime.utcnow()
        )
        db.add(msg)
        db.commit()
        log(f"Message #{msg.id} enregistré")  # 
    except Exception as e:
        log(f"Erreur enregistrement message: {e}")
        raise

    # --- 5) Extraction (OCR PDF ou parsing) ---
    ext: dict = {}
    sd: dict  = {}
    if any(att['filename'].lower().endswith('.pdf')
           for att in parsed_email.get('attachments', [])):
        log("4.a – OCR PDF")
        try:
            pdf = next(att for att in parsed_email['attachments']
                       if att['filename'].lower().endswith('.pdf'))
            sd = smart_extract_text_from_pdf(pdf['content'])  # 
            log("📄 OCR terminé")
        except Exception as e:
            sd = {}
            log(f"❌ OCR échoué : {e}")
    else:
        log("4 – Extraction via extract_all_data")
        try:
            ext = extract_all_data(body)  # 
            sd = ext.get("structured_data", {})
            log(f"✅ Clés extraites : {list(sd.keys())}")
        except Exception as e:
            sd = {}
            log(f"❌ Extraction échouée : {e}")

    # --- 6) Stockage en mémoire (optionnel) ---
    try:
        content = ext.get('content','').strip()
        if content:
            store_memory(db, thr.id, content, 'user_msg')
            st.session_state.logs.append("📚 Mémoire stockée")
    except Exception as e:
        st.session_state.logs.append(f"❌ Échec stockage mémoire : {e}")

    # --- 7) Création de l’EmailLog ---
    try:
        email_log = EmailLog(
            user_id=user_id,
            thread_id=thr.id,
            sender=cust,
            recipient=parsed_email.get('to', ''),
            subject=subject,
            category=thr.current_state,
            response_generated=False,
            timestamp=datetime.utcnow()
        )
        db.add(email_log)
        db.commit()
        log(f"EmailLog #{email_log.id} créé")  # :contentReference[oaicite:30]{index=30}
    except Exception as e:
        log(f"Erreur création EmailLog: {e}")
        raise

    # --- 8) Préparation de email_data pour appels ERP ---
    email_data = {
        'subject': subject,
        'content': body,
        'sender': cust,
        'attachments': parsed_email.get('attachments', []),
        'structured_data': sd,
        'thread_id': thr.id,
        'thread_state': thr.current_state
    }

    # --- 9) Détection et traitement des scénarios par mots‑clés (boucle complète) ---
    key_scenarios = detect_keyword_scenario(text)  # 

    reply_parts: list[str] = []
    attachments: list[dict] = []

    if key_scenarios:
        for scen in key_scenarios:
            # a) Clôture → terminer immédiatement
            if scen == 'Clôture':
                log("Scenario Clôture")
                safe_advance(workflow, 'terminé', msg)  # :contentReference[oaicite:32]{index=32}
                reply_parts.append(generate_llm_reply(
                    "Le client clôture la conversation, réponse chaleureuse.",
                    stop_sequences=["cordialement", "au revoir"]
                ))

            # b) Catalogue → envoie catalogue puis passe en demande_information
            elif scen == 'Catalogue':
                log("Scenario Catalogue")
                try:
                    items = list_items(limit=50, fields=['item_code', 'item_name', 'standard_rate'])  # 
                    safe_advance(workflow, 'demande_information', msg)  # 
                    reply_parts.append(generate_llm_reply(
                        f"Voici notre catalogue ({len(items)} articles) en pièce jointe.",
                        stop_sequences=["."]
                    ))
                except Exception as e:
                    log(f"Erreur listing catalogue: {e}")

            # c) Comparaison → envoie comparaison puis passe en demande_information
            elif scen == 'Comparaison' and sd.get('items', []):
                log("Scenario Comparaison")
                try:
                    codes = [it['item_code'] for it in sd['items']][:2]
                    details = [get_item_details(c, fields=['item_code','item_name','standard_rate']) for c in codes]  # 
                    safe_advance(workflow, 'demande_information', msg)  # 
                    reply_parts.append(generate_llm_reply(
                        f"Comparaison : {details}.",
                        stop_sequences=["."]
                    ))
                except Exception as e:
                    log(f"Erreur comparaison items: {e}")

    # --- 10) Sinon, traitement selon la classification LLM ---
    elif pred_cat == 'Devis':
        st.session_state.logs.append("Scenario Devis")
        issues, detail = check_stock_availability(sd.get('items', []))
        if issues:
            st.session_state.logs.append(f"❌ Rupture de stock : {detail}")
            reply_parts.append(f"Stock insuffisant : {detail}.")
        else:
            erp = send_to_erpnext(email_data, 'devis')
            safe_advance(workflow, 'devis_envoyé', msg)
            # Appliquer immédiatement l’étape 'en_attente_confirmation' après l’envoi du devis
            safe_advance(workflow, 'en_attente_confirmation', msg)
            reply_parts.append(f"Votre devis #{erp['doc_name']} est prêt ; vous le trouverez en pièce jointe.")
            attachments.append({
                'filename': f"Devis_{erp['doc_name']}.pdf",
                'content': erp['pdf_bytes'],
                'mimetype': 'application/pdf'
            })

    elif pred_cat == 'Commande':
        st.session_state.logs.append("🔍 Entrée dans le bloc Scenario Commande")

        # 1. Transition en en_attente_confirmation si nécessaire
        st.session_state.logs.append(f"📌 workflow.current_state avant confirm = {workflow.current_state}")
        if workflow.current_state == 'devis_envoyé':
            st.session_state.logs.append("➡️ Passage en en_attente_confirmation")
            safe_advance(workflow, 'en_attente_confirmation', msg)
            thr.current_state   = workflow.current_state
            thr.updated_at      = datetime.utcnow()
            db.add(thr); db.commit()
            st.session_state.logs.append(f"✅ Nouveau état = {workflow.current_state}")

        # 2. Vérification du stock
        issues, detail = check_stock_availability(sd.get('items', []))
        st.session_state.logs.append(f"🔍 Résultat check_stock : issues={issues}, detail={detail}")
        if issues:
            st.session_state.logs.append("❌ Rupture de stock, envoi message de rupture.")
            reply_parts.append(f"Stock insuffisant pour la commande : {detail}.")
        else:
            # 3. Création de la Sales Order
            try:
                so = send_to_erpnext(email_data, 'commande')
                st.session_state.logs.append(f"📦 ERP Sales Order renvoyé : keys = {list(so.keys())}")
            except Exception as e:
                st.session_state.logs.append(f"❌ Erreur appel ERP commande : {e}")
                safe_advance(workflow, 'demande_information', msg)
                thr.current_state   = workflow.current_state
                thr.updated_at      = datetime.utcnow()
                db.add(thr); db.commit()
                reply_parts.append("Une erreur est survenue lors de la création de la commande. Veuillez réessayer.")
                so = None

            if so:
                # 4. Transition en commande_confirmée
                st.session_state.logs.append(
                    f"➡️ Passage en commande_confirmée (depuis {workflow.current_state})"
                )
                safe_advance(workflow, 'commande_confirmée', msg)
                thr.current_state   = workflow.current_state
                thr.updated_at      = datetime.utcnow()
                db.add(thr); db.commit()
                st.session_state.logs.append(f"✅ État après commande_confirmée = {workflow.current_state}")

                # 5. Création de la Sales Invoice
                try:
                    inv = send_to_erpnext(email_data, 'facturation')
                    st.session_state.logs.append(f"💰 ERP Sales Invoice renvoyé : keys = {list(inv.keys())}")
                except Exception as e:
                    st.session_state.logs.append(f"❌ Erreur appel ERP facturation : {e}")
                    inv = None

                if inv:
                    # Transition en facture_envoyée
                    safe_advance(workflow, 'facture_envoyée', msg)
                    thr.current_state   = workflow.current_state
                    thr.updated_at      = datetime.utcnow()
                    db.add(thr); db.commit()
                    st.session_state.logs.append(f"✅ État après facture_envoyée = {workflow.current_state}")

                    # 6. Envoi du premier e‑mail : COMMANDE + FACTURE
                    st.session_state.logs.append("    📤 Envoi de l’e‑mail SO + Facture")
                    try:
                        greeting = "Bonjour,\n\n"
                        section_so = (
                            f"--- COMMANDE #{so['doc_name']} ---\n"
                            "Votre commande a été enregistrée avec succès.\n"
                            "Vous trouverez ci‑joint le PDF de votre commande.\n\n"
                        )
                        section_inv = (
                            f"--- FACTURE #{inv['doc_name']} ---\n"
                            "Votre facture est disponible.\n"
                            "Vous trouverez ci‑joint le PDF de votre facture.\n\n"
                        )
                        footer = "Merci pour votre confiance.\nCordialement."
                        combined_subject = (
                            f"Commande {so['doc_name']} confirmée et Facture {inv['doc_name']} générée"
                        )
                        combined_body = greeting + section_so + section_inv + footer

                        send_real_email_reply(
                            to=thr.customer_email,
                            subject=combined_subject,
                            body=combined_body,
                            attachments=[
                                {
                                    'filename': f"SO_{so['doc_name']}.pdf",
                                    'content':  so['pdf_bytes'],
                                    'mimetype': 'application/pdf'
                                },
                                {
                                    'filename': f"INV_{inv['doc_name']}.pdf",
                                    'content':  inv['pdf_bytes'],
                                    'mimetype': 'application/pdf'
                                }
                            ]
                        )
                        st.session_state.logs.append("    ✅ E‑mail SO+Facture envoyé")
                    except Exception as e:
                        st.session_state.logs.append(f"    ❌ Erreur send_real_email_reply SO+Facture : {e}")

                    # Mise à jour de l’EmailLog existant
                    email_log.response_generated = True
                    email_log.category           = thr.current_state
                    db.add(email_log); db.commit()

                    # 7. Création de la Delivery Note
                    st.session_state.logs.append("🔍 Tentative d’appel ERP pour la livraison")
                    try:
                        dn = send_to_erpnext(email_data, 'livraison')
                        st.session_state.logs.append(f"🚚 ERP Delivery Note renvoyé : keys = {list(dn.keys())}")
                    except Exception as e:
                        st.session_state.logs.append(f"❌ Erreur appel ERP livraison : {e}")
                        dn = None

                    if dn:
                        # Transition en livraison_programmée
                        safe_advance(workflow, 'livraison_programmée', msg)
                        thr.current_state   = workflow.current_state
                        thr.updated_at      = datetime.utcnow()
                        db.add(thr); db.commit()
                        st.session_state.logs.append(f"✅ État après livraison_programmée = {workflow.current_state}")

                        # 8. Envoi du second e‑mail : BON DE LIVRAISON
                        st.session_state.logs.append("    📤 Envoi de l’e‑mail Livraison")
                        try:
                            subject_dn = f"Bon de livraison #{dn['doc_name']}"
                            body_dn = (
                                "Bonjour,\n\n"
                                "Votre bon de livraison est prêt.\n"
                                "Vous trouverez ci‑joint le PDF de votre bon de livraison.\n\n"
                                "Merci pour votre commande.\nCordialement."
                            )

                            send_real_email_reply(
                                to=thr.customer_email,
                                subject=subject_dn,
                                body=body_dn,
                                attachments=[
                                    {
                                        'filename': f"Livraison_{dn['doc_name']}.pdf",
                                        'content':  dn['pdf_bytes'],
                                        'mimetype': 'application/pdf'
                                    }
                                ]
                            )
                            st.session_state.logs.append("    ✅ E‑mail Livraison envoyé")
                        except Exception as e:
                            st.session_state.logs.append(f"    ❌ Erreur send_real_email_reply Livraison : {e}")

                else:
                    # Si la facture n’a pas pu être générée, passe en demande_information
                    safe_advance(workflow, 'demande_information', msg)
                    thr.current_state   = workflow.current_state
                    thr.updated_at      = datetime.utcnow()
                    db.add(thr); db.commit()
                    reply_parts.append("La facture n’a pas pu être générée. Nous reviendrons vers vous rapidement.")
            else:
                # Si la commande n’a pas pu être créée, on laisse le message d’erreur précédent
                pass

    # Suite du code (fallback LLM ou clôture)…


    # --- f) Cas Réclamation ---
    elif pred_cat == 'Réclamation':

        # Création d'un thread dédié avec état initial 'réclamation'
        thr = ConversationThread(
            customer_email = cust,
            current_state  = 'réclamation'
        )
        db.add(thr)
        db.commit()
        st.session_state.logs.append(f"    ▶️ Thread#{thr.id} (réclamation)")
        st.session_state.logs.append("Scenario Réclamation")
        try:
            erp = send_to_erpnext(email_data, 'réclamation')
            safe_advance(workflow, 'réclamation', msg)
            reply_parts.append(f"Réclamation #{erp['doc_name']} enregistrée. Nous revenons vers vous sous 48 h.")
        except Exception as e:
            st.session_state.logs.append(f"❌ Erreur création réclamation : {e}")
            safe_advance(workflow, 'demande_information', msg)
            reply_parts.append("Nous avons rencontré un problème en enregistrant votre réclamation. Nous reviendrons sous 48 h.")

    # --- g) Cas « Je n’ai pas reçu les PDF » (hors scénario classique) ---
    elif "pdf" in text and "pas reçu" in text:
        st.session_state.logs.append("Scenario PDF manquant détecté")
        # Rechercher le dernier devis pour ce thread
        db2 = SessionLocal()
        last_devis = (
            db2.query(EmailLog)
               .filter(EmailLog.thread_id == thr.id, EmailLog.category == 'devis_envoyé')
               .order_by(EmailLog.timestamp.desc())
               .first()
        )
        db2.close()
        # Si on a un devis antérieur, le ré-attacher
        if last_devis:
            # Suppose qu’on stocke le nom du devis en mémoire ou en log
            devis_id = last_devis.subject.split('#')[-1]  # simplification
            # On simule la récupération des bytes du devis depuis ERP ou base
            erp_recu = send_to_erpnext(email_data, 'devis')  # ou fetch_devis_pdf(devis_id)
            safe_advance(workflow, 'demande_information', msg)
            reply_parts.append(
                "Je suis désolé que vous n'ayez pas reçu les PDF. "
                f"Je vous renvoie immédiatement le devis #{devis_id} en pièce jointe."
            )
            attachments.append({
                'filename': f"Devis_{devis_id}.pdf",
                'content': erp_recu['pdf_bytes'],
                'mimetype': 'application/pdf'
            })
        else:
            safe_advance(workflow, 'demande_information', msg)
            reply_parts.append(
                "Je n’ai pas retrouvé de devis précédent pour ce thread. "
                "Pourriez-vous préciser le numéro de devis ou l’objet de votre demande ?"
            )

    # --- h) Fallback LLM pour tout le reste ---
    else:
        st.session_state.logs.append("Scenario Fallback LLM")

        # --- 1. Construire l'historique complet du thread ---
        db2 = SessionLocal()
        messages_f = (
            db2.query(Message)
            .filter_by(thread_id=thr.id)
            .order_by(Message.received_at)
            .all()
        )
        history_text = ""
        for m2 in messages_f:
            role = "Client" if m2.sender == thr.customer_email else "Bot"
            history_text += f"{role} ({m2.received_at}): {m2.body}\n"
        db2.close()

        # --- 2. Obtenir l'embedding de l'historique via votre embedder ---
        try:
            vec_history = embedder.encode(history_text)  # renvoie un tableau numpy
        except Exception as e:
            dim = embedder.get_sentence_embedding_dimension()
            st.session_state.logs.append(f"❌ Erreur encodeur : {e}, dimension utilisée : {dim}")
            vec_history = np.zeros((dim,), dtype='float32')

        # --- 3. Récupérer le contexte pertinent avec FAISS (retrieve_context) ---
        try:
            memory_ids = retrieve_context(vec_history, top_k=5)
            history_mem = "\n".join(f"- Mémoire #{i}" for i in memory_ids)
        except Exception as e:
            st.session_state.logs.append(f"❌ Erreur retrieve_context : {e}")
            history_mem = ""

        # --- 4. Construire le prompt pour le LLM en incluant l'historique et le contexte mémoire ---
        prompt = (
            f"Historique de la conversation :\n{history_text}\n\n"
            f"Informations mémoires pertinentes :\n{history_mem}\n\n"
            f"Le client a dit : '{body}'.\n"
            "Réponds en français, poliment, en prenant en compte l’historique. "
            "Si tu ne peux pas répondre directement, propose de redemander des précisions."
        )

        # --- 5. Appeler le LLM et ajouter la réponse ---
        reply = llm_response(prompt, stop_sequences=["Merci", "Cordialement"])
        reply_parts.append(reply)


    # 9) Mise à jour finale du thread dans la base
    thr.current_state = workflow.current_state
    thr.updated_at   = datetime.utcnow()
    db.add(thr); db.commit()
    st.session_state.logs.append(f"Thread #{thr.id} mis à jour (état : {thr.current_state})")

    # 10) Mise à jour de l'EmailLog
    email_log.response_generated = True
    email_log.category = thr.current_state
    db.add(email_log); db.commit()
    st.session_state.logs.append(f"EmailLog #{email_log.id} mis à jour")

    # 11) Envoi de l’e-mail de réponse
    if reply_parts:
        full = "\n\n".join(reply_parts)
        try:
            send_real_email_reply(
                to=thr.customer_email,
                subject="Réponse à votre message",
                body=full,
                attachments=attachments or None
            )
            st.session_state.logs.append("✅ E-mail de réponse envoyé")
        except Exception as e:
            st.session_state.logs.append(f"❌ Échec envoi e‑mail : {e}")

    return {'thread_id': thr.id, 'thread_state': thr.current_state}