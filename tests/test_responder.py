# tests/test_responder.py

import os
import pytest
from unittest.mock import patch, MagicMock
from modules.email_manager import responder


# ---------- Fixtures ----------
@pytest.fixture
def sample_email_content():
    return "Bonjour, j’aimerais recevoir un duplicata de ma dernière facture."


@pytest.fixture
def sample_sender():
    return "client@example.com"


# ---------- Test: Génération PDF ----------
def test_generate_pdf_facturation(sample_email_content, sample_sender):
    """ Test génération PDF pour la catégorie 'facturation'."""
    category = "facturation"
    pdf_path = responder.generate_pdf(category, sample_email_content, sample_sender)
    
    assert os.path.exists(pdf_path), "❌ Le fichier PDF n’a pas été généré"
    os.remove(pdf_path)


def test_generate_pdf_invalid_category(sample_email_content, sample_sender):
    """ Test génération PDF avec une catégorie inconnue."""
    with pytest.raises(ValueError, match="Catégorie non prise en charge"):
        responder.generate_pdf("invalide", sample_email_content, sample_sender)


# ---------- Test: Génération réponse IA ----------
@patch("modules.email_manager.responder.text_generator")
def test_generate_response(mock_text_generator, sample_email_content):
    """🧠 Test génération de réponse avec Flan-T5."""
    mock_text_generator.return_value = [{"generated_text": "Voici votre réponse."}]
    response = responder.generate_response(sample_email_content, "facturation")
    assert response == "Voici votre réponse."


# ---------- Test: Envoi d'e-mail ----------
@patch("modules.email_manager.responder.smtplib.SMTP")
def test_send_email_success(mock_smtp, sample_sender):
    """📤 Test envoi e-mail sans pièce jointe."""
    responder.send_email(sample_sender, "Sujet", "Contenu")
    instance = mock_smtp.return_value.__enter__.return_value
    instance.send_message.assert_called_once()


@patch("modules.email_manager.responder.smtplib.SMTP", side_effect=Exception("SMTP Error"))
def test_send_email_failure(mock_smtp, sample_sender):
    """❌ Test échec d'envoi d'e-mail."""
    try:
        responder.send_email(sample_sender, "Sujet", "Contenu")
    except Exception:
        pytest.fail("send_email a levé une exception au lieu de gérer l’erreur.")


# ---------- Test: Processus complet ----------
@patch("modules.email_manager.responder.send_email")
@patch("modules.email_manager.responder.generate_pdf")
@patch("modules.email_manager.responder.generate_response")
@patch("modules.email_manager.responder.classify_email")
@patch("modules.email_manager.responder.send_data_to_crm")
def test_process_email_success(mock_crm, mock_classify, mock_response, mock_pdf, mock_send_email, sample_email_content, sample_sender):
    """📦 Test complet de traitement email pour catégorie connue."""
    mock_classify.return_value = "facturation"
    mock_response.return_value = "Réponse auto"
    mock_pdf.return_value = "chemin/facture.pdf"
    
    responder.process_email(sample_sender, sample_email_content)
    
    mock_classify.assert_called_once()
    mock_crm.assert_called_once()
    mock_pdf.assert_called_once()
    mock_response.assert_called_once()
    mock_send_email.assert_called_once()


@patch("modules.email_manager.responder.send_email")
@patch("modules.email_manager.responder.classify_email")
def test_process_email_unknown_category(mock_classify, mock_send_email, sample_email_content, sample_sender):
    """↪️ Test redirection pour catégorie inconnue."""
    mock_classify.return_value = "autre"
    
    responder.process_email(sample_sender, sample_email_content)
    
    mock_send_email.assert_called_once()
    args = mock_send_email.call_args[0]
    assert args[0] == "support@entreprise.com"
    assert "Catégorie inconnue" in args[1]
