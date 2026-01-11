import os
import json
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from datetime import datetime

# 🔧 Définir le chemin vers les logs d’exécution
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../logs"))
EXECUTION_LOG_FILE = os.path.join(BASE_DIR, "workflow_executions.json")


def load_execution_logs():
    """📥 Charge les logs d’exécution des workflows."""
    if not os.path.exists(EXECUTION_LOG_FILE):
        print("❌ Aucun fichier d’exécution trouvé.")
        return []

    try:
        with open(EXECUTION_LOG_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError:
        print("❌ Fichier de log invalide (format JSON incorrect).")
        return []
    except Exception as e:
        print(f"❌ Erreur lors de la lecture du fichier : {e}")
        return []


def preprocess_data(logs):
    """🧹 Nettoie et prépare les données pour la heatmap."""
    df = pd.DataFrame(logs)

    if df.empty:
        print("⚠️ Aucun log exploitable.")
        return None

    required_columns = {"timestamp", "workflow_name"}
    if not required_columns.issubset(df.columns):
        print("⚠️ Colonnes manquantes dans les logs.")
        return None

    try:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        df = df.dropna(subset=["timestamp"])
        df["hour"] = df["timestamp"].dt.hour
        df["weekday"] = df["timestamp"].dt.day_name()
        return df
    except Exception as e:
        print(f"❌ Erreur de prétraitement des données : {e}")
        return None


def generate_heatmap(df, title="Carte thermique des exécutions de workflows"):
    """📊 Génère et affiche une heatmap des exécutions par jour/heure."""
    if df is None or df.empty:
        print("⚠️ Données insuffisantes pour générer la heatmap.")
        return

    try:
        pivot_table = df.pivot_table(
            index="weekday",
            columns="hour",
            values="workflow_name",
            aggfunc="count",
            fill_value=0
        )

        if pivot_table.empty or pivot_table.isnull().all().all():
            print("⚠️ Aucune donnée exploitable dans la heatmap (pivot_table vide ou NaN).")
            return

        ordered_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        pivot_table = pivot_table.reindex(ordered_days)

        fig, ax = plt.subplots(figsize=(14, 6))
        sns.heatmap(pivot_table, cmap="YlOrRd", linewidths=.5, annot=True, fmt="d", ax=ax)
        ax.set_title(title)
        ax.set_xlabel("Heure de la journée")
        ax.set_ylabel("Jour de la semaine")
        plt.tight_layout()

        # Compatible avec ou sans Streamlit
        try:
            import streamlit as st
            st.pyplot(fig)
        except ImportError:
            plt.show()

    except Exception as e:
        print(f"❌ Erreur lors de la génération de la heatmap : {e}")


def generate_heatmap_from_logs():
    """🔁 Fonction complète : chargement, prétraitement, heatmap."""
    logs = load_execution_logs()
    df = preprocess_data(logs)
    generate_heatmap(df)


if __name__ == "__main__":
    generate_heatmap_from_logs()
