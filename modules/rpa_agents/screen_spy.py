import os
import time
import base64
import tempfile
import logging
from datetime import datetime
from PIL import ImageGrab, Image, ImageDraw
import cv2
import numpy as np
import threading

import pygetwindow as gw
from pywinauto import Application

# Initialisation du logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def capture_screen(save=False, to_base64=False, format="PNG"):
    try:
        img = ImageGrab.grab()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = os.path.join(tempfile.gettempdir(), f"screenshot_{timestamp}.{format.lower()}")

        if save:
            img.save(file_path, format=format)
            logger.info(f"💾 Capture sauvegardée dans : {file_path}")

        if to_base64:
            with tempfile.SpooledTemporaryFile() as buffered:
                img.save(buffered, format=format)
                buffered.seek(0)
                b64 = base64.b64encode(buffered.read()).decode("utf-8")
                return b64

        return img

    except Exception as e:
        logger.error(f"❌ Erreur lors de la capture d’écran : {e}")
        return None

def detect_changes(delay=5, sensitivity=30):
    try:
        logger.info("⏳ Capture initiale...")
        img1 = ImageGrab.grab()
        time.sleep(delay)
        logger.info("📸 Capture suivante après délai...")
        img2 = ImageGrab.grab()

        img1_np = np.array(img1.convert("RGB"))
        img2_np = np.array(img2.convert("RGB"))

        diff = cv2.absdiff(img1_np, img2_np)
        gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, sensitivity, 255, cv2.THRESH_BINARY)

        change_pixels = cv2.countNonZero(thresh)
        if change_pixels > 0:
            logger.warning(f"⚠️ Changement détecté ({change_pixels} pixels modifiés)")
            return True
        else:
            logger.info("✅ Aucun changement significatif détecté.")
            return False

    except Exception as e:
        logger.error(f"❌ Erreur lors de la détection de changement : {e}")
        return False

def save_screenshot_to_path(path, format="PNG"):
    try:
        img = ImageGrab.grab()
        img.save(path, format=format)
        logger.info(f"✅ Capture enregistrée dans : {path}")
    except Exception as e:
        logger.error(f"❌ Erreur lors de la sauvegarde de la capture : {e}")

# ============ NOUVELLES FONCTIONS ============

def start_spy(window_title=None, interval=2, duration=10, sensitivity=30):
    """
    🕵️‍♂️ Lance l'espionnage d'une fenêtre spécifique.

    Args:
        window_title (str): Titre (ou partie) de la fenêtre à surveiller.
        interval (int): Délai entre captures.
        duration (int): Durée d’espionnage en secondes.
        sensitivity (int): Seuil de sensibilité pour les pixels.
    """
    logger.info("🎯 Démarrage de la surveillance de fenêtre...")

    def spy_loop():
        try:
            target = None
            for w in gw.getWindowsWithTitle(window_title):
                if w.isVisible:
                    target = w
                    break

            if not target:
                logger.error(f"❌ Fenêtre non trouvée pour le titre : '{window_title}'")
                return

            # Mise au premier plan
            target.activate()
            bbox = (target.left, target.top, target.right, target.bottom)
            logger.info(f"📐 Fenêtre ciblée : {target.title} | Zone : {bbox}")

            end_time = time.time() + duration
            last_img = None

            while time.time() < end_time:
                img = ImageGrab.grab(bbox=bbox)

                if last_img:
                    diff = cv2.absdiff(np.array(img), np.array(last_img))
                    gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, sensitivity, 255, cv2.THRESH_BINARY)
                    changes = cv2.countNonZero(thresh)

                    if changes > 500:
                        logger.info(f"🔍 Changement détecté dans '{target.title}' ({changes} pixels)")

                last_img = img
                time.sleep(interval)

            logger.info("🛑 Espionnage terminé.")

        except Exception as e:
            logger.error(f"❌ Erreur dans start_spy : {e}")

    threading.Thread(target=spy_loop, daemon=True).start()


def highlight_element(selector, duration=2):
    """
    ✨ Simule la mise en évidence d'un élément à l'écran en dessinant un rectangle.

    Args:
        selector (dict): Ex: {"x":100, "y":100, "w":200, "h":100}
        duration (int): Durée d’affichage (secondes)
    """
    try:
        img = ImageGrab.grab()
        draw = ImageDraw.Draw(img)

        x, y = selector["x"], selector["y"]
        w, h = selector["w"], selector["h"]
        draw.rectangle([x, y, x + w, y + h], outline="red", width=5)

        path = os.path.join(tempfile.gettempdir(), "highlighted.png")
        img.save(path)
        img.show()

        logger.info(f"📍 Élément surligné sauvegardé dans {path}")
        time.sleep(duration)

    except Exception as e:
        logger.error(f"❌ Erreur lors de la mise en évidence : {e}")
def extract_controls(window_title, backend="uia"):
    """
    🧱 Extrait les contrôles (boutons, champs, etc.) d'une fenêtre par titre.
    
    Args:
        window_title (str): Titre ou expression régulière de la fenêtre cible.
        backend (str): Backend utilisé (uia = moderne, win32 = legacy).

    Returns:
        list[dict]: Liste d'informations sur les contrôles.
    """
    if Application is None:
        logger.warning("⚠️ extract_controls nécessite 'pywinauto'")
        return []

    try:
        app = Application(backend=backend).connect(title_re=window_title)
        dlg = app.window(title_re=window_title)
        dlg.set_focus()

        controls = dlg.descendants()
        results = []
        for ctrl in controls:
            try:
                props = {
                    "control_type": ctrl.friendly_class_name(),
                    "name": ctrl.window_text(),
                    "automation_id": ctrl.element_info.automation_id,
                    "rectangle": str(ctrl.rectangle()),
                    "is_visible": ctrl.is_visible(),
                    "is_enabled": ctrl.is_enabled()
                }
                results.append(props)
            except Exception as e:
                logger.warning(f"⚠️ Contrôle inaccessible : {e}")

        logger.info(f"🧠 {len(results)} contrôles extraits depuis la fenêtre : {window_title}")
        return results

    except Exception as e:
        logger.error(f"❌ Erreur lors de l'extraction des contrôles : {e}")
        return []
