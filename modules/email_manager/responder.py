import os
from datetime import datetime
from fpdf import FPDF
from transformers import pipeline
from email.message import EmailMessage
import smtplib
from io import BytesIO

from modules.email_manager.classifier import train_or_load_model, predict_email
from modules.email_manager.crm_integration import send_data_to_crm
from modules.ocr_module.ocr_processor import smart_extract_text_from_pdf

# ✅ Chargement modèle de classification
model, tokenizer, category_to_id = train_or_load_model()

# 📌 Init modèle Flan-T5 pour génération de réponses
text_generator = pipeline("text2text-generation", model="google/flan-t5-base")

# 📁 Chemin de sauvegarde des PDFs
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_OUTPUT_DIR = os.path.join(BASE_DIR, "generated_pdfs")
os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

# 📤 Adresse pour rediriger les cas inconnus
UNKNOWN_CATEGORY_EMAIL = "support@entreprise.com"


def generate_pdf(category: str, email_content: str, sender: str) -> str:
    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)

        content = {
            "facture": f"Facture générée automatiquement pour : {sender}\n\nDétail :\n{email_content}",
            "commande": f"Confirmation de commande pour : {sender}\n\nDétails :\n{email_content}",
            "réclamation": f"Réclamation client de : {sender}\n\nMessage reçu :\n{email_content}",
            "devis": f"Demande de devis de : {sender}\n\nContenu :\n{email_content}",
        }.get(category)

        if not content:
            raise ValueError(f"Catégorie non prise en charge pour PDF : {category}")

        pdf.multi_cell(0, 10, content)

        # Sauvegarde du PDF sur disque
        filename = f"{category}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        full_path = os.path.join(PDF_OUTPUT_DIR, filename)
        pdf.output(full_path)
        return full_path

    except Exception as e:
        raise RuntimeError(f"Erreur lors de la génération du PDF : {e}")


def generate_response(email_text: str, category: str) -> str:
    prompt = f"Rédige une réponse professionnelle pour un e-mail de catégorie '{category}': {email_text}"
    result = text_generator(prompt, max_length=256, do_sample=False)
    return result[0]["generated_text"]


def send_email(to_address: str, subject: str, body: str, attachment_path: str = None):
    try:
        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = "noreply@entreprise.com"
        msg['To'] = to_address
        msg.set_content(body)

        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                file_data = f.read()
                file_name = os.path.basename(attachment_path)
                msg.add_attachment(file_data, maintype='application', subtype='pdf', filename=file_name)

        with smtplib.SMTP('localhost') as smtp:
            smtp.send_message(msg)

        print(f"✅ Email envoyé à {to_address} avec sujet '{subject}'")
    except Exception as e:
        print(f"❌ Erreur d’envoi d’e-mail à {to_address}: {e}")


def process_email(sender_email: str, email_content: str):
    try:
        idx, category = predict_email(email_content, model, tokenizer, category_to_id)
        category = category.lower().strip()
        print(f"🔎 Catégorie prédite : {category}")

        if category in ["facture", "commande", "réclamation", "devis"]:
            pdf_path = generate_pdf(category, email_content, sender_email)

            extracted_text = smart_extract_text_from_pdf(pdf_path)
            print(f"📃 Texte extrait via OCR : {extracted_text[:100]}...")

            crm_data = {
                "client_name": sender_email,
                "email": sender_email,
                "category": category,
                "reference": "Référence email",
                "amount": 0.0,
                "pdf_text": extracted_text
            }
            crm_response = send_data_to_crm(crm_data)
            print(f"🔗 Réponse du CRM : {crm_response}")

            response_text = generate_response(email_content, category)
            subject = f"Réponse automatique - {category.capitalize()}"
            send_email(sender_email, subject, response_text, pdf_path)

        else:
            print(f"⚠️ Catégorie inconnue : redirection vers support.")
            send_email(UNKNOWN_CATEGORY_EMAIL, "Email non classifié", email_content)

    except Exception as e:
        print(f"❌ Erreur dans le traitement de l'e-mail : {e}")
