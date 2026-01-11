# modules/workflow_executor/task_scheduler.py

import time
import logging
from datetime import datetime
import schedule  # Librairie pour planifier les tâches
from threading import Thread
from modules.workflow_executor.execute_workflow import execute_workflow  # Import de la fonction pour exécuter le workflow
from crontab import CronTab  # Librairie pour gérer la planification CRON

# Configurez le logger pour le suivi des erreurs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TaskScheduler:
    def __init__(self):
        self.scheduled_jobs = []  # Liste des tâches planifiées

    def schedule_task(self, workflow_data: dict, schedule_time: str, job_name: str = "default", cron_expression: str = None) -> None:
        """Planifie un workflow pour une exécution future."""
        if cron_expression:
            logger.info(f"Planification CRON de la tâche '{job_name}' avec l'expression : {cron_expression}")
            self.schedule_cron_task(workflow_data, cron_expression, job_name)
        else:
            logger.info(f"Planification de la tâche '{job_name}' à {schedule_time}")
            # Convertir le temps de planification en format horaire
            schedule_time_obj = self.convert_to_schedule_format(schedule_time)
            if schedule_time_obj:
                schedule.every().day.at(schedule_time_obj).do(self.run_workflow, workflow_data)
                self.scheduled_jobs.append(job_name)
                logger.info(f"Tâche '{job_name}' planifiée avec succès pour {schedule_time_obj}")
            else:
                logger.error("Erreur dans la conversion du format de l'heure. La tâche n'a pas été planifiée.")
                
    def schedule_cron_task(self, workflow_data: dict, cron_expression: str, job_name: str) -> None:
        """Planifie une tâche via CRON."""
        try:
            cron = CronTab(user=True)
            job = cron.new(command=f"python {workflow_data['script_path']}", comment=job_name)
            job.setall(cron_expression)
            cron.write()
            logger.info(f"Tâche CRON '{job_name}' planifiée avec succès avec l'expression : {cron_expression}")
        except Exception as e:
            logger.error(f"Erreur lors de la planification CRON de la tâche '{job_name}': {e}")

    def convert_to_schedule_format(self, schedule_time: str) -> str:
        """Convertit une chaîne de temps en format horaire accepté par schedule."""
        try:
            time.strptime(schedule_time, "%H:%M")  # Vérifie le format
            return schedule_time
        except ValueError:
            logger.error(f"Format de temps invalide : {schedule_time}. Le format attendu est HH:MM.")
            return None

    def run_workflow(self, workflow_data: dict) -> None:
        """Exécute le workflow après avoir été planifié."""
        logger.info(f"Démarrage de l'exécution du workflow planifié.")
        try:
            success = execute_workflow(workflow_data)
            if success:
                logger.info("✅ Workflow exécuté avec succès.")
                self.send_notification(workflow_data, "succès")
            else:
                logger.error("❌ Le workflow a échoué.")
                self.send_notification(workflow_data, "échec")
        except Exception as e:
            logger.error(f"Erreur lors de l'exécution du workflow : {e}")
            self.send_notification(workflow_data, "échec")

    def send_notification(self, workflow_data: dict, status: str) -> None:
        """Envoie une notification après l'exécution du workflow."""
        # Ce peut être une notification par email, webhook, ou autre
        if status == "succès":
            logger.info(f"Notification: Le workflow '{workflow_data['name']}' a réussi.")
        else:
            logger.error(f"Notification: Le workflow '{workflow_data['name']}' a échoué.")

    def start_scheduler(self) -> None:
        """Démarre la planification des tâches."""
        logger.info("Démarrage de la planification des tâches.")
        while True:
            schedule.run_pending()  # Exécute les tâches planifiées
            time.sleep(1)  # Attendre une seconde avant de vérifier à nouveau les tâches


def schedule_workflows():
    """Crée et démarre le scheduler."""
    scheduler = TaskScheduler()

    # Exemple de données de workflow
    workflow_data = {
        "name": "Test Workflow",
        "steps": [
            {"name": "Step 1", "type": "click", "target": "#button1"},
            {"name": "Step 2", "type": "type", "target": "#input1", "value": "Test"}
        ],
        "webhook_url": "https://example.com/webhook",
        "script_path": "/path/to/your/workflow_script.py"  # Exemple de chemin vers un script à exécuter
    }

    # Planification d'un workflow avec une heure spécifique
    scheduler.schedule_task(workflow_data, "14:30", job_name="TestJob1")

    # Planification d'un workflow avec une expression CRON
    scheduler.schedule_task(workflow_data, schedule_time=None, job_name="TestJob2", cron_expression="0 14 * * *")  # Exécution tous les jours à 14:00

    # Démarre le scheduler
    scheduler.start_scheduler()
