import os
import pandas as pd

# 📍 Chemin absolu vers le fichier de dataset
DATASET_PATH = os.path.join(os.path.dirname(__file__), "data", "emails.xlsx")

# 📦 Fonction de chargement
def load_dataset() -> pd.DataFrame:
    try:
        if not os.path.exists(DATASET_PATH):
            raise FileNotFoundError(f"📛 Fichier introuvable : {DATASET_PATH}")
        
        # ✅ Utilisation de read_excel car le fichier est .xlsx
        df = pd.read_excel(DATASET_PATH)
        
        if df.empty:
            raise ValueError("⚠️ Le fichier est vide.")
        
        return df

    except Exception as e:
        raise RuntimeError(f"❌ Erreur dans load_dataset() : {e}")
