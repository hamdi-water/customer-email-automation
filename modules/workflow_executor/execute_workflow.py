# modules/workflow_executor/execute_workflow.py

import time
import logging
from typing import List, Dict, Any
from modules.rpa_agents.automation_agent import AutomationAgent
from modules.rpa_agents.screen_spy import capture_screen
from modules.webhooks.webhook_trigger import trigger_webhook
from threading import Thread

# Initialiser le logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Créer une instance unique de l’agent d’automatisation
automation_agent = AutomationAgent()

def execute_step(step: Dict[str, Any]) -> bool:
    """Exécute une étape du workflow avec gestion de condition et de boucle."""
    step_type = step.get("type")
    condition = step.get("condition", None)
    logger.info(f"🔸 Exécution de l'étape : {step['name']}")

    # Si une condition est définie et non remplie, ignorer l'étape
    if condition and not evaluate_condition(condition):
        logger.info(f"🛑 Condition non remplie pour l'étape {step['name']}. Étape ignorée.")
        return True

    try:
        if step_type == "click":
            automation_agent.click(step["target"])
        elif step_type == "type":
            automation_agent.type(step["target"], step["value"])
        elif step_type == "copy":
            automation_agent.copy(step["target"])
        elif step_type == "paste":
            automation_agent.paste(step["target"], step["value"])
        elif step_type == "capture":
            capture_screen(step["target"])
        else:
            logger.error(f"❓ Type d'étape inconnu : {step_type}")
            return False
        return True
    except Exception as e:
        logger.error(f"❌ Erreur lors de l'exécution de l'étape {step['name']} : {e}")
        return False


def evaluate_condition(condition: str) -> bool:
    """Évalue dynamiquement une condition du workflow."""
    try:
        # Exemple fictif, à adapter selon ton système réel
        if condition == "step_1_status == 'success'":
            return True
        return False
    except Exception as e:
        logger.error(f"❌ Erreur d'évaluation de la condition : {condition} : {e}")
        return False


def execute_workflow(workflow_data: Dict[str, Any]) -> bool:
    """Exécute tout le workflow avec gestion des webhooks, conditions, répétitions, etc."""
    workflow_name = workflow_data.get("name")
    steps = workflow_data.get("steps", [])
    webhook_url = workflow_data.get("webhook_url")

    logger.info(f"🚀 Démarrage du workflow '{workflow_name}'")

    if webhook_url:
        trigger_webhook("workflow_started", {"workflow_name": workflow_name}, webhook_url)

    for step in steps:
        success = execute_step(step)
        if not success:
            logger.error(f"⚠️ Échec à l'étape : {step['name']}")
            if webhook_url:
                trigger_webhook("workflow_failed", {"workflow_name": workflow_name, "failed_step": step['name']}, webhook_url)
            return False

        loop_count = step.get("loop_count", 1)
        for _ in range(loop_count - 1):
            logger.info(f"🔁 Répétition de l'étape : {step['name']}")
            if not execute_step(step):
                logger.warning(f"⚠️ Échec lors de la répétition de l'étape {step['name']}")
                break

        time.sleep(1)

    if webhook_url:
        trigger_webhook("workflow_completed", {"workflow_name": workflow_name, "status": "success"}, webhook_url)

    logger.info(f"✅ Workflow '{workflow_name}' exécuté avec succès.")
    return True


def execute_workflow_parallel(steps: List[Dict[str, Any]]) -> bool:
    """Exécute certaines étapes du workflow en parallèle (si demandé)."""
    threads = []
    for step in steps:
        if step.get("parallel", False):
            thread = Thread(target=execute_step, args=(step,))
            thread.start()
            threads.append(thread)
        else:
            if not execute_step(step):
                return False

    for thread in threads:
        thread.join()

    return True
