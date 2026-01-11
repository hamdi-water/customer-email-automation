import fitz  # PyMuPDF
import pytesseract
from pdf2image import convert_from_path
from PIL import Image
import os
import tempfile
import re

def smart_extract_text_from_pdf(pdf_bytes):
    """
    📄 Extraction complète du contenu d'un PDF (texte brut ou OCR),
    suivi d'une extraction structurée pour ERPNext.
    """
    try:
        text = extract_text_with_pymupdf(pdf_bytes)
        if not text.strip():
            print("🧠 Aucun texte brut détecté, utilisation de l’OCR...")
            text = extract_text_with_ocr(pdf_bytes)

        cleaned = clean_text(text)
        structured = extract_structured_data(cleaned)
        structured["full_text"] = cleaned
        return structured

    except Exception as e:
        print(f"❌ Erreur extraction intelligente : {e}")
        return {"full_text": "", "items": []}

def extract_text_with_pymupdf(pdf_bytes):
    """📘 Extraction brute avec PyMuPDF."""
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            return "\n".join([page.get_text() for page in doc])
    except Exception as e:
        print(f"⚠️ Erreur PyMuPDF : {e}")
        return ""

def extract_text_with_ocr(pdf_bytes):
    """📷 OCR avec pdf2image + pytesseract."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_pdf:
            tmp_pdf.write(pdf_bytes)
            tmp_pdf_path = tmp_pdf.name

        images = convert_from_path(tmp_pdf_path)
        os.remove(tmp_pdf_path)

        text = ""
        for img in images:
            temp_img_path = save_temp_image(img)
            ocr_text = pytesseract.image_to_string(Image.open(temp_img_path), lang="fra")
            text += ocr_text + "\n"
            os.remove(temp_img_path)
        return text
    except Exception as e:
        print(f"⚠️ Erreur OCR : {e}")
        return ""

def save_temp_image(pil_image):
    temp_dir = tempfile.gettempdir()
    temp_path = os.path.join(temp_dir, f"ocr_temp_{os.getpid()}.png")
    pil_image.save(temp_path, "PNG")
    return temp_path

def clean_text(text):
    cleaned = re.sub(r"[ \t]+", " ", text)
    cleaned = re.sub(r"\n{2,}", "\n", cleaned)
    return cleaned.strip()

def extract_structured_data(text: str) -> dict:
    """🔎 Extraction des éléments clés depuis le texte extrait du PDF."""
    data = {}

    # Numéro de document (commande ou devis)
    doc_match = re.search(r"(SAL-(ORD|QTN|INV|RET)-\d{4}-\d{5})", text)
    if doc_match:
        data["document_number"] = doc_match.group(1)

    # Adresse
    addr_match = re.search(r"Adresse de livraison\s*:\s*(.*)", text, re.IGNORECASE)
    if addr_match:
        data["delivery_address"] = addr_match.group(1).strip()

    # Date demandée
    date_match = re.search(r"(Date de livraison souhaitée|Date demandée)\s*[:\-]?\s*(\d{2}/\d{2}/\d{4})", text, re.IGNORECASE)
    if date_match:
        data["requested_date"] = date_match.group(2)

    # Nom client ou société
    client_match = re.search(r"(Client|Société)\s*[:\-]?\s*(.+)", text, re.IGNORECASE)
    if client_match:
        data["customer_name"] = client_match.group(2).strip()

    # Email client
    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    if email_match:
        data["customer_email"] = email_match.group(0)

    # Produits
    data["items"] = extract_items(text)

    return data

def extract_items(text: str) -> list:
    """
    📦 Extraction d'articles (nom + quantité) depuis le texte.
    Ex : "Produit X - 5", "Pompe à eau : 3 unités"
    """
    items = []
    pattern = r"-?\s*([\w\s\-\/]+)\s*[:\-]?\s*(\d+)\s*(unités?|pcs|x)?"
    for match in re.findall(pattern, text, flags=re.IGNORECASE):
        name = match[0].strip()
        qty = int(match[1])
        items.append({"item_name": name, "qty": qty})
    return items
