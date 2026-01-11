import pyautogui
import time
import logging
import random
import keyboard
import os

# 📋 Config logger
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s - %(message)s')

class AutomationAgent:
    def __init__(self, name="RPA-Agent-UI"):
        self.name = name
        self.running = False
        self.actions = [
            self.move_mouse_randomly,
            self.click_if_image_found,
            self.type_text_in_field,
            self.copy_and_paste_text
        ]
        self.text_to_type = "Bonjour depuis RPA 🤖 !"
        self.image_to_find = "button.png"  # Exemple d'image (bouton à détecter)

    def start(self):
        """Lancer l'agent d'automatisation."""
        logging.info(f"🚀 {self.name} lancé.")
        self.running = True

        while self.running:
            for action in self.actions:
                action()
                time.sleep(2)  # Pause entre les actions

            if keyboard.is_pressed('esc'):
                self.stop()

    def stop(self):
        """Arrêter l'agent."""
        self.running = False
        logging.warning("🛑 Agent arrêté manuellement par l'utilisateur (ESC).")

    def move_mouse_randomly(self):
        """Déplace la souris à une position aléatoire."""
        screen_width, screen_height = pyautogui.size()
        x = random.randint(100, screen_width - 100)
        y = random.randint(100, screen_height - 100)
        pyautogui.moveTo(x, y, duration=0.7)
        logging.info(f"🖱️ Souris déplacée à ({x}, {y})")

    def click_if_image_found(self):
        """Clique sur une image spécifique à l’écran si elle est trouvée."""
        if not os.path.exists(self.image_to_find):
            logging.warning(f"❗ Image '{self.image_to_find}' introuvable sur le disque.")
            return

        location = pyautogui.locateCenterOnScreen(self.image_to_find, confidence=0.8)
        if location:
            pyautogui.click(location)
            logging.info(f"✅ Image trouvée et cliquée à {location}.")
        else:
            logging.info(f"🔍 Image '{self.image_to_find}' non détectée à l'écran.")

    def type_text_in_field(self):
        """Simule la saisie de texte."""
        pyautogui.write(self.text_to_type, interval=0.05)
        logging.info(f"⌨️ Texte saisi : {self.text_to_type}")

    def copy_and_paste_text(self):
        """Simule le copier-coller."""
        pyautogui.hotkey('ctrl', 'c')
        time.sleep(0.5)
        pyautogui.hotkey('ctrl', 'v')
        logging.info("📋 Copie/Collage effectué.")

    # 🔧 Méthodes pour le moteur de workflow
    def click(self, target: str = None):
        """Clic simulé pour une étape du workflow."""
        pyautogui.click()
        logging.info(f"🖱️ Clic simulé sur {target or 'la position actuelle'}.")

    def type(self, target: str, value: str):
        """Saisie de texte dans le champ cible."""
        pyautogui.write(value, interval=0.05)
        logging.info(f"⌨️ Texte saisi dans {target} : {value}")

    def copy(self, target: str = None):
        """Copie depuis un élément (cible fictive)."""
        pyautogui.hotkey('ctrl', 'c')
        logging.info(f"📋 Copié depuis {target or 'élément actif'}.")

    def paste(self, target: str = None, value: str = None):
        """Colle dans l'élément cible."""
        pyautogui.hotkey('ctrl', 'v')
        logging.info(f"📋 Collé dans {target or 'élément actif'}.")

# 🔁 Exécution autonome
if __name__ == "__main__":
    agent = AutomationAgent()
    agent.start()
