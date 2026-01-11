# modules/email_manager/crm_integration.py
import logging
from config import settings
from modules.integrations.erpnext_connector import send_to_erpnext  # L'import ERPNext est valide

logger = logging.getLogger(__name__)

def validate_data(data: dict) -> bool:
    """
    Valide les champs requis dans le payload CRM.
    :param data: dictionnaire de données
    :return: True si valide, False sinon
    """
    required_keys = ['client_name', 'email', 'category', 'reference', 'amount']
    return all(key in data and data[key] for key in required_keys)

def send_data_to_crm(data: dict) -> dict:
    """
    Envoie intelligemment les données au CRM défini dans settings (.env).
    Tente un fallback si le CRM actif échoue.

    :param data: dict des données client
    :return: dict de réponse CRM ou message d'erreur
    """
    if not validate_data(data):
        logger.warning("Les données envoyées au CRM sont incomplètes.")
        return {"error": "Invalid data format. Required fields missing."}

    crm = settings.CRM_PROVIDER.lower()

    try:
        if crm == 'sap':
            from modules.integrations.sap_connector import send_to_sap  # Importation retardée ici pour éviter le circular import
            response = send_to_sap(data)
            if isinstance(response, dict) and "error" in response:
                logger.warning("Échec SAP. Tentative avec ERPNext...")
                return send_to_erpnext(data)
            return response

        elif crm == 'erpnext':
            response = send_to_erpnext(data)
            if isinstance(response, dict) and "error" in response:
                logger.warning("Échec ERPNext. Tentative avec SAP...")
                return send_to_sap(data)
            return response

        else:
            logger.error(f"CRM inconnu : {crm}")
            return {"error": f"CRM provider '{crm}' not supported"}

    except Exception as e:
        logger.exception("Erreur lors de l'envoi au CRM.")
        return {"error": str(e)}
