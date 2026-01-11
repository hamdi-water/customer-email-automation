import smtplib
from email.message import EmailMessage

def send_email_code(to_email: str, code: int):
    """
    Envoie un code 2FA par email via SMTP Gmail avec une configuration correcte.
    """

    # Paramètres SMTP Gmail
    SMTP_SERVER = "smtp.gmail.com"
    SMTP_PORT = 587
    SMTP_USERNAME = "..."  # email Gmail
    SMTP_PASSWORD = "k"  # Mot de passe d'application Gmail

    # Construction du message
    msg = EmailMessage()
    msg["Subject"] = "🔐 Code de vérification RPA"
    msg["From"] = f"RPA Platform <{SMTP_USERNAME}>"
    msg["To"] = to_email
    msg.set_content(f""" 
    Bonjour, 

    Voici votre code de vérification :

    ✅ Code : {code}

    Ce code est à usage unique.

    Cordialement,

    RPA Platform
    """)

    # Envoi sécurisé
    try:
        # Connexion au serveur SMTP de Gmail
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as smtp:
            # Sécurisation de la connexion avec TLS
            smtp.starttls()
            # Authentification avec l'email et le mot de passe d'application
            smtp.login(SMTP_USERNAME, SMTP_PASSWORD)
            # Envoi du message
            smtp.send_message(msg)
            print("✅ Email envoyé avec succès.")
    except smtplib.SMTPAuthenticationError:
        print("❌ Erreur d'authentification : Assure-toi d'utiliser un mot de passe d'application valide.")
    except smtplib.SMTPException as e:
        print(f"❌ Erreur SMTP : {e}")
    except Exception as e:
        print(f"❌ Erreur inattendue lors de l'envoi de l'email : {e}")
