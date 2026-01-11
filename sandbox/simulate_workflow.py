import os
import yaml
from datetime import datetime
import time

# Dossier contenant les définitions des workflows
WORKFLOW_DEFINITIONS_PATH = os.path.join(os.path.dirname(__file__), "../workflows_definitions")

def load_workflow(file_name):
    """📥 Charge un workflow YAML depuis le dossier défini."""
    path = os.path.join(WORKFLOW_DEFINITIONS_PATH, file_name)
    try:
        with open(path, "r") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"Le fichier '{file_name}' n'a pas été trouvé dans {WORKFLOW_DEFINITIONS_PATH}.")
    except yaml.YAMLError as e:
        raise ValueError(f"Erreur de lecture du fichier YAML '{file_name}': {e}")

def print_step_details(step, idx):
    """Affiche les détails de chaque étape."""
    step_name = step.get("name", f"Étape {idx}")
    action = step.get("action", "inconnue")
    params = step.get("params", {})
    print(f"➡️  Étape {idx}: {step_name}")
    print(f"   🛠️ Action simulée : {action}")
    print(f"   🔧 Paramètres : {params}")

def simulate_step_execution(step, idx):
    """Simule l'exécution d'une étape avec un délai."""
    step_name = step.get("name", f"Étape {idx}")
    print(f"Simulation de l'étape {step_name}...")
    # Simulation d'un délai pour chaque étape (1 seconde)
    time.sleep(1)

def simulate_workflow_execution(workflow_data):
    """🎭 Simule l'exécution d'un workflow étape par étape."""
    print(f"\n🔧 Simulation du workflow : {workflow_data['name']}")
    print(f"🕒 Date : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("📋 Étapes :\n")

    total_steps = len(workflow_data.get("steps", []))
    if total_steps == 0:
        print("⚠️ Aucun étape dans ce workflow.")
        return

    for idx, step in enumerate(workflow_data.get("steps", []), start=1):
        print_step_details(step, idx)
        simulate_step_execution(step, idx)
        progress = (idx / total_steps) * 100
        print(f"🔄 Progression : {progress:.2f}%")
        print("-" * 30)

    print("✅ Simulation terminée. Aucune action réelle n'a été effectuée.")

def simulate_from_file(file_name):
    """📄 Lance une simulation depuis un fichier YAML donné."""
    try:
        workflow_data = load_workflow(file_name)
        simulate_workflow_execution(workflow_data)
    except Exception as e:
        print(f"❌ Erreur lors de la simulation : {e}")

def list_workflows():
    """Affiche la liste des workflows disponibles dans le dossier."""
    print("🔍 Fichiers disponibles :")
    workflows = []
    for file in os.listdir(WORKFLOW_DEFINITIONS_PATH):
        if file.endswith(".yaml") or file.endswith(".yml"):
            workflows.append(file)
            print(f"  - {file}")
    return workflows

def main():
    """Point d'entrée principal pour la simulation."""
    workflows = list_workflows()

    if not workflows:
        print("⚠️ Aucun fichier workflow YAML disponible.")
        return

    selected = input("\n👉 Entrez le nom du fichier à simuler : ").strip()
    if selected not in workflows:
        print(f"❌ Le fichier '{selected}' n'est pas disponible. Veuillez entrer un fichier valide.")
        return

    simulate_from_file(selected)

if __name__ == "__main__":
    main()
