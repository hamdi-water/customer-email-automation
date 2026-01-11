# tests/test_classifier.py

import pytest
from modules.email_manager.classifier import classify_email
from sklearn.datasets import load_files
import os

# ---------- Setup pour les tests ----------

# Chargement d'un jeu de données d'exemple (ici 20 Newsgroups)
@pytest.fixture
def sample_data():
    """ Fixture pour charger un jeu de données d'exemple."""
    data = load_files(os.path.join(os.path.dirname(__file__), "../data/email_dataset"))
    return data

# ---------- Test de classification ----------

def test_classify_email_with_valid_input(sample_data):
    """ Teste la fonction de classification avec un ensemble de données valide."""
    email = sample_data.data[0]  # Prendre le premier email
    category = classify_email(email)  # Fonction à tester

    # Vérifie que la catégorie retournée est dans les catégories attendues
    assert category in sample_data.target_names
    print(f"✅ Classification réussie : {category}")


def test_classify_email_with_invalid_input():
    """❌ Teste le comportement de la fonction avec des entrées invalides (par exemple, email vide)."""
    email = ""
    category = classify_email(email)
    assert category is None  # On s'attend à ce que la fonction retourne None ou une gestion de l'erreur
    print("✅ Gestion des entrées invalides réussie.")


def test_classifier_accuracy(sample_data):
    """ Vérifie l'exactitude du classificateur."""
    correct_predictions = 0
    total_predictions = len(sample_data.data)

    for email, true_label in zip(sample_data.data, sample_data.target):
        predicted_label = classify_email(email)
        if predicted_label == sample_data.target_names[true_label]:
            correct_predictions += 1

    accuracy = correct_predictions / total_predictions
    assert accuracy > 0.85  # S'assurer que l'exactitude est supérieure à 85% par exemple
    print(f"✅ Précision du classificateur : {accuracy * 100:.2f}%")

