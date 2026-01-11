import time
import json
import os
import threading
from pynput import mouse, keyboard
from collections import deque

# 📂 Dossier de sauvegarde
TASK_LOG_DIR = os.path.join(os.path.dirname(__file__), '../../data/tasks/')
os.makedirs(TASK_LOG_DIR, exist_ok=True)

# ⌛️ Fenêtre de temps pour détecter les séquences répétitives
SEQUENCE_WINDOW_SECONDS = 10

# 🧠 Mémoire tampon pour détecter les patterns
event_buffer = deque(maxlen=100)

# 🔒 Verrou pour synchronisation
lock = threading.Lock()

# 📚 Liste temporaire d’événements
event_history = []

# 🎛️ Contrôle global
agent_running = False
pattern_thread = None

def log_event(event_type, data):
    timestamp = time.time()
    event = {"type": event_type, "data": data, "timestamp": timestamp}
    with lock:
        event_buffer.append(event)
        event_history.append(event)

### 👆 MOUSE HANDLER

def on_click(x, y, button, pressed):
    if pressed:
        log_event("mouse_click", {"x": x, "y": y, "button": str(button)})

### ⌨️ KEYBOARD HANDLER

def on_press(key):
    try:
        log_event("key_press", {"key": key.char})
    except AttributeError:
        log_event("key_press", {"key": str(key)})

### 🔁 REPETITION DETECTOR

def detect_repetitive_patterns():
    print("🔎 Détection des tâches répétitives en cours...")
    while agent_running:
        with lock:
            now = time.time()
            window = [e for e in event_buffer if now - e["timestamp"] <= SEQUENCE_WINDOW_SECONDS]

        if len(window) >= 5:  # Minimum 5 actions
            save_detected_sequence(window)
            with lock:
                event_buffer.clear()
        time.sleep(2)

### 💾 SAUVEGARDE DES PATTERNS

def save_detected_sequence(sequence):
    timestamp = int(time.time())
    filename = f"task_sequence_{timestamp}.json"
    path = os.path.join(TASK_LOG_DIR, filename)
    with open(path, "w") as f:
        json.dump(sequence, f, indent=2)
    print(f"💾 Séquence répétitive sauvegardée : {filename}")

### 🚀 START & STOP AGENT

def start_task_identifier():
    global agent_running, pattern_thread
    if agent_running:
        print("⚙️ Agent déjà en cours.")
        return

    print("🎬 Agent d’identification des tâches démarré...")
    agent_running = True

    mouse_listener = mouse.Listener(on_click=on_click)
    keyboard_listener = keyboard.Listener(on_press=on_press)
    mouse_listener.start()
    keyboard_listener.start()

    pattern_thread = threading.Thread(target=detect_repetitive_patterns, daemon=True)
    pattern_thread.start()

def stop_task_identifier():
    global agent_running
    if agent_running:
        agent_running = False
        print("🛑 Agent d’identification arrêté.")
    else:
        print("ℹ️ Aucun agent en cours.")

def list_detected_sequences():
    sequences = []
    for filename in sorted(os.listdir(TASK_LOG_DIR)):
        if filename.endswith(".json"):
            path = os.path.join(TASK_LOG_DIR, filename)
            with open(path, "r") as f:
                sequences.append(json.load(f))
    return sequences
