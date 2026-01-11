# tests/test_agents.py

import os
import pytest
from modules.rpa_agents import screen_spy, automation_agent, task_identifier

# ---------- Tests pour screen_spy.py ----------

def test_capture_screen():
    """ Vérifie que la capture d'écran est créée et enregistrée correctement."""
    output_path = "test_capture.png"
    screen_spy.capture_screen(output_path)
    assert os.path.exists(output_path)
    os.remove(output_path)  # Nettoyage après test


# ---------- Tests pour automation_agent.py ----------

def test_mouse_movement_simulation():
    """ Simule un mouvement de souris et valide que la fonction s'exécute sans erreur."""
    try:
        automation_agent.move_mouse(100, 100)  # Devrait simplement exécuter sans exception
    except Exception as e:
        pytest.fail(f"Erreur inattendue lors du déplacement de la souris: {e}")

def test_type_text_simulation():
    """ Simule une saisie de texte."""
    try:
        automation_agent.type_text("Test automation")
    except Exception as e:
        pytest.fail(f"Erreur inattendue lors de la saisie de texte: {e}")


# ---------- Tests pour task_identifier.py ----------

def test_identify_repetitive_tasks_on_sample():
    """ Vérifie qu’on peut identifier une tâche répétitive dans une donnée simulée."""
    tasks = [
        {"app": "Excel", "action": "open_file"},
        {"app": "Excel", "action": "open_file"},
        {"app": "Chrome", "action": "login"},
    ]
    result = task_identifier.identify_repetitive_tasks(tasks)
    assert isinstance(result, list)
    assert any(task["action"] == "open_file" for task in result)


def test_task_identifier_empty_input():
    """ Teste que l’agent gère correctement une liste vide."""
    result = task_identifier.identify_repetitive_tasks([])
    assert result == []

