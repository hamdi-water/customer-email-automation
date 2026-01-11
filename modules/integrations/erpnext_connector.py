# -*- coding: utf-8 -*-
from typing import Optional
import requests
import logging
import json
from datetime import datetime, timedelta
import re
from transformers import pipeline
import dateparser

# --- IMPORT DES FONCTIONS D'INITIALISATION ERP ---
from scripts.populate_erp_data import (
    upsert_warehouse,
    upsert_price_list,
    upsert_payment_terms_template,
    upsert_item
)

# --- CONFIGURATION ERPNEXT ---
from config import settings

ERP_BASE_URL   = settings.ERP_API_URL
ERP_API_KEY    = settings.ERP_API_KEY
ERP_API_SECRET = settings.ERP_API_SECRET

HEADERS = {
    "Authorization": f"token {ERP_API_KEY}:{ERP_API_SECRET}",
    "Content-Type": "application/json"
}

logging.basicConfig(filename='erp_process.log', level=logging.DEBUG, 
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
tflan_summarizer = pipeline("text2text-generation", model="google/flan-t5-base")

def initialize_erp(session):
    warehouse = upsert_warehouse(session)
    upsert_price_list(session)
    upsert_payment_terms_template(session)

    test_items = [
        ("PIN-BE15",  "Boîte de 100 pins Béton",        1, 60.0),
        ("PIN-SERV",  "Service d'installation de pins", 0, 100.0),
        ("PIN-MET8",  "Boîte de 100 pins Métal",         1, 50.0),
        ("PIN-STOCK0","Boîte vide (test rupture)",       1, 40.0),
    ]

    for code, label, stockable, rate in test_items:
        upsert_item(session, code, label, stockable, rate, warehouse)

    return warehouse

# Utilisation :
session = requests.Session()
session.headers.update({
    "Authorization": f"token {ERP_API_KEY}:{ERP_API_SECRET}",
    "Content-Type": "application/json"
})
WAREHOUSE_ID = initialize_erp(session)
import spacy
from spacy.pipeline import EntityRuler
from ner_patterns import patterns
from ner_patterns import LABELS



# --- FONCTIONS PRINCIPALES ---
# erpnext_connector.py

import re
from datetime import datetime
import dateparser
import spacy
from ner_patterns import patterns, LABELS

# Charger le modèle FR sans NER, ajouter EntityRuler
nlp = spacy.load("fr_core_news_sm", disable=["ner", "textcat"])
nlp.add_pipe("entity_ruler", config={"overwrite_ents": True}, before="parser")
nlp.get_pipe("entity_ruler").add_patterns(patterns)

import re
from datetime import datetime
import dateparser


def _parse_date(raw: str) -> str:
    """Parse a French date string into ISO format YYYY-MM-DD"""
    dt = dateparser.parse(raw, languages=["fr"])
    return dt.strftime("%Y-%m-%d") if dt else None


def extract_all_data(content: str) -> dict:
    """
    Parse l'email ligne par ligne avec des regex pures (sans spaCy).
    Renvoie {"content": content, "structured_data": sd}.
    """
    sd = {}
    items = []

    # Pré‑compiler tous les patterns
    patterns = {
        "doctype": re.compile(
            r"^(Sales\s+Order|Quotation|Delivery\s+Note|Sales\s+Invoice|"
            r"Purchase\s+Order|Purchase\s+Receipt)\s*:", re.IGNORECASE
        ),
        "order_ref": re.compile(
            r"^(?:SAL[-–]?ORD|PO|SAL[-–]?QTN|ACC[-–]?SINV|MAT[-–]?DN|PR[-–]?RECEIPT)"
            r"[-]?\d{4}-\d{5}$", re.IGNORECASE
        ),
        "order_ref_parag": re.compile(
            r"(SAL[-–]?ORD|PO|SAL[-–]?QTN|ACC[-–]?SINV|MAT[-–]?DN|PR[-–]?RECEIPT)"
            r"[-]?\d{4}-\d{5}", re.IGNORECASE
        ),
        "order_date": re.compile(r"^Date\s+commande\s*:\s*(.+)$", re.IGNORECASE),
        "delivery_date": re.compile(r"^Livraison\s+prévue\s*:\s*(.+)$", re.IGNORECASE),
        "receipt_date": re.compile(r"^Réception\s*:\s*(.+)$", re.IGNORECASE),
        "invoice_date": re.compile(r"^Date\s+(?:facture|émise)\s*:\s*(.+)$", re.IGNORECASE),

        # capture des articles “manquants” ou génériques
        "item_line_missing": re.compile(
            r"(\d+)\s*[xX]?\s*bo[iî]tes?\s+de\s+(.+?)\s*\(\s*(PIN[-–][A-Z0-9]+)\s*\)",
            re.IGNORECASE
        ),
        # format “n boîtes de 100 pins … (code : PIN-XYZ)”
        "item_line_parag": re.compile(
            r"(\d+)\s*[xX]?\s*bo[iî]tes?\s+de\s+\d+\s+pins\s+([^()]+?)\s*"
            r"\(\s*code\s*[:：]\s*(PIN[-–][A-Z0-9]+)\s*\)",
            re.IGNORECASE
        ),
        # format “n x CODE Name”
        "item_line": re.compile(r"^(\d+)\s*x\s*(PIN[-–][A-Z0-9]+)\s+(.+)$", re.IGNORECASE),

        "rate": re.compile(
            r"^Taux\s+unitaire\s*:\s*(\d+(?:[.,]\d{1,2}))\s*"
            r"(EUR|USD|TND)?\s*/\s*(unité|unités|pcs|nos)$",
            re.IGNORECASE
        ),
        "stock_in_stock": re.compile(r"^Quantité\s+en\s+stock\s*:\s*(\d+)\s*(pcs|pièces|unités|nos)$", re.IGNORECASE),
        "amount": re.compile(
            r"^(?:Prix\s+(?:estimé|TTC)|Montant\s+TTC)\s*:\s*"
            r"(\d{1,3}(?:[ \u202F]\d{3})*(?:[.,]\d{1,2}))(?:\s*(EUR|USD|TND))?$",
            re.IGNORECASE
        ),
        "total": re.compile(r"^Total\s*:\s*(\d{1,3}(?:[ \u202F]\d{3})*(?:[.,]\d{1,2}))\s*(EUR|USD|TND)$", re.IGNORECASE),
        "tax": re.compile(r"^TVA\s*:\s*(\d+(?:[.,]\d+)?)\s*%$", re.IGNORECASE),
        "payment_terms": re.compile(
            r"^(?:Conditions\s+de\s+paiement|Conditions\s+de\s+facturation)\s*:\s*(.+)$",
            re.IGNORECASE
        ),
        "address": re.compile(r"^Adresse(?:\s+de\s+facturation)?\s*:\s*(.+)$", re.IGNORECASE),
        "email": re.compile(r"([\w\.-]+@[\w\.-]+\.\w+)", re.IGNORECASE),
    }

    lines = [l.strip() for l in content.splitlines() if l.strip()]
    current_rate = None
    current_stock_uom = None

    for line in lines:
        # 1) type de document + ref sur même ligne
        m = patterns["doctype"].match(line)
        if m:
            sd["doctype"] = m.group(1).strip()
            rest = line[m.end():].strip()
            if rest and "order_ref" not in sd and patterns["order_ref"].match(rest):
                sd["order_ref"] = rest
            continue

        # 2) ref isolée ou dans paragraphe
        if "order_ref" not in sd:
            m = patterns["order_ref"].match(line)
            if m:
                sd["order_ref"] = line
                continue
            m = patterns["order_ref_parag"].search(line)
            if m:
                sd["order_ref"] = m.group(0)
                continue

        # 2bis) cas « manquants »
        m = patterns["item_line_missing"].search(line)
        if m:
            qty, name, code = m.groups()
            items.append({
                "item_code": code,
                "item_name": name.strip(),
                "qty": int(qty),
                "rate": None,
                "stock_uom": None
            })
            continue

        # 3) dates
        for key, field in [
            ("order_date", "order_date"),
            ("delivery_date", "delivery_date"),
            ("receipt_date", "delivery_date"),
            ("invoice_date", "invoice_date")
        ]:
            m = patterns[key].match(line)
            if m and field not in sd:
                sd[field] = _parse_date(m.group(1))
                break
        else:
            # 4) items paragraphes
            m = patterns["item_line_parag"].search(line)
            if m:
                qty, name, code = m.groups()
                items.append({
                    "item_code": code,
                    "item_name": name.strip(),
                    "qty": int(qty),
                    "rate": None,
                    "stock_uom": None
                })
                continue

            # 5) items « n x CODE Name »
            m = patterns["item_line"].match(line)
            if m:
                qty, code, name = m.groups()
                items.append({
                    "item_code": code,
                    "item_name": name,
                    "qty": int(qty),
                    "rate": None,
                    "stock_uom": None
                })
                continue

            # 6) taux / unité
            m = patterns["rate"].match(line)
            if m:
                val, curr, uom = m.groups()
                clean = val.replace("\u202F", "").replace(" ", "").replace(",", ".")
                current_rate = float(clean)
                current_stock_uom = uom
                sd["rate"] = f"{val}{(' ' + curr) if curr else ''}/{uom}"
                sd["stock_uom"] = uom
                for it in items:
                    if not it["rate"]:
                        it["rate"] = current_rate
                        it["stock_uom"] = uom
                continue

            # 7) stock en stock
            m = patterns["stock_in_stock"].match(line)
            if m:
                _, uom = m.groups()
                current_stock_uom = uom
                continue

            # 8) amount / total / tax
            for key in ("amount", "total", "tax"):
                m = patterns[key].match(line)
                if m and key not in sd:
                    num = float(m.group(1).replace("\u202F", "").replace(" ", "").replace(",", "."))
                    sd[key] = num
                    break
            else:
                # 9) conditions de paiement
                m = patterns["payment_terms"].match(line)
                if m and "payment_terms" not in sd:
                    sd["payment_terms"] = m.group(1).strip()
                    continue

                # 10) adresse
                m = patterns["address"].match(line)
                if m and "address" not in sd:
                    sd["address"] = m.group(1).strip()
                    continue

                # 11) email
                m = patterns["email"].search(line)
                if m and "email" not in sd:
                    sd["email"] = m.group(1).strip()
                    continue

                # 12) téléphone
                if ":" in line:
                    left, right = [p.strip() for p in line.split(":", 1)]
                    if left.lower() in ("téléphone", "telephone", "tél.", "tel.") and right:
                        sd["phone"] = right
                        continue
                if re.match(r"^\+?\d[\d\s\.\-]+$", line) and "phone" not in sd:
                    sd["phone"] = line
                    continue

                # 13) heuristique customer
                if "customer" not in sd and line.lower() not in ("bonjour", "merci", "cordialement"):
                    if not re.search(r"\d", line):
                        sd["customer"] = line
                        continue

    # Finalisation des items
    for it in items:
        if not it["rate"]:
            it["rate"] = current_rate or 0
        if not it["stock_uom"]:
            it["stock_uom"] = current_stock_uom or "Nos"
    if items:
        sd["items"] = items

    return {"content": content, "structured_data": sd}





def get_customer_from_erp(customer_email: str):
    try:
        params = {
            "filters": json.dumps([["Customer", "email_id", "=", customer_email]]),
            "fields":  json.dumps(["name"])
        }
        r = requests.get(f"{ERP_BASE_URL}/api/resource/Customer", headers=HEADERS, params=params)
        r.raise_for_status()
        data = r.json().get("data", [])
        return data[0]["name"] if data else None
    except Exception as e:
        logger.warning(f"get_customer_from_erp: {e}")
        return None


def send_to_erpnext(email_data: dict, category: str, stock_issues=None) -> dict:
    """
    1) Crée le document en brouillon via REST API.
    2) Récupère le document complet.
    3) (Conditionnel) Soumet via REST PUT docstatus=1 pour tous les doctypes sauf Issue.
    4) Vérifie la soumission ou récupère l’Issue.
    5) Génère le PDF et journalise.
    Toutes les requêtes HTTP ont un timeout pour éviter le blocage.
    """
    from database import SessionLocal
    from database.models import EmailLog
    from datetime import datetime
    import requests

    # Timeout global pour chaque requête (en secondes)
    HTTP_TIMEOUT = 10

    db = SessionLocal()
    thread_id    = email_data.get('thread_id')
    thread_state = email_data.get('thread_state')
    sender       = email_data.get('sender')

    try:
        # 1) Choix du DocType
        mapping = {
            "commande":    "Sales Order",
            "facturation": "Sales Invoice",
            "devis":       "Quotation",
            "livraison":   "Delivery Note",
            "réclamation": "Issue"
        }
        endpoint = mapping.get(category.lower())
        if not endpoint:
            forward_to_human(email_data)
            return {
                "message":      "Revue manuelle requise",
                "thread_id":    thread_id,
                "thread_state": thread_state
            }

        # 2) Construction du payload et vérif. stock si nécessaire
        payload = convert_email_to_erp_format(
            email_data,
            endpoint,
            get_customer_from_erp(sender),
            contact_email=sender
        )
        if endpoint != "Issue" and stock_issues is None:
            issues, _ = check_stock_availability(payload.get("items", []))
            if issues:
                return {
                    "error":        "Problèmes de stock détectés",
                    "details":      issues,
                    "thread_id":    thread_id,
                    "thread_state": thread_state
                }

        # 3) Création en brouillon
        create_url = f"{ERP_BASE_URL}/api/resource/{endpoint}"
        create_resp = requests.post(
            create_url,
            headers=HEADERS,
            json=payload,
            timeout=HTTP_TIMEOUT
        )
        create_resp.raise_for_status()  # 201 attendu
        doc_name = create_resp.json()["data"]["name"]

        # 4) Récupération du document complet
        get_url = f"{ERP_BASE_URL}/api/resource/{endpoint}/{doc_name}"
        get_resp = requests.get(get_url, headers=HEADERS, timeout=HTTP_TIMEOUT)
        get_resp.raise_for_status()
        doc = get_resp.json()["data"]

        # 5) (Conditionnel) Soumission du document
        if endpoint != "Issue":
            submit_resp = requests.put(
                get_url,
                headers={
                    "Authorization": f"token {ERP_API_KEY}:{ERP_API_SECRET}",
                    "Accept":        "application/json",
                    "Content-Type":  "application/json"
                },
                json={"docstatus": 1},
                timeout=HTTP_TIMEOUT
            )
            submit_resp.raise_for_status()

        # 6) Vérification finale du docstatus
        verify_resp = requests.get(get_url, headers=HEADERS, timeout=HTTP_TIMEOUT)
        verify_resp.raise_for_status()
        final_doc = verify_resp.json()["data"]
        if endpoint != "Issue" and final_doc.get("docstatus") != 1:
            raise RuntimeError(f"Document non soumis (docstatus={final_doc.get('docstatus')})")

        # 7) Génération du PDF
        pdf_bytes = generate_pdf_for_document(endpoint, doc_name)

        # 8) Journalisation dans EmailLog
        email_log = EmailLog(
            user_id           = None,
            thread_id         = thread_id,
            sender            = sender,
            recipient         = None,
            subject           = f"ERPNext {endpoint} → {doc_name}",
            category          = category,
            response_generated= True,
            timestamp         = datetime.utcnow()
        )
        db.add(email_log)
        db.commit()
        db.close()

        return {
            "data":         final_doc,
            "endpoint":     endpoint,
            "doc_name":     doc_name,
            "pdf_bytes":    pdf_bytes,
            "thread_id":    thread_id,
            "thread_state": thread_state,
            "docstatus":    final_doc.get("docstatus")
        }

    except requests.exceptions.Timeout as tex:
        # Timeout spécifique
        error_log = EmailLog(
            user_id           = None,
            thread_id         = thread_id,
            sender            = sender,
            recipient         = None,
            subject           = "ERPNext TIMEOUT",
            category          = category,
            response_generated= False,
            timestamp         = datetime.utcnow()
        )
        db.add(error_log)
        db.commit()
        db.close()
        return {
            "error":        f"Timeout ERPNext après {HTTP_TIMEOUT}s",
            "thread_id":    thread_id,
            "thread_state": thread_state
        }

    except Exception as e:
        # Journalisation en cas d'erreur générique
        error_log = EmailLog(
            user_id           = None,
            thread_id         = thread_id,
            sender            = sender,
            recipient         = None,
            subject           = "ERPNext ERROR",
            category          = category,
            response_generated= False,
            timestamp         = datetime.utcnow()
        )
        db.add(error_log)
        db.commit()
        db.close()
        return {
            "error":        f"Erreur ERPNext : {e}",
            "thread_id":    thread_id,
            "thread_state": thread_state
        }


from datetime import datetime, timedelta
import holidays





def convert_email_to_erp_format(email_data: dict, doc_type: str, customer_name: str, contact_email: str = None) -> dict:
    """
    Transforme les données extraites de l'email en payload ERPNext.
    - Retire tout tuple dans `items`.
    - Force l'entrepôt à 'Stores - WH - ND'.
    - Remplace un rate=0 par le standard_rate extrait.
    """
    sd   = email_data.get("structured_data", {})
    raw  = sd.get("items") or []
    content = email_data.get("content", "")

    # 1) On n’autorise que des dicts dans `items`
    items = []
    for entry in raw:
        # Si c'est un tuple (item_dict, logs), on prend uniquement le dict
        if isinstance(entry, tuple) and isinstance(entry[0], dict):
            items.append(entry[0])
        # Si c’est déjà un dict, on le prend tel quel
        elif isinstance(entry, dict):
            items.append(entry)
        else:
            logger.warning(f"Ignoring unexpected item entry: {entry!r}")

    # 2) On construit la liste pour ERPNext
    common = []
    for it in items:
        code = it["item_code"]
        qty  = float(it.get("qty", 1))
        raw_rate = float(it.get("rate", 0))
        std_rate = 0
        if isinstance(it.get("product_details"), dict):
            std_rate = float(it["product_details"].get("standard_rate", 0))
        rate = raw_rate if raw_rate > 0 else std_rate

        common.append({
            "item_code": code,
            "qty":       qty,
            "rate":      rate,
            # on force l’entrepôt correct
            "warehouse": "Stores - WH - ND"
        })

    logger.debug(f"[convert] items cleaned → {common!r}")

    today = datetime.now().strftime("%Y-%m-%d")
    # Construire le payload en fonction du type
    if doc_type == "Sales Order":
        return {
            "customer":              customer_name,
            "transaction_date":      today,
            "delivery_date":         sd.get("delivery_date", (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")),
            "company":               sd.get("company", "nnn (Demo)"),
            "currency":              "TND",
            "items":                 common,
            "shipping_address":      sd.get("address", ""),
            "remarks":               content,
            "payment_terms_template": sd.get("payment_terms_template", "Standard")
        }

    if doc_type == "Sales Invoice":
        return {
            "customer":               customer_name,
            "posting_date":           today,
            "due_date":               sd.get("due_date", today),
            "items":                  common,
            "remarks":                content,
            "currency":               "TND",
            "payment_terms_template": sd.get("payment_terms_template", "Standard")
        }

    if doc_type == "Quotation":
        return {
            "party_name":        customer_name,
            "customer_name":     customer_name,
            "transaction_date":  today,
            "order_type":        "Sales",
            "company":           sd.get("company", "nnn (Demo)"),
            "currency":          "TND",
            "items":             common,
            "shipping_address":  sd.get("address", ""),
            "due_date":          sd.get("due_date", today),
            "message":           content
        }
    if doc_type == "Delivery Note":
        # Le Delivery Note déclenche la mise à jour logistique et stock
        return {
            "customer":     customer_name,
            "posting_date": today,
            "items":        [{"item_code": it["item_code"], "qty": it["qty"], "warehouse": "Stores - WH - ND"} for it in common],
            "company":      sd.get("company", "nnn (Demo)"),
            "remarks":      content
        }
    # Pour les réclamations (Issue)
    return {
        "subject":   f"Réclamation - {sd.get('order_ref','')}",
        "raised_by": contact_email,     # email valide du client
        "customer":  customer_name,     # nom de la fiche Customer
        "content":   content,
        "status":    "Open"
    }

def calculate_delivery_eta(order_date: str = None, customer: dict = None, default_lead_days: int = 5) -> str:
    """
    Calcule une date de livraison estimée en ajoutant un nombre de jours ouvrés
    à la date de commande.

    Args:
        order_date (str | None): date extraite de l'email, au format 'YYYY-MM-DD'. 
                                 Si None ou invalide, on considère la date du jour.
        customer (dict | None): données client pouvant contenir un délai de
                                traitement spécifique, ex. customer['lead_time_days'].
        default_lead_days (int): nombre de jours ouvrés par défaut si non spécifié.

    Returns:
        str: date estimée au format 'YYYY-MM-DD'.
    """
    # 1) Déterminer la date de départ
    try:
        start = datetime.strptime(order_date, "%Y-%m-%d").date() if order_date else datetime.utcnow().date()
    except (ValueError, TypeError):
        start = datetime.utcnow().date()

    # 2) Récupérer le délai de traitement client ou défaut
    lead_days = default_lead_days
    if customer and isinstance(customer, dict):
        lead_days = customer.get('lead_time_days', lead_days)

    # 3) Construire un set de jours fériés (France)
    fr_holidays = holidays.France(years={start.year, start.year + 1})

    # 4) Ajouter les jours ouvrés
    eta = start
    added = 0
    while added < lead_days:
        eta += timedelta(days=1)
        # Si c'est un jour de semaine et pas un jour férié
        if eta.weekday() < 5 and eta not in fr_holidays:
            added += 1

    return eta.isoformat()
import requests
from config.settings import ERP_API_URL, ERP_API_KEY, ERP_API_SECRET

def find_sales_invoice(order_name: str):
    """
    Recherche une facture liée à une commande (Sales Order) dans ERPNext.

    Args:
        order_name (str): Le nom de la commande (ex: SAL-ORD-2025-00012)

    Returns:
        dict | None: Dictionnaire contenant les infos de la facture trouvée, ou None si aucune.
    """
    url = f"{ERP_API_URL}/api/resource/Sales Invoice"
    headers = {
        "Authorization": f"token {ERP_API_KEY}:{ERP_API_SECRET}",
        "Content-Type": "application/json"
    }
    params = {
        "filters": f'[["Sales Invoice Item", "sales_order", "=", "{order_name}"]]',
        "fields": '["name", "customer", "posting_date", "grand_total", "status"]',
        "limit_page_length": 1  # On ne prend que la première facture trouvée
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        invoices = data.get("data", [])

        if invoices:
            return invoices[0]
        else:
            print(f"Aucune facture liée à la commande {order_name}")
            return None

    except requests.exceptions.RequestException as e:
        print(f"Erreur API ERPNext (find_sales_invoice) : {e}")
        return None


def ensure_warehouse_exists(warehouse_name):
    # Vérifier si l'entrepôt existe déjà
    params = {
        "filters": json.dumps([["Warehouse", "warehouse_name", "=", warehouse_name]]),
        "fields":  json.dumps(["name"])
    }
    r = requests.get(f"{ERP_BASE_URL}/api/resource/Warehouse", headers=HEADERS, params=params)
    r.raise_for_status()
    data = r.json().get("data", [])
    if not data:
        # Si l'entrepôt n'existe pas, le créer
        payload = {
            "warehouse_name": warehouse_name,
            "company": "nnn (Demo)"
        }
        r = requests.post(f"{ERP_BASE_URL}/api/resource/Warehouse", headers=HEADERS, json=payload)
        if r.status_code not in (200, 201):
            logger.error(f"Erreur lors de la création de l'entrepôt {warehouse_name}: {r.text}")
            return None
    return warehouse_name

# --- UTILITAIRES ---

def forward_to_human(email_data: dict):
    try:
        requests.post(f"{ERP_BASE_URL}/api/resource/Manual_Review", headers=HEADERS, json=email_data)
    except Exception as e:
        logger.error(f"forward_to_human: {e}")

import re
import logging

logger = logging.getLogger(__name__)

def extract_items_from_email(content: str):
    try:
        patterns = [
            # Format: 5 boîtes de XYZ (code : ABC-123)
            re.compile(r"(\d+)\s*(?:bo[iî]te[s]?|pi[eè]ce[s]?|x)?\s*(?:de)?\s*([\w\s\-]+?)\s*\(code\s*:\s*([\w\-]+)\)", re.IGNORECASE),
            # Format: 10x XYZ – réf. ABC-123
            re.compile(r"(\d+)x\s+([\w\s\-]+?)\s*[–\-]\s*réf\.?\s*([\w\-]+)", re.IGNORECASE),
        ]

        items = []
        for pattern in patterns:
            matches = pattern.findall(content)
            for qty, name, code in matches:
                item = {
                    "qty": int(qty),
                    "item_name": name.strip(),
                    "item_code": code.strip(),
                    "rate": 0,
                    "stock_uom": "Nos"
                }
                # Récupérer le nom exact de l'article depuis ERPNext en utilisant le code produit
                prod, _ = get_product_from_erp(item["item_code"])
                if prod:
                    item["item_name"] = prod.get("item_name", item["item_name"])
                    item["product_details"] = prod

                items.append(item)

        print(f"✅ {len(items)} articles extraits depuis l'email.")
        return items

    except Exception as e:
        logger.error(f"Erreur lors de l'extraction des items : {e}")
        return []


    


def extract_order_reference(content: str) -> str:
    m = re.search(r"\b(?:SO|PO|PR|SAL[-– ]?QTN|SAL[-– ]?ORD|SAL[-– ]?INV|SE|PE|MR|JE|IS)[-– ]\d{1,6}(?:[-– ]\d{1,6})?\b", content, re.IGNORECASE)
    return m.group(0) if m else None

def extract_address_from_email(content: str):
    m = re.search(r"Adresse (?:de livraison|d’expédition)[\s:]*([^\n]{5,200})", content, re.IGNORECASE)
    return m.group(1).strip() if m else ""

def extract_date_from_email(content: str) -> str:
    for pattern in [
        r"livraison\s*(?:souhaitée\s*)?(?:avant\s*le|le)\s*([0-3]?\d\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4})",
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{4})\b"
    ]:
        m = re.search(pattern, content, re.IGNORECASE)
        if m:
            dt = dateparser.parse(m.group(1), languages=["fr"])
            if dt:
                return dt.strftime("%Y-%m-%d")
    return None

def get_product_from_erp(item_code: str, warehouse: str = "Stores - WH - ND"):
    logs = []
    try:
        # 1. Obtenir les infos du produit
        item_url = f"{ERP_BASE_URL}/api/resource/Item/{item_code}"
        logs.append(f"🌐 Requête vers ERP : {item_code}")
        r_item = requests.get(item_url, headers=HEADERS, timeout=5)
        
        if r_item.status_code != 200:
            logs.append(f"⚠️ Produit {item_code} introuvable - Code HTTP {r_item.status_code}")
            return None, logs

        item_data = r_item.json().get("data", {})
        logs.append(f"✅ Produit {item_code} trouvé dans ERP.")

        # 2. Obtenir la quantité actuelle via la ressource Bin
        r_stock = requests.get(
            f"{ERP_BASE_URL}/api/resource/Bin",
            params={
                "fields": json.dumps(["actual_qty"]),
                "filters": json.dumps([
                    ["item_code", "=", item_code],
                    ["warehouse", "=", warehouse]
                ])
            },
            headers=HEADERS,
            timeout=5
        )

        if r_stock.status_code == 200:
            stock_data = r_stock.json().get("data", [])
            if stock_data:
                total_qty = sum(entry.get("actual_qty", 0) for entry in stock_data)
                item_data["actual_qty"] = total_qty
                logs.append(f"📦 Stock actuel de {item_code} dans {warehouse} : {total_qty}")
            else:
                item_data["actual_qty"] = 0
                logs.append(f"⚠️ Aucun stock enregistré pour {item_code} dans {warehouse}.")
        else:
            item_data["actual_qty"] = 0
            logs.append(f"⚠️ Échec récupération stock via Bin pour {item_code}. Code HTTP : {r_stock.status_code}")

        return item_data, logs

    except requests.exceptions.RequestException as e:
        logs.append(f"❌ Erreur requête API pour {item_code} : {str(e)}")
        return None, logs
    
def check_stock_availability(items: list):
    issues = []
    logs = []

    for it in items:
        item_code = it.get("item_code")
        logs.append(f"🔎 Vérification du stock pour : {item_code}")

        try:
            # Récupérer les infos du produit et les logs
            prod, prod_logs = get_product_from_erp(item_code, warehouse="Stores - WH - ND")
            logs.extend(prod_logs)

            if prod:
                actual_qty = prod.get("actual_qty", 0)
                logs.append(f"📦 Quantité actuelle pour {item_code} : {actual_qty}")

                if actual_qty <= 0:
                    issues.append((item_code, "Rupture de stock"))
                    logs.append(f"❗ Rupture détectée pour {item_code}")
            else:
                issues.append((item_code, "Produit non trouvé"))
                logs.append(f"⚠️ Produit {item_code} non trouvé dans ERP.")
        except Exception as e:
            issues.append((item_code, f"Erreur récupération : {str(e)}"))
            logs.append(f"❌ Exception lors de la vérification de {item_code} : {str(e)}")

    return issues, logs






import time

def generate_pdf_for_document(doctype: str, name: str,
                              print_format: Optional[str] = None) -> bytes:
    logger.info(f"→ [PDF] entrée generate_pdf_for_document({doctype}, {name})")
    url = f"{ERP_BASE_URL}/api/method/frappe.utils.print_format.download_pdf"
    params = {
        "doctype":       doctype,
        "name":          name,
        "format":        print_format or doctype,
        "no_letterhead": 0
    }
    try:
        start = time.time()
        logger.info(f"→ [PDF] appel HTTP GET {url} avec params {params}")
        r = requests.get(url, headers=HEADERS, params=params, timeout=15)
        elapsed = time.time() - start
        logger.info(f"→ [PDF] réponse reçue en {elapsed:.2f}s, status {r.status_code}")
        r.raise_for_status()
        logger.info(f"→ [PDF] taille du contenu = {len(r.content)} octets, on retourne")
        return r.content
    except Exception as e:
        logger.error(f"⚠️ [PDF] erreur dans generate_pdf_for_document: {e}", exc_info=True)
        # relevez l’exception pour qu’on la voie dans l’appelant
        raise





import random

def generate_reply_body(category: str,
                        name: str,
                        stock_issues: list = None,
                        customer: str = None,
                        items: list = None) -> str:
    """
    Génère le corps du message de réponse automatique.
    """
    parts = []
    cat = category.lower()

    # ⚠️ Cas particulier : erreurs de facturation
    if cat == "facturation" and name in ["Facture non trouvée", "REF_COMMANDE_ABSENTE"]:
        if name == "Facture non trouvée":
            parts.append("Nous n'avons pas pu retrouver la facture correspondant à votre demande.")
        elif name == "REF_COMMANDE_ABSENTE":
            parts.append("Il semble que la référence de commande soit manquante ou incorrecte dans votre demande.")
    else:
        # ✅ Message d'intro normal
        parts.append(f"Votre {cat} a bien été pris en compte et le document « {name} » a été généré.")

    # Cas spécifiques par catégorie
    if cat == "devis":
        if items:
            liste = "; ".join(f"{it['qty']}× {it['item_name']} ({it['item_code']})" for it in items)
            parts.append(f"Vous avez demandé : {liste}.")
        else:
            parts.append("Aucun article n’a pu être détecté pour ce devis.")
        parts.append("Nous vous communiquerons nos prix unitaires, délais de livraison et conditions de paiement.")

    elif cat == "commande":
        if items:
            liste = "; ".join(f"{it['qty']}× {it['item_name']}" for it in items)
            parts.append(f"Articles commandés : {liste}.")
        else:
            parts.append("Aucun article n’a été trouvé dans votre commande.")

    elif cat == "facturation":
        if name not in ["Facture non trouvée", "REF_COMMANDE_ABSENTE"]:
            parts.append(f"Votre facture sous le numéro « {name} » a bien été générée et est attachée à cet e-mail.")

    elif cat == "réclamation":
        parts.append(
            f"Votre réclamation a bien été enregistrée sous le numéro « {name} » "
            "et transmise à notre service après-vente pour traitement."
        )

    elif cat == "autres":
        parts.append(f"Votre demande concernant « {name} » a bien été prise en compte. "
                     "Nous reviendrons vers vous avec plus de détails si nécessaire.")

    # Stock — uniquement si c’est une commande ou une facture valide
    if cat in ["commande", "facturation"] and name not in ["Facture non trouvée", "REF_COMMANDE_ABSENTE"]:
        if stock_issues:
            détails = ", ".join(f"{code} : {msg}" for code, msg in stock_issues)
            parts.append(f"Cependant, certains articles sont en rupture : {détails}.")
        else:
            parts.append("Tous les articles sont disponibles en stock.")

    # Client inconnu
    if not customer:
        parts.append("Nous n'avons pas pu identifier votre profil client dans notre système.")

    # Conclusion
    parts.append("Nous restons à votre disposition pour toute précision.")

    return " ".join(parts)






def send_auto_reply(email_data, category, name, pdf_path=None, stock_issues=None, customer=None):
    to = email_data.get("sender")
    if not to:
        logger.warning("Pas d'email destinataire.")
        return
    subject = f"Confirmation {category.capitalize()} – Réf. {name}"
    body    = generate_reply_body(category, name, stock_issues, customer)
    files   = {'attachment': open(pdf_path, 'rb')} if pdf_path else None
    payload = {"to": to, "subject": subject, "message": body}
    try:
        r = requests.post(f"{ERP_BASE_URL}/api/method/send_email", headers=HEADERS,
                          data=payload, files=files)
        if r.status_code in (200, 201):
            logger.info(f"Réponse envoyée à {to}")
        else:
            logger.warning(f"Erreur envoi email: {r.status_code}")
    except Exception as e:
        logger.error(f"send_auto_reply: {e}")
