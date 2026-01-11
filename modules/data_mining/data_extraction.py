# modules/datamining/data_extraction.py

import re
import os
import logging
from typing import Dict, Optional

import fitz  # PyMuPDF
from docx import Document

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 🧠 Extraction de données depuis le texte brut
def extract_entities_from_text(text: str) -> Dict[str, Optional[str]]:
    logger.info("🔍 Extraction des entités depuis le texte...")

    name = re.search(r"(?:nom|client)\s*:\s*(.+)", text, re.IGNORECASE)
    order_id = re.search(r"(?:commande|order)\s*#?\s*:\s*(\w+)", text, re.IGNORECASE)
    amount = re.search(r"(?:montant|total|amount)\s*:\s*([\d\s,.]+)", text, re.IGNORECASE)

    extracted_data = {
        "client_name": name.group(1).strip() if name else None,
        "order_id": order_id.group(1).strip() if order_id else None,
        "amount": amount.group(1).replace(",", ".").replace(" ", "") if amount else None,
    }

    logger.info(f"📦 Données extraites : {extracted_data}")
    return extracted_data

# 📄 Extraction depuis pièce jointe (PDF, DOCX, TXT)
def extract_text_from_file(file_path: str) -> str:
    logger.info(f"📂 Tentative d'extraction du texte depuis : {file_path}")
    ext = os.path.splitext(file_path)[1].lower()

    try:
        if ext == ".pdf":
            return extract_text_from_pdf(file_path)
        elif ext == ".docx":
            return extract_text_from_docx(file_path)
        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        else:
            logger.warning(f"⚠️ Format de fichier non supporté : {ext}")
            return ""
    except Exception as e:
        logger.error(f"❌ Échec d'extraction du fichier {file_path} : {e}")
        return ""

def extract_text_from_pdf(file_path: str) -> str:
    with fitz.open(file_path) as pdf:
        return "\n".join([page.get_text() for page in pdf])

def extract_text_from_docx(file_path: str) -> str:
    doc = Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs])

# 🎯 Pipeline complet depuis e-mail ou fichier
def extract_data(source_text: Optional[str] = None, file_path: Optional[str] = None) -> Dict[str, Optional[str]]:
    if file_path:
        logger.info("🔍 Extraction à partir d’un fichier fourni.")
        text = extract_text_from_file(file_path)
    elif source_text:
        logger.info("🔍 Extraction à partir du texte fourni.")
        text = source_text
    else:
        logger.warning("⚠️ Aucune source de données fournie.")
        return {}

    return extract_entities_from_text(text)

# 🔧 Exemple d’utilisation
if __name__ == "__main__":
    print("=== Simulation extraction depuis texte ===")
    sample_text = """
    Bonjour,

    Nom : Youssef Hamdi
    Commande : #CMD2024X9
    Montant : 1 250,50 €

    Merci.
    """
    print(extract_data(source_text=sample_text))

    # Exemple depuis fichier :
    # print(extract_data(file_path="fichiers/exemple.pdf"))
