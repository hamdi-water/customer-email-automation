# tests/test_integration.py

import pytest
from modules.email_manager.responder import process_email
from modules.email_manager.classifier import classify_email
from modules.email_manager.crm_integration import send_data_to_crm
from unittest.mock import patch

# ---------- Fixtures pour les données d'exemple ----------

@pytest.fixture
def mock_email_data():
    """ Fixture pour créer un email d'exemple."""
    return {
        "subject": "Demande de devis",
        "body": "Bonjour, pouvez-vous me fournir un devis pour votre produit ?",
        "sender": "client@example.com",
        "recipient": "sales@example.com",
    }

# ---------- Test d'intégration : Traitement d'un email complet ----------

def test_integration_email_classification_and_response(mock_email_data):
    """ Test d'intégration du traitement e-mail complet (classification + PDF + envoi)."""
    
    email_text = mock_email_data['body']
    sender_email = mock_email_data['sender']

    # Vérification classification
    category = classify_email(email_text)
    assert category.lower() == "devie", f"❌ Mauvaise catégorie : {category}"

    # Patch du système d’envoi pour observer les appels
    with patch("modules.email_manager.responder.send_email") as mock_send_email:
        process_email(sender_email, email_text)
        mock_send_email.assert_called_once()
        
        args, kwargs = mock_send_email.call_args
        assert args[0] == sender_email
        assert "Réponse automatique" in args[1]  # Sujet
        assert args[2] != ""  # Corps
        assert args[3].endswith(".pdf"), "❌ PDF non généré ou mal transmis"

    print("✅ Test d'intégration : Classification, PDF, réponse et envoi ok.")

# ---------- Test d'intégration : Envoi des données au CRM ----------

def test_integration_crm(mock_email_data):
    """📈 Test d'intégration avec le CRM."""
    
    crm_data = {
        "subject": mock_email_data["subject"],
        "sender": mock_email_data["sender"],
        "recipient": mock_email_data["recipient"],
        "category": "Devis"
    }

    with patch("modules.email_manager.crm_integration.send_data_to_crm") as mock_send_crm:
        send_data_to_crm(crm_data)
        mock_send_crm.assert_called_once_with(crm_data)

    print("✅ Test CRM : Données envoyées correctement.")
