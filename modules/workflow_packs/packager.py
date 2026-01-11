# modules/workflow_packs/packager.py

import os
import zipfile
import shutil
from datetime import datetime

WORKFLOW_PATH = os.path.join(os.path.dirname(__file__), "../../workflows_definitions")
PACKED_OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "../../packed_workflows")

def create_workflow_package(workflow_filename: str):
    """
    📦 Crée une archive ZIP d’un workflow YAML + ressources associées.
    """
    workflow_name = os.path.splitext(workflow_filename)[0]
    workflow_file_path = os.path.join(WORKFLOW_PATH, workflow_filename)

    if not os.path.exists(workflow_file_path):
        raise FileNotFoundError(f"❌ Workflow '{workflow_filename}' introuvable.")

    # Créer le dossier de sortie s’il n'existe pas
    os.makedirs(PACKED_OUTPUT_DIR, exist_ok=True)

    # Nom de l'archive : nom_workflow_YYYYMMDD_HHMMSS.zip
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_filename = f"{workflow_name}_{timestamp}.zip"
    zip_filepath = os.path.join(PACKED_OUTPUT_DIR, zip_filename)

    with zipfile.ZipFile(zip_filepath, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(workflow_file_path, arcname=os.path.basename(workflow_file_path))

        # Optionnel : inclure un dossier de scripts spécifiques liés au workflow
        related_folder = os.path.join(WORKFLOW_PATH, workflow_name)
        if os.path.isdir(related_folder):
            for root, _, files in os.walk(related_folder):
                for file in files:
                    abs_path = os.path.join(root, file)
                    rel_path = os.path.relpath(abs_path, WORKFLOW_PATH)
                    zipf.write(abs_path, arcname=rel_path)

    print(f"✅ Workflow empaqueté avec succès : {zip_filename}")
    return zip_filepath


def unpack_workflow_package(zip_path: str, extract_to: str = None):
    """
    📂 Dépaqueter un workflow ZIP dans un répertoire spécifique.
    """
    if not os.path.exists(zip_path):
        raise FileNotFoundError("❌ Fichier ZIP introuvable.")

    if extract_to is None:
        extract_to = WORKFLOW_PATH

    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)

    print(f"📂 Archive extraite avec succès dans : {extract_to}")
