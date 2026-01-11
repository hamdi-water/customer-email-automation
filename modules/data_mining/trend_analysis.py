import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import logging
from typing import List, Dict

# Configuration du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 🧠 Analyse des tendances des données chronologiques
def analyze_trends(data: pd.DataFrame, date_column: str, value_column: str) -> Dict[str, float]:
    """
    📊 Analyser les tendances des données chronologiques (ex : montants des commandes par mois).
    :param data: Données sous forme de DataFrame.
    :param date_column: Colonne contenant les dates (ex : 'date').
    :param value_column: Colonne contenant les valeurs à analyser (ex : 'total_amount').
    :return: Dictionnaire avec les tendances identifiées.
    """
    logger.info("🔍 Analyse des tendances des données chronologiques...")

    # Assurer que la colonne des dates est au format datetime
    data[date_column] = pd.to_datetime(data[date_column])

    # Extraction de l'année et du mois pour l'analyse mensuelle
    data['YearMonth'] = data[date_column].dt.to_period('M')

    # Groupement des données par année et mois
    trend_data = data.groupby('YearMonth')[value_column].sum().reset_index()

    # Visualisation de la tendance
    plt.figure(figsize=(10, 6))
    sns.lineplot(x='YearMonth', y=value_column, data=trend_data, marker='o')
    plt.title(f"Tendances de {value_column} par mois", fontsize=16)
    plt.xlabel('Mois', fontsize=12)
    plt.ylabel(f'{value_column} Total', fontsize=12)
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()

    # Calcul des statistiques de tendance
    trend_data['RollingMean'] = trend_data[value_column].rolling(window=3).mean()  # Moyenne mobile sur 3 mois

    # Calcul de la variation de la tendance
    trend_diff = trend_data[value_column].pct_change().mean()  # Changement moyen en pourcentage

    logger.info(f"Tendance moyenne de {value_column} : {trend_diff * 100:.2f}% par mois")

    return {
        "trend_data": trend_data,
        "average_trend_change": trend_diff,
    }

# 🧠 Exemple d'utilisation avec des données fictives
if __name__ == "__main__":
    # Exemple de données avec une colonne de dates et de montants
    data = pd.DataFrame({
        'date': ['2023-01-01', '2023-02-01', '2023-03-01', '2023-04-01', '2023-05-01', '2023-06-01'],
        'total_amount': [150, 200, 250, 300, 350, 400]
    })

    # Lancer l'analyse des tendances
    results = analyze_trends(data, date_column='date', value_column='total_amount')

    # Affichage des résultats de la tendance
    print("Résultats de l'analyse de tendance :")
    print(f"Tendance moyenne mensuelle : {results['average_trend_change'] * 100:.2f}%")
    print(f"Données de tendance par mois :")
    print(results['trend_data'])
