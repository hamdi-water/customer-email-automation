import os
import re
from datetime import datetime
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from dotenv import load_dotenv

from modules.email_manager.email_utils import fetch_unread_emails
from modules.email_manager.classifier import classify_email
from database.models import EmailLog, RuleEngineLog, RPALog
from modules.ocr_module.ocr_processor import smart_extract_text_from_pdf

# Charger les variables d'environnement
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# Connexion à la base de données
engine = create_engine(DATABASE_URL, echo=True)
Session = sessionmaker(bind=engine)

# 🔹 Fonction pour nettoyer les noms de fichiers
def sanitize_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "_", name)

# 🔹 Fonction pour archiver un seul e-mail
def archive_email(email_data):
    session = Session()
    try:
        sender = email_data.get('sender')
        recipient = email_data.get('recipient')
        subject = email_data.get('subject')
        content = email_data.get('content')

        # Si c'est un PDF, appliquer OCR
        if subject.lower().endswith('.pdf'):
            print("📄 Détection PDF, extraction OCR...")
            content = smart_extract_text_from_pdf(content)

        # Classifier l'email
        category = classify_email(content)

        # Log Email dans BDD
        email_log = EmailLog(
            sender=sender,
            recipient=recipient,
            subject=subject,
            category=category,
            response_generated=False,
            timestamp=datetime.utcnow()
        )
        session.add(email_log)
        session.commit()

        # Log Rule Engine
        rule_engine_log = RuleEngineLog(
            rule_name="Email Archive",
            triggered=True,
            result={"email_id": email_log.id, "category": category},
            timestamp=datetime.utcnow()
        )
        session.add(rule_engine_log)
        session.commit()

        # Archivage physique
        archive_dir = os.path.join(os.path.dirname(__file__), 'archives', category)
        os.makedirs(archive_dir, exist_ok=True)

        archive_file_path = os.path.join(
            archive_dir,
            f"{datetime.utcnow().strftime('%Y-%m-%d_%H-%M-%S')}_{sanitize_filename(subject)}.txt"
        )
        with open(archive_file_path, 'w', encoding='utf-8') as f:
            f.write(f"From: {sender}\nTo: {recipient}\nSubject: {subject}\nContent:\n{content}\n")

        # Log RPA
        rpa_log = RPALog(
            agent_name="email_archiver",
            action="Archive email",
            status="success",
            details=f"Email archived with subject '{subject}' and categorized as '{category}'.",
            timestamp=datetime.utcnow()
        )
        session.add(rpa_log)
        session.commit()

        print(f"✅ Email '{subject}' archivé sous catégorie '{category}'.")
    except Exception as e:
        print(f"🔥 Erreur lors de l'archivage de l'email : {e}")
    finally:
        session.close()

# 🔹 Fonction pour récupérer et archiver tous les e-mails non lus
def process_real_emails(limit=10):
    try:
        emails = fetch_unread_emails(limit=limit)
        if not emails:
            print("📭 Aucun nouvel e-mail à traiter.")
            return

        for email in emails:
            email_data = {
                "sender": email.get("from"),
                "recipient": os.getenv("EMAIL_ACCOUNT"),  # adresse réception
                "subject": email.get("subject"),
                "content": email.get("body"),
            }
            archive_email(email_data)

    except Exception as e:
        print(f"🔥 Erreur lors du traitement des e-mails : {e}")

# 🔹 Lancement du script
if __name__ == "__main__":
    print("🔁 Lancement de l'archivage des vrais e-mails...")
    process_real_emails(limit=10)
