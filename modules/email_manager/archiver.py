import os
import re
from datetime import datetime
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from modules.email_manager.classifier import classify_email
from modules.email_manager.data import load_dataset
from database.models import EmailLog, RuleEngineLog, RPALog
from dotenv import load_dotenv
from ocr_module.ocr_processor import smart_extract_text_from_pdf  # Importe ton module OCR ici

# Charger les variables d'environnement
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# Connexion à la base de données
engine = create_engine(DATABASE_URL, echo=True)
Session = sessionmaker(bind=engine)

def sanitize_filename(name):
    return re.sub(r'[\\/*?:"<>|]', "_", name)

def archive_email(email_data):
    session = Session()
    try:
        sender = email_data.get('sender')
        recipient = email_data.get('recipient')
        subject = email_data.get('subject')
        content = email_data.get('content')

        # Si le contenu est un PDF, on extrait le texte avec OCR
        if subject.lower().endswith('.pdf'):
            print("📄 Détection d'un fichier PDF, extraction du texte via OCR...")
            content = smart_extract_text_from_pdf(content)  # Utilisation du OCR pour extraire le texte

        category = classify_email(content)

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

        rule_engine_log = RuleEngineLog(
            rule_name="Email Archive",
            triggered=True,
            result={"email_id": email_log.id, "category": category},
            timestamp=datetime.utcnow()
        )
        session.add(rule_engine_log)
        session.commit()

        print(f"📥 Email archivé sous la catégorie '{category}'.")

        archive_dir = os.path.join(os.path.dirname(__file__), 'archives', category)
        os.makedirs(archive_dir, exist_ok=True)

        archive_file_path = os.path.join(
            archive_dir,
            f"{datetime.utcnow().strftime('%Y-%m-%d_%H-%M-%S')}_{sanitize_filename(subject)}.txt"
        )
        with open(archive_file_path, 'w') as f:
            f.write(f"From: {sender}\nTo: {recipient}\nSubject: {subject}\nContent:\n{content}\n")

        print(f"📂 E-mail archivé dans le dossier '{archive_dir}'.")

        rpa_log = RPALog(
            agent_name="email_archiver",
            action="Archive email",
            status="success",
            details=f"Email archived with subject '{subject}' and categorized as '{category}'.",
            timestamp=datetime.utcnow()
        )
        session.add(rpa_log)
        session.commit()

        print(f"✅ Archivage complet pour l'e-mail '{subject}'.")
    except Exception as e:
        print(f"🔥 Erreur lors de l'archivage de l'email : {e}")
    finally:
        session.close()

def process_and_archive_emails():
    try:
        emails = load_dataset()
        for email in emails:
            archive_email(email)
    except Exception as e:
        print(f"🔥 Erreur lors du traitement des e-mails : {e}")

if __name__ == "__main__":
    print("🔁 Lancement du processus d'archivage des e-mails...")
    process_and_archive_emails()
