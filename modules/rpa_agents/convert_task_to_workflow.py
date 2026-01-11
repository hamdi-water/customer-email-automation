import os
import json
import yaml
from datetime import datetime

TASKS_DIR = os.path.join(os.path.dirname(__file__), '../../data/tasks')
WORKFLOW_DIR = os.path.join(os.path.dirname(__file__), '../../workflows_definitions')
os.makedirs(WORKFLOW_DIR, exist_ok=True)


def convert_task_json_to_workflow_yaml(task_json_path):
    with open(task_json_path, 'r') as f:
        task_data = json.load(f)

    # Génération d’un nom de workflow
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    workflow_name = f"workflow_from_task_{timestamp}"
    yaml_path = os.path.join(WORKFLOW_DIR, f"{workflow_name}.yaml")

    # Conversion des événements en étapes
    steps = []
    for i, event in enumerate(task_data):
        if event["type"] == "mouse_click":
            steps.append({
                "step": i + 1,
                "action": "click",
                "params": {
                    "x": event["data"]["x"],
                    "y": event["data"]["y"],
                    "button": event["data"]["button"]
                }
            })
        elif event["type"] == "key_press":
            steps.append({
                "step": i + 1,
                "action": "type",
                "params": {
                    "key": event["data"]["key"]
                }
            })

    # Construction du YAML
    workflow = {
        "name": workflow_name,
        "steps": steps
    }

    # Sauvegarde
    with open(yaml_path, 'w') as f:
        yaml.dump(workflow, f, sort_keys=False, allow_unicode=True)

    print(f"✅ Workflow YAML généré : {yaml_path}")


def batch_convert_all_tasks():
    files = [f for f in os.listdir(TASKS_DIR) if f.endswith('.json')]
    for f in files:
        convert_task_json_to_workflow_yaml(os.path.join(TASKS_DIR, f))


if __name__ == "__main__":
    batch_convert_all_tasks()
