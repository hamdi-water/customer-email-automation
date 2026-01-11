# websocket/server.py

import socketio
from flask import Flask

# Serveur Socket.IO
sio = socketio.Server(cors_allowed_origins="*")
app = Flask(__name__)
app.wsgi_app = socketio.WSGIApp(sio, app.wsgi_app)

connected_users = set()

@sio.event
def connect(sid, environ):
    print(f"🔌 Client connecté : {sid}")
    connected_users.add(sid)

@sio.event
def disconnect(sid):
    print(f"❌ Client déconnecté : {sid}")
    connected_users.discard(sid)

@sio.event
def send_notification(sid, data):
    print(f"📢 Notification reçue de {sid} : {data}")
    # Rediffuser à tous les clients connectés
    for user_sid in connected_users:
        sio.emit("receive_notification", data, to=user_sid)

# Méthode utilitaire appelée depuis d'autres modules pour envoyer une notif
def notify_user(message: str):
    data = {"message": message}
    print(f"🚀 Envoi de notification à {len(connected_users)} client(s) : {data}")
    for sid in connected_users:
        sio.emit("receive_notification", data, to=sid)

# Lancer le serveur Flask+SocketIO
if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000)
