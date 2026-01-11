import os
import traceback
from logging import getLogger
from datetime import datetime
from uuid import uuid4
import yaml

# Modules du pipeline
from modules.ocr_module.ocr_processor import smart_extract_text_from_pdf
from modules.email_manager.classifier import classify_email
from modules.data_mining.data_extraction import extract_data
from modules.rules_engine.rules_engine import apply_rules
from modules.workflow_executor.execute_workflow import execute_workflow
from modules.email_manager.crm_integration import send_data_to_crm
from modules.email_manager.responder import generate_response, generate_pdf
from ...websocket.server import notify_user

# DB
from database.db_session import get_session
from database.models import RPALog, WorkflowExecution

logger = getLogger(__name__)

class EmailSession:
    def __init__(self):
        self.mail = None

    def connect(self, email_account: str, email_password: str, imap_server: str):
        if self.mail is None:
            from modules.email_manager.email_utils import connect_to_mailbox
            try:
                self.mail = connect_to_mailbox(email_account, email_password, imap_server)
                logger.info(f"📧 Connexion à la boîte mail réussie pour {email_account}")
            except Exception as e:
                logger.error(f"💥 Erreur de connexion à la boîte mail : {str(e)}")
                raise RuntimeError("Erreur lors de la connexion à la boîte mail")
        return self.mail

def log_to_db(user_id, step, status, message, execution_id=None):
    session = get_session()
    log = RPALog(
        user_id=user_id,
        step=step,
        status=status,
        message=message,
        timestamp=datetime.utcnow(),
        execution_id=execution_id
    )
    session.add(log)
    session.commit()

def run_pipeline_from_file(file=None, user_id=None, raw_text=None, email_account=None, email_password=None, imap_server=None):
    execution_id = str(uuid4())
    result = {}

    try:
        logger.info("📥 Pipeline démarré")
        log_to_db(user_id, "start", "running", "Début du pipeline", execution_id)

        email_session = EmailSession()
        mail = email_session.connect(email_account, email_password, imap_server)

        # OCR ou texte brut
        if raw_text:
            text = raw_text
            logger.info("✅ Texte brut reçu (pas d'OCR)")
        elif file:
            logger.info("🧾 Étape 1 : OCR")
            text = smart_extract_text_from_pdf(file)
            logger.info("✅ OCR terminé")
            log_to_db(user_id, "ocr", "success", "OCR terminé", execution_id)
        else:
            raise ValueError("Aucun texte ou fichier fourni")

        # Classification
        logger.info("📚 Étape 2 : Classification")
        category = classify_email(text)
        logger.info(f"✅ Classé comme : {category}")
        log_to_db(user_id, "classification", "success", f"Catégorie : {category}", execution_id)

        # Extraction des entités
        logger.info("🔍 Étape 3 : Extraction")
        entities = extract_data(source_text=text)
        log_to_db(user_id, "extraction", "success", "Extraction des entités réussie", execution_id)

        # Règles métier
        logger.info("📐 Étape 4 : Règles métiers")
        rule_result = apply_rules(text, category)
        if not rule_result or not rule_result.workflow_path:
            logger.error("❌ Aucune règle trouvée")
            log_to_db(user_id, "rules", "failure", "Aucune règle trouvée", execution_id)
            return {"error": "Aucune règle applicable"}
        log_to_db(user_id, "rules", "success", "Règle trouvée", execution_id)

        # Exécution du workflow
        logger.info("⚙️ Étape 5 : Workflow")
        try:
            with open(rule_result.workflow_path, "r", encoding="utf-8") as f:
                workflow_data = yaml.safe_load(f)
            workflow_result = execute_workflow(workflow_data)
            logger.info(f"🏁 Résultat du workflow : {workflow_result}")
            log_to_db(user_id, "execution", "success" if workflow_result else "error", f"Exécution du workflow : {workflow_result}", execution_id)
        except Exception as e:
            logger.error(f"❌ Erreur d'exécution du workflow : {e}")
            log_to_db(user_id, "execution", "error", f"Erreur de lecture ou d'exécution : {e}", execution_id)
            return {"error": f"Erreur lors du chargement ou de l'exécution du workflow : {e}"}

        # CRM
        logger.info("📤 Étape 6 : CRM")
        crm_status = send_data_to_crm(entities)
        logger.info(f"📡 CRM : {crm_status}")
        log_to_db(user_id, "crm", "success", f"CRM status : {crm_status}", execution_id)

        # PDF de réponse
        logger.info("🧾 Étape 7 : PDF de réponse")
        generated_response = generate_response(text, category)
        pdf_path = generate_pdf(category, generated_response, sender="rpa_system@entreprise.com")
        logger.info(f"📎 PDF généré : {os.path.basename(pdf_path)}")
        log_to_db(user_id, "pdf", "success", f"PDF généré : {pdf_path}", execution_id)

        logger.info("🏁 Pipeline terminé")
        log_to_db(user_id, "end", "success", "Pipeline terminé", execution_id)

        result = {
            "category": category,
            "entities": entities,
            "workflow_result": workflow_result,
            "crm_status": crm_status,
            "pdf_path": pdf_path,
            "execution_id": execution_id
        }

    except Exception as e:
        err_msg = f"💥 Erreur : {str(e)}"
        logger.error(err_msg)
        traceback.print_exc()
        log_to_db(user_id, "error", "failure", err_msg, execution_id)
        result = {"error": str(e), "execution_id": execution_id}

    return result
