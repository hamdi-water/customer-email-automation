import re
import numpy as np
from typing import List, Dict, Optional
import logging
from sklearn.cluster import KMeans

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 🧠 Recherche de motifs spécifiques dans les données extraites des e-mails
def find_patterns_in_email(text: str) -> Dict[str, Optional[str]]:
    """
    📥 Recherche des motifs spécifiques dans le texte extrait d'un e-mail.
    Extrait le nom du client, l'adresse e-mail, la commande, et le montant.
    :param text: Texte de l'e-mail à analyser.
    :return: Dictionnaire des correspondances trouvées.
    """
    logger.info("🔍 Recherche des motifs dans l'e-mail...")

    # Recherche du nom du client
    name = re.search(r"(?:nom|client)\s*[:\-\s]*([A-Za-z\s]+)", text, re.IGNORECASE)
    
    # Recherche de l'adresse e-mail
    email = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    
    # Recherche du numéro de commande
    order_id = re.search(r"(?:commande|order)\s*#?\s*[:\-]?\s*(\w+)", text, re.IGNORECASE)
    
    # Recherche du montant (y compris les valeurs avec des virgules et des points)
    amount = re.search(r"(?:montant|total|amount)\s*[:\-]?\s*([\d,\.]+)", text, re.IGNORECASE)
    
    # Recherche de la date de commande (format classique)
    date = re.search(r"(?:date)\s*[:\-]?\s*(\d{1,2}[-/]\d{1,2}[-/]\d{4})", text, re.IGNORECASE)
    
    extracted_data = {
        "client_name": name.group(1).strip() if name else None,
        "email": email.group(0) if email else None,
        "order_id": order_id.group(1).strip() if order_id else None,
        "amount": amount.group(1).replace(",", ".") if amount else None,
        "order_date": date.group(1) if date else None,
    }

    logger.info(f"📦 Données extraites : {extracted_data}")
    return extracted_data

# 🧩 Analyse des données pour identifier des motifs récurrents dans des séries de valeurs numériques (par exemple, montant, fréquence des commandes)
def analyze_recurrent_patterns(data: np.ndarray, threshold: float = 0.7) -> List[int]:
    """
    📊 Détecte des motifs récurrents dans des données numériques, comme les montants des commandes.
    :param data: Données à analyser (par exemple, montant des commandes).
    :param threshold: Seuil de similarité pour détecter les motifs récurrents.
    :return: Liste des indices des motifs récurrents.
    """
    logger.info(f"🔍 Détection des motifs récurrents avec un seuil de {threshold}...")
    recurrent_patterns = []

    # Comparaison des valeurs successives pour identifier des motifs récurrents
    for i in range(1, len(data)):
        if abs(data[i] - data[i - 1]) < threshold:
            recurrent_patterns.append(i)

    logger.info(f"🔁 Motifs récurrents détectés aux indices : {recurrent_patterns}")
    return recurrent_patterns

# 📦 Détection de clusters dans les données de type numérique (ex : montants, fréquences)
def cluster_data(data: np.ndarray, n_clusters: int = 3) -> Dict[str, Optional[np.ndarray]]:
    """
    📊 Application de l'algorithme KMeans pour détecter des clusters dans les données numériques (par exemple, montants similaires).
    :param data: Données à analyser (par exemple, montants des commandes).
    :param n_clusters: Nombre de clusters à générer.
    :return: Dictionnaire avec les résultats du clustering (centroids et labels).
    """
    logger.info(f"🔍 Application de KMeans avec {n_clusters} clusters sur les données...")
    
    kmeans = KMeans(n_clusters=n_clusters, random_state=42)
    clusters = kmeans.fit_predict(data)
    
    logger.info(f"📊 Résultats du clustering : {clusters}")

    # Retourne les centroids et les labels
    return {"centroids": kmeans.cluster_centers_, "labels": clusters}

# 🧩 Fonction principale d'analyse des motifs dans les données extraites
def process_email_data(email_text: str, numerical_data: np.ndarray) -> Dict[str, any]:
    """
    📥 Lance une analyse complète : recherche de motifs dans l'e-mail et analyse de données numériques associées.
    :param email_text: Texte brut de l'e-mail à analyser.
    :param numerical_data: Données numériques associées (ex : montants des commandes).
    :return: Dictionnaire avec les résultats de l'analyse.
    """
    # Étape 1 : Recherche des motifs dans l'e-mail
    found_patterns = find_patterns_in_email(email_text)
    
    # Étape 2 : Analyse des motifs récurrents dans les données numériques
    recurrent_patterns = analyze_recurrent_patterns(numerical_data)

    # Étape 3 : Clustering des données numériques
    clustering_results = cluster_data(numerical_data)

    return {
        "email_patterns": found_patterns,
        "recurrent_patterns": recurrent_patterns,
        "clustering_results": clustering_results
    }

# 🧠 Exemple d'utilisation avec des données d'e-mails et de montants
if __name__ == "__main__":
    # Exemple de texte extrait d'un e-mail
    email_text = """
    Bonjour,

    Nom du client : Youssef Hamdi
    E-mail : youssef.hamdi@example.com
    Commande n° 12345
    Montant de la commande : 250,50 €
    Date de la commande : 20/04/2025

    Merci.
    """
    
    # Exemple de données numériques associées (par exemple, montants des commandes)
    numerical_data = np.array([250.50, 300.00, 250.00, 310.00, 300.50, 250.25])

    # Lancement de l'analyse
    analysis_results = process_email_data(email_text, numerical_data)

    # Affichage des résultats
    print(f"Résultats de l'analyse : {analysis_results}")
