import streamlit as st
from datetime import datetime
from sqlalchemy.orm import Session

from database.models import ConversationThread, Message, EmailLog
from modules.conversation.workflow import ConversationWorkflow
from modules.integrations.erpnext_connector import (
    send_to_erpnext,
    generate_reply_body,
    extract_date_from_email,
    extract_order_reference,
    extract_items_from_email,
    get_customer_from_erp,
    extract_all_data
)
from modules.email_manager.email_utils import send_real_email_reply
from modules.email_manager.classifier import predict_email, train_or_load_model
from modules.ocr_module.ocr_processor import smart_extract_text_from_pdf

# Charger ou entraîner le modèle de classification
model, tokenizer, category_to_id = train_or_load_model()

# Mapping catégorie → état (en français)
CATEGORY_STATE_MAP = {
    'Devis':       'devis_envoyé',
    'Commande':    'commande_confirmée',
    'Facturation': 'facture_envoyée',
    'Livraison':   'livraison_programmée',
    'Réclamation': 'réclamation',
    'Autres':      'demande_information',
}

# Mots‑clés pour affiner l’intention
CONFIRMATION_KEYS = ['confirme', "j'achète", 'je confirme']
REFUS_KEYS        = ['trop cher', 'refus']
DELIVERY_KEYS     = ['livraison', 'expédié', 'reçu']


def process_new_email(parsed_email: dict, db: Session, user_id: int = None) -> dict:
    cust      = parsed_email.get('from', '')
    #text_full = f"{parsed_email.get('subject','')} {parsed_email.get('body','')}".lower()
    subject   = parsed_email.get('subject', '')
    body_text = parsed_email.get('body', '')
    text_full = f"{subject} {body_text}".lower()
    # Initialise le log
    if 'logs' not in st.session_state:
        st.session_state.logs = []
    st.session_state.logs.append(f"[1] ML init pour mail#{parsed_email['id']}")

    # 1) Classification initiale
    try:
        _, pred_cat = predict_email(text_full, model, tokenizer, category_to_id)
    except Exception:
        pred_cat = 'Autres'
    st.session_state.logs.append(f"    Catégorie : {pred_cat}")

    # 2) Création ou récupération du thread
    if pred_cat == 'Devis':
        thr = ConversationThread(customer_email=cust)
        db.add(thr); db.commit()
        st.session_state.logs.append(f"[2] Nouveau Thread#{thr.id} (devis)")
    else:
        thr = (db.query(ConversationThread)
                 .filter_by(customer_email=cust)
                 .order_by(ConversationThread.updated_at.desc())
                 .first())
        if not thr:
            thr = ConversationThread(customer_email=cust)
            db.add(thr); db.commit()
            st.session_state.logs.append(f"[2] Aucun thread existant, nouveau Thread#{thr.id}")
        else:
            st.session_state.logs.append(f"[2] Rattachement au Thread#{thr.id} (état : {thr.current_state})")

    # 3) Persistance du message
    msg = Message(
        thread_id   = thr.id,
        sender      = cust,
        recipient   = parsed_email.get('to','SYSTEM'),
        subject     = parsed_email.get('subject',''),
        body        = parsed_email.get('body',''),
        received_at = datetime.utcnow()
    )
    db.add(msg); db.commit()
    st.session_state.logs.append(f"[3] Message#{msg.id} enregistré")

    # 4) Classification finale + extraction
    st.session_state.logs.append("[4] ML finale et extraction")
    try:
        _, pred_cat2 = predict_email(text_full, model, tokenizer, category_to_id)
        cat = pred_cat2 if pred_cat2 in CATEGORY_STATE_MAP else 'Autres'
    except Exception:
        cat = 'Autres'
    st.session_state.logs.append(f"    Catégorie finale : {cat}")

    # Extraction structurée (OCR ou NLP)
    if any(att['filename'].lower().endswith('.pdf')
           for att in parsed_email.get('attachments', [])):
        st.session_state.logs.append("[4.a] OCR PDF")
        pdf = next(att for att in parsed_email['attachments']
                   if att['filename'].lower().endswith('.pdf'))
        try:
            sd = smart_extract_text_from_pdf(pdf['content'])
            st.session_state.logs.append("    📄 OCR terminé")
        except Exception as e:
            sd = {}
            st.session_state.logs.append(f"    ❌ OCR échoué : {e}")
    else:
        st.session_state.logs.append("[4] Extraction via extract_all_data")
        extraction = extract_all_data(body_text)
        sd = extraction["structured_data"]
        content_extracted = extraction["content"]
        st.session_state.logs.append(f"    ✅ Clés extraites : {list(sd.keys())}")
        
    # Si c'est une réclamation, on ouvre un nouveau thread ET on envoie directement à ERPNext
    if cat == 'Réclamation':
        st.session_state.logs.append("[4.b] Nouvel email de type Réclamation")

        # Création d'un thread dédié avec état initial 'réclamation'
        thr = ConversationThread(
            customer_email = cust,
            current_state  = 'réclamation'
        )
        db.add(thr)
        db.commit()
        st.session_state.logs.append(f"    ▶️ Thread#{thr.id} (réclamation)")

        # Préparation rapide des données pour ERPNext
        email_data = {
            'subject':       parsed_email.get('subject',''),
            'content':       content_extracted,
            'sender':        cust,
            'attachments':   parsed_email.get('attachments', []),
            'structured_data': sd,
            'thread_id':     thr.id,
            'thread_state':  thr.current_state
        }

        # Envoi à ERPNext
        st.session_state.logs.append("[8.d] Envoi réclamation à ERPNext")
        erp = send_to_erpnext(email_data, 'réclamation')
        if erp.get('error'):
            st.session_state.logs.append(f"    ❌ Erreur ERPNext réclamation : {erp['error']}")
        else:
            st.session_state.logs.append(f"    ✔️ Réclamation enregistrée sous {erp['doc_name']}")

        # Notification au client
        send_real_email_reply(
            to=cust,
            subject="Réclamation reçue",
            body="Nous avons bien reçu votre réclamation et l’avons transmise à notre service concerné. Vous serez recontacté sous peu."
        )
        st.session_state.logs.append("    📤 Accusé de réception envoyé au client")

        # On laisse le thread ouvert en 'réclamation' pour traitement ultérieur
        return {
            'thread_id': thr.id,
            'thread_state': thr.current_state
        }


    # Préparation de email_data
    email_data = {
        'subject': parsed_email.get('subject',''),
        'content': parsed_email.get('body',''),
        'sender':  cust,
        'attachments': parsed_email.get('attachments', []),
        'structured_data': sd,
        'thread_id': thr.id,
        'thread_state': thr.current_state
    }

    # 5) Détermine état suivant
    current = thr.current_state
    if current == 'devis_envoyé':
        if any(k in text_full for k in CONFIRMATION_KEYS): next_state = 'en_attente_confirmation'
        elif any(k in text_full for k in REFUS_KEYS): next_state = 'devis_refusé'
        else: next_state = None
    else:
        next_state = CATEGORY_STATE_MAP.get(cat)
    st.session_state.logs.append(f"[5] {current} → {next_state}")

    # 6) Transition
    wf = ConversationWorkflow(thr, db)
    if next_state and next_state != current:
        try:
            wf.advance(next_state, msg)
            db.commit()
            st.session_state.logs.append(f"    ✔️ État now {thr.current_state}")
        except ValueError:
            st.session_state.logs.append("    ⚠️ Transition invalide ignorée")
    else:
        st.session_state.logs.append("    ℹ️ Pas de changement d'état")

    # 7) Log inbound
    elog = EmailLog(
        user_id=user_id,
        thread_id=thr.id,
        sender=cust,
        recipient=parsed_email.get('to',''),
        subject=parsed_email.get('subject',''),
        category=thr.current_state,
        response_generated=False,
        timestamp=datetime.utcnow()
    )
    db.add(elog); db.commit()

    # 8) Scénarios
    # Devis
    if thr.current_state == 'devis_envoyé':
        st.session_state.logs.append("[8.a] Création Devis")
        erp = send_to_erpnext(email_data, 'devis')
        if erp.get('error'):
            st.session_state.logs.append(f"    ❌ {erp['error']}")
            return {'thread_id': thr.id, 'thread_state': thr.current_state, 'error': erp['error']}
        st.session_state.logs.append(f"    📄 Devis#{erp['doc_name']} généré")
        st.session_state.logs.append("    📤 Devis envoyé")
        send_real_email_reply(
            to=cust,
            subject=f"Votre devis #{erp['doc_name']}",
            body=generate_reply_body('devis', erp['doc_name']),
            attachments=[{'filename':f"Devis_{erp['doc_name']}.pdf", 'content':erp['pdf_bytes'],'mimetype':'application/pdf'}]
        )
        elog.response_generated=True; db.commit()
        return {'thread_id': thr.id, 'thread_state': thr.current_state}

    # Devis refusé
    if thr.current_state == 'devis_refusé':
        st.session_state.logs.append("[8.b] Devis refusé")
        send_real_email_reply(
            to=cust, subject="Devis refusé",
            body="Nous avons bien pris note de votre refus."
        )
        st.session_state.logs.append("    📤 Notification de refus envoyée")
        elog.response_generated=True; db.commit()
        return {'thread_id': thr.id, 'thread_state': thr.current_state}

    # Confirmation → SO + Facture + DN
    if thr.current_state == 'en_attente_confirmation':
        st.session_state.logs.append("[8.c] Confirmation reçue : génération SO + Facture")
        so = send_to_erpnext(email_data, 'commande')
        wf.advance('commande_confirmée', msg); db.commit()
        st.session_state.logs.append(f"    ✔️ État {thr.current_state}")

        inv = send_to_erpnext(email_data, 'facturation')
        wf.advance('facture_envoyée', msg); db.commit()
        st.session_state.logs.append(f"    ✔️ État {thr.current_state}")
        st.session_state.logs.append("    📤 SO+Facture envoyés")
        send_real_email_reply(
            to=cust,
            subject=f"Commande {so['doc_name']} & Facture {inv['doc_name']}",
            body=generate_reply_body('commande',so['doc_name'])+"\n\n"+generate_reply_body('facturation',inv['doc_name']),
            attachments=[
                {'filename':f"SO_{so['doc_name']}.pdf",'content':so['pdf_bytes'],'mimetype':'application/pdf'},
                {'filename':f"INV_{inv['doc_name']}.pdf",'content':inv['pdf_bytes'],'mimetype':'application/pdf'}
            ]
        )
        elog.response_generated=True; db.commit()

        # Création du bon de livraison
        dn = send_to_erpnext(email_data, 'livraison')
        wf.advance('livraison_programmée', msg); db.commit()
        send_real_email_reply(
            to         = cust,
            subject    = f"Bon de livraison #{dn['doc_name']}",
            body       = "Veuillez trouver ci-joint votre bon de livraison.",
            attachments=[{'filename': f"Livraison_{dn['doc_name']}.pdf",
                          'content': dn['pdf_bytes'], 'mimetype': 'application/pdf'}]
        )
        elog.response_generated = True; db.commit()
        st.session_state.logs.append(f"    📤 Réponse envoyée (EmailLog#{elog.id})")
        wf.advance('terminé', msg); db.commit()
        st.session_state.logs.append(f"[X] Thread#{thr.id} terminé")
        return {'thread_id': thr.id, 'thread_state': thr.current_state}





    # Fallback
    st.session_state.logs.append("[9] Fallback ERPNext")
    erp = send_to_erpnext(email_data, thr.current_state)
    if erp.get('error'):
        st.session_state.logs.append(f"    ❌ {erp['error']}")
    else:
        st.session_state.logs.append(f"    ✔️ ERPNext OK : {erp['endpoint']}#{erp['doc_name']}")
    wf.advance('terminé', msg); db.commit()
    st.session_state.logs.append(f"    ✔️ État {thr.current_state}")
    return {'thread_id': thr.id, 'thread_state': thr.current_state, **erp}