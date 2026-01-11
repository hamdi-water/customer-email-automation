import logging
import os
from datetime import datetime

# Créer un dossier de logs si ce n'est pas déjà fait
log_dir = os.path.join(os.path.dirname(__file__), 'logs')
if not os.path.exists(log_dir):
    os.makedirs(log_dir)

# Configuration du format de log
log_format = "%(asctime)s - %(levelname)s - %(message)s"
log_filename = os.path.join(log_dir, f"rpa_logs_{datetime.utcnow().strftime('%Y-%m-%d')}.log")

# Création du logger
logger = logging.getLogger('RPA_Project')
logger.setLevel(logging.DEBUG)  # Niveau de log, peut être ajusté à INFO, WARNING, etc.

# Configuration de la gestion des logs dans un fichier
file_handler = logging.FileHandler(log_filename)
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(logging.Formatter(log_format))

# Configuration de la gestion des logs sur la console
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)  # Afficher les logs INFO et plus sur la console
console_handler.setFormatter(logging.Formatter(log_format))

# Ajouter les handlers au logger
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# Fonction pour loguer les erreurs
def log_error(message):
    logger.error(message)

# Fonction pour loguer les événements importants
def log_event(message):
    logger.info(message)

# Fonction pour loguer les événements de débogage
def log_debug(message):
    logger.debug(message)

# Fonction pour loguer les avertissements
def log_warning(message):
    logger.warning(message)

# Fonction pour loguer des informations spécifiques à un module
def log_module_event(module_name, message):
    logger.info(f"[{module_name}] {message}")

# Exemple d'utilisation dans d'autres parties du code
if __name__ == "__main__":
    log_event("Logger started successfully")
    log_debug("This is a debug message")
    log_warning("This is a warning message")
    log_error("This is an error message")
