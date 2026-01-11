# modules/monitoring/error_insights.py

import os
import json
import pandas as pd
from collections import Counter
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(__file__), "../../logs/")
ERROR_LOG_FILE = os.path.join(LOG_DIR, "workflow_errors.json")


def load_error_logs():
    """📥 Charge les erreurs enregistrées depuis le fichier JSON."""
    if not os.path.exists(ERROR_LOG_FILE):
        print("❌ Aucun fichier de log d’erreurs trouvé.")
        return []

    with open(ERROR_LOG_FILE, "r") as file:
        try:
            return json.load(file)
        except json.JSONDecodeError:
            print("❌ Fichier de log corrompu.")
            return []


def summarize_errors(logs):
    """📊 Résume les erreurs par type, module, workflow, etc."""
    if not logs:
        return "⚠️ Aucun log d’erreur à analyser."

    df = pd.DataFrame(logs)

    summary = {
        "total_errors": len(df),
        "errors_by_type": dict(Counter(df["error_type"])),
        "errors_by_module": dict(Counter(df["module"])),
        "errors_by_workflow": dict(Counter(df["workflow_name"])),
        "most_recent": df.sort_values("timestamp", ascending=False).head(3).to_dict(orient="records")
    }

    return summary


def display_error_insights(summary):
    """🖥️ Affiche un résumé lisible des erreurs."""
    print("\n📊 Résumé des erreurs détectées :")
    print(f"➡️ Total : {summary['total_errors']} erreurs")
    print("➡️ Par type :", summary["errors_by_type"])
    print("➡️ Par module :", summary["errors_by_module"])
    print("➡️ Par workflow :", summary["errors_by_workflow"])
    print("🕒 3 erreurs les plus récentes :")
    for error in summary["most_recent"]:
        print(f"  - {error['timestamp']} | {error['workflow_name']} | {error['module']} | {error['error_type']}")


def save_error_log(workflow_name, module, error_type, error_details):
    """📝 Ajoute une erreur au fichier de log."""
    os.makedirs(LOG_DIR, exist_ok=True)

    error_entry = {
        "timestamp": datetime.now().isoformat(),
        "workflow_name": workflow_name,
        "module": module,
        "error_type": error_type,
        "details": error_details
    }

    logs = load_error_logs()
    logs.append(error_entry)

    with open(ERROR_LOG_FILE, "w") as file:
        json.dump(logs, file, indent=2)


if __name__ == "__main__":
    logs = load_error_logs()
    summary = summarize_errors(logs)
    if isinstance(summary, dict):
        display_error_insights(summary)
