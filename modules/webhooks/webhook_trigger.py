# modules/webhooks/webhook_trigger.py

from datetime import time
import requests
import json
import logging
from typing import Dict, Any

# Configurez le logger pour le suivi des erreurs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def send_webhook(url: str, data: Dict[str, Any]) -> bool:
    """🔗 Envoie un webhook à une URL spécifiée."""
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=data, headers=headers)
        response.raise_for_status()  # Vérifie si la requête a échoué
        logger.info(f"✅ Webhook envoyé avec succès à {url}")
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Erreur lors de l’envoi du webhook : {e}")
        return False


def trigger_webhook(event_name: str, payload: Dict[str, Any], webhook_url: str) -> bool:
    """⚡ Déclenche un webhook basé sur un événement donné et une charge utile."""
    event_data = {
        "event": event_name,
        "data": payload,
        "timestamp": int(time.time())  # Ajouter un timestamp pour la traçabilité
    }
    
    # Envoi du webhook
    return send_webhook(webhook_url, event_data)


def example_trigger():
    """🛠️ Exemple de déclenchement d'un webhook."""
    event_name = "workflow_completed"
    payload = {
        "workflow_name": "urgent_processing",
        "status": "success",
        "execution_time": "2025-04-21T12:00:00"
    }
    webhook_url = "https://example.com/webhook"

    trigger_webhook(event_name, payload, webhook_url)
