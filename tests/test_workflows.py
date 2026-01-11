# tests/test_workflows.py

import os
import pytest
import yaml
from sandbox.simulate_workflow import load_workflow, simulate_workflow_execution

WORKFLOW_DIR = os.path.join(os.path.dirname(__file__), "../workflows_definitions")

@pytest.fixture
def sample_workflow_file(tmp_path):
    """🧪 Crée un fichier YAML de workflow d'exemple dans un répertoire temporaire."""
    content = {
        "name": "test_workflow",
        "steps": [
            {"name": "Téléchargement du fichier", "action": "download", "params": {"url": "http://example.com"}},
            {"name": "Extraction des données", "action": "extract", "params": {"format": "csv"}},
        ]
    }
    file_path = tmp_path / "workflow_test.yaml"
    with open(file_path, "w") as f:
        yaml.dump(content, f)
    return file_path

def test_load_workflow(sample_workflow_file):
    """📂 Vérifie que le fichier YAML de workflow peut être chargé correctement."""
    workflow_data = load_workflow(str(sample_workflow_file))
    assert workflow_data["name"] == "test_workflow"
    assert len(workflow_data["steps"]) == 2
    print("✅ Chargement du workflow réussi.")

def test_simulate_workflow_execution(sample_workflow_file):
    """🧪 Vérifie que la simulation de l'exécution du workflow fonctionne correctement."""
    workflow_data = load_workflow(str(sample_workflow_file))
    try:
        simulate_workflow_execution(workflow_data)
        assert True
        print("✅ Simulation d'exécution réussie.")
    except Exception as e:
        pytest.fail(f"❌ Échec de simulation du workflow : {e}")

def test_load_all_defined_workflows():
    """📁 Teste le chargement de tous les fichiers de workflow dans le dossier prévu."""
    for file_name in os.listdir(WORKFLOW_DIR):
        if file_name.endswith(".yaml") or file_name.endswith(".yml"):
            full_path = os.path.join(WORKFLOW_DIR, file_name)
            try:
                data = load_workflow(file_name)
                assert "name" in data and "steps" in data
                print(f"✅ Workflow '{file_name}' chargé et valide.")
            except Exception as e:
                pytest.fail(f"❌ Le fichier '{file_name}' a échoué au chargement : {e}")
