# modules/rules_engine/rules_engine.py

import json
import os
from typing import Dict, Any, List, Callable

RULES_PATH = os.path.join(os.path.dirname(__file__), "../../data/rules/rules_config.json")


def load_rules() -> List[Dict[str, Any]]:
    """📖 Charge les règles depuis un fichier JSON."""
    if not os.path.exists(RULES_PATH):
        return []

    with open(RULES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_rules(data: Dict[str, Any], rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    ⚖️ Applique une série de règles à un dictionnaire de données.
    Renvoie une liste d'actions déclenchées.
    """
    triggered_actions = []

    for rule in rules:
        condition = rule.get("condition", {})
        action = rule.get("action", {})

        field = condition.get("field")
        operator = condition.get("operator")
        value = condition.get("value")

        if evaluate_condition(data.get(field), operator, value):
            triggered_actions.append(action)

    return triggered_actions


def evaluate_condition(field_value: Any, operator: str, expected_value: Any) -> bool:
    """🔍 Évalue une condition simple."""
    try:
        if operator == "equals":
            return field_value == expected_value
        elif operator == "contains":
            return expected_value in field_value
        elif operator == "greater_than":
            return float(field_value) > float(expected_value)
        elif operator == "less_than":
            return float(field_value) < float(expected_value)
        elif operator == "not_equals":
            return field_value != expected_value
    except Exception as e:
        print(f"❌ Erreur d’évaluation de la règle : {e}")
        return False
    return False


def run_rules_engine(input_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """🏁 Point d’entrée principal du moteur de règles."""
    rules = load_rules()
    return apply_rules(input_data, rules)
