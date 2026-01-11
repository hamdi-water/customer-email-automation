import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List

# 🔧 Logger config
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 📂 Dossier de logs des performances
MONITORING_LOG_DIR = "data/monitoring_logs"
os.makedirs(MONITORING_LOG_DIR, exist_ok=True)


def log_model_metrics(model_name: str, metrics: Dict[str, Any], context: str = "unknown") -> None:
    """
    🧾 Enregistre les métriques d’un modèle avec horodatage.
    """
    timestamp = datetime.now().isoformat()
    log_entry = {
        "timestamp": timestamp,
        "model_name": model_name,
        "context": context,
        "metrics": metrics
    }

    file_path = os.path.join(MONITORING_LOG_DIR, f"{model_name}_metrics.jsonl")
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")

    logger.info(f"📈 Métriques loggées pour {model_name} dans {file_path}")


def load_model_metrics(model_name: str) -> List[Dict[str, Any]]:
    """
    📊 Charge les métriques précédemment enregistrées pour un modèle donné.
    """
    file_path = os.path.join(MONITORING_LOG_DIR, f"{model_name}_metrics.jsonl")
    if not os.path.exists(file_path):
        logger.warning(f"❗ Aucune métrique trouvée pour {model_name}")
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
        return [json.loads(line) for line in lines]


def summarize_metrics(metrics_log: List[Dict[str, Any]]) -> Dict[str, float]:
    """
    📉 Résume les métriques enregistrées sous forme de moyennes.
    """
    if not metrics_log:
        return {}

    summed = {}
    count = len(metrics_log)

    for entry in metrics_log:
        for key, value in entry["metrics"].items():
            if isinstance(value, (int, float)):
                summed[key] = summed.get(key, 0) + value

    return {key: round(total / count, 4) for key, total in summed.items()}


# 🔧 Exemple d'utilisation
if __name__ == "__main__":
    log_model_metrics(
        model_name="email_classifier",
        context="evaluation_set_2025",
        metrics={
            "accuracy": 0.91,
            "precision": 0.88,
            "recall": 0.89,
            "f1_score": 0.885
        }
    )

    logs = load_model_metrics("email_classifier")
    summary = summarize_metrics(logs)

    print(f"📋 Résumé des performances : {summary}")
