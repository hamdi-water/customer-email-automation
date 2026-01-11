import pandas as pd
import numpy as np
import logging
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score
from typing import List, Dict, Any

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 🧠 Prédiction des tendances sur données structurées (DataFrame)
def predict_trends(data: pd.DataFrame, target_column: str) -> Dict[str, Any]:
    """
    📊 Prédiction des tendances sur les données numériques.
    :param data: Données d'entraînement sous forme de DataFrame.
    :param target_column: Colonne cible pour la prédiction (ex : montant).
    :return: Résultats de la prédiction.
    """
    logger.info("🔍 Préparation des données pour l'entraînement du modèle...")

    # Suppression des colonnes non numériques
    X = data.select_dtypes(include=[np.number]).drop(columns=[target_column])
    y = data[target_column]

    # Vérification
    if X.empty:
        logger.error("❌ Aucune feature numérique disponible pour l'entraînement.")
        return {}

    # Division des données en train/test
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    # Modèle de régression
    model = LinearRegression()
    model.fit(X_train, y_train)

    # Prédiction
    y_pred = model.predict(X_test)

    # Évaluation
    mse = mean_squared_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)

    logger.info(f"📊 Résultats du modèle : MSE = {mse}, R² = {r2}")

    return {
        "model": model,
        "mse": mse,
        "r2": r2,
        "predictions": y_pred.tolist(),
        "actual_values": y_test.tolist()
    }

# 🧠 Prédiction rapide basée sur du texte OCR
def predict_outcome(text: str) -> str:
    """
    🧠 Analyse un texte et prédit l'issue ou la catégorie principale.
    :param text: Texte extrait d'un PDF par OCR.
    :return: Catégorie prédite ou action suggérée.
    """
    text = text.lower()
    logger.info("🔎 Analyse du texte OCR pour prédiction rapide...")

    if any(keyword in text for keyword in ["urgent", "immédiat", "asap", "urgence"]):
        return "⚡ Priorité haute"
    elif any(keyword in text for keyword in ["facture", "paiement", "montant dû"]):
        return "💰 Facturation"
    elif any(keyword in text for keyword in ["commande", "produit", "achat", "référence"]):
        return "📦 Commande client"
    elif any(keyword in text for keyword in ["réclamation", "problème", "défectueux", "retour"]):
        return "❗ Réclamation client"
    elif any(keyword in text for keyword in ["devis", "proposition", "offre"]):
        return "📄 Devis/Offre commerciale"
    else:
        return "📋 Autre (analyse manuelle nécessaire)"

# Exemple si le fichier est exécuté directement
if __name__ == "__main__":
    # Exemple pour predict_trends
    data = pd.DataFrame({
        'order_id': [101, 102, 103, 104, 105, 106],
        'quantity': [1, 2, 1, 3, 2, 1],
        'unit_price': [50, 75, 60, 30, 45, 70],
        'total_amount': [50, 150, 60, 90, 90, 70]
    })

    results = predict_trends(data, target_column='total_amount')

    print("Résultats de la prédiction :")
    print(f"MSE : {results.get('mse')}")
    print(f"R² : {results.get('r2')}")
    print("Prédictions :")
    print(results.get('predictions'))
    print("Valeurs réelles :")
    print(results.get('actual_values'))

    # Exemple pour predict_outcome
    sample_text = "Bonjour, je souhaite passer une commande urgente pour nos produits de référence X123."
    outcome = predict_outcome(sample_text)
    print("\nCatégorie prédite :", outcome)
