import imaplib
import email
from email.header import decode_header
import re
import unicodedata
from typing import List, Dict, Any, Optional, Union
from datetime import datetime
import uuid
import smtplib
from email.message import EmailMessage

class EmailConnectionError(Exception):
    pass

class EmailParsingError(Exception):
    pass

class EmailSessionError(Exception):
    pass

def clean_text(text: str) -> str:
    if not text:
        return ""
    return unicodedata.normalize("NFKD", text).encode('ASCII', 'ignore').decode('ASCII')

class EmailSession:
    def __init__(self, email_account: str, email_password: str, imap_server: Optional[str] = None):
        self.email_account = email_account
        self.email_password = email_password
        self.imap_server = imap_server
        self.mail: Optional[imaplib.IMAP4_SSL] = None

    def connect(self):
        if not self.imap_server:
            if self.email_account.endswith("@gmail.com"):
                self.imap_server = "imap.gmail.com"
            elif self.email_account.endswith("@outlook.com") or self.email_account.endswith("@hotmail.com"):
                self.imap_server = "outlook.office365.com"
            else:
                raise ValueError("Fournisseur inconnu. Merci de fournir le serveur IMAP.")
        try:
            self.mail = imaplib.IMAP4_SSL(self.imap_server, 993)
            self.mail.login(self.email_account, self.email_password)
            print(f"📢 Connecté à {self.imap_server} avec succès.")
        except imaplib.IMAP4.error as e:
            raise EmailConnectionError(f"Erreur de connexion IMAP : {e}")
        except Exception as e:
            raise EmailConnectionError(f"Erreur de connexion : {e}")

    def get_mail(self) -> imaplib.IMAP4_SSL:
        if not self.mail:
            raise EmailSessionError("La session IMAP n'a pas été établie.")
        return self.mail

    def logout(self):
        if self.mail:
            try:
                self.mail.logout()
            finally:
                self.mail = None
                print("📢 Déconnecté de la boîte mail.")

def parse_email(raw_email: bytes) -> Dict[str, Any]:
    try:
        msg = email.message_from_bytes(raw_email)

        subject, encoding = decode_header(msg.get("Subject", ""))[0]
        if isinstance(subject, bytes):
            subject = subject.decode(encoding or "utf-8", errors="ignore")
        subject = clean_text(subject)

        from_ = msg.get("From", "")
        sender = re.findall(r'<(.*?)>', from_)
        sender_email = sender[0] if sender else clean_text(from_)

        body = ""
        attachments: List[Dict[str, Any]] = []

        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                disposition = str(part.get("Content-Disposition", ""))
                if content_type == "text/plain" and "attachment" not in disposition:
                    charset = part.get_content_charset() or "utf-8"
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, bytes):
                        body += payload.decode(charset, errors="ignore")
                elif "attachment" in disposition:
                    filename = part.get_filename()
                    if filename:
                        content = part.get_payload(decode=True)
                        attachments.append({
                            "filename": clean_text(filename),
                            "content": content
                        })
        else:
            charset = msg.get_content_charset() or "utf-8"
            payload = msg.get_payload(decode=True)
            if isinstance(payload, bytes):
                body = payload.decode(charset, errors="ignore")

        body = clean_text(body.strip())

        if not subject and not body:
            raise EmailParsingError("Email sans sujet ni contenu.")

        return {
            "id": str(uuid.uuid4()),
            "subject": subject,
            "from": sender_email,
            "body": body,
            "attachments": attachments,
            "date": msg.get("Date"),
            "received_at": datetime.utcnow()
        }

    except Exception as e:
        raise EmailParsingError(f"Erreur pendant le parsing d'un email : {e}")

def fetch_unread_emails(email_session: EmailSession, limit: int = 10, offset: int = 0) -> List[Dict[str, Any]]:
    """
    Récupère les e-mails non lus avec reconnexion automatique et skip des messages
    que parse_email n'a pas pu transformer en dict.
    """
    # Assurer la connexion
    try:
        mail = email_session.get_mail()
    except EmailSessionError:
        email_session.connect()
        mail = email_session.get_mail()

    # Sélection de la boîte
    try:
        mail.select('INBOX')
    except imaplib.IMAP4.abort:
        email_session.connect()
        mail = email_session.get_mail()
        mail.select('INBOX')

    # Recherche des messages non lus
    try:
        status, data = mail.search('UTF-8', 'UNSEEN')
    except imaplib.IMAP4.abort:
        email_session.connect()
        mail = email_session.get_mail()
        mail.select('INBOX')
        status, data = mail.search('UTF-8', 'UNSEEN')

    if status != 'OK' or not data or not isinstance(data, list) or not data[0]:
        return []

    all_ids = data[0].split()
    start = max(len(all_ids) - offset - limit, 0)
    end = len(all_ids) - offset
    selected_ids = all_ids[start:end]

    emails: List[Dict[str, Any]] = []
    for eid in selected_ids:
        try:
            status, msg_data = mail.fetch(eid, '(RFC822)')
        except imaplib.IMAP4.abort:
            email_session.connect()
            mail = email_session.get_mail()
            mail.select('INBOX')
            status, msg_data = mail.fetch(eid, '(RFC822)')

        if status != 'OK' or not msg_data or not msg_data[0]:
            continue

        raw_email = msg_data[0][1]
        try:
            parsed = parse_email(raw_email)
        except EmailParsingError as e:
            print(f"⚠️ Parsing error pour l'UID {eid}: {e}")
            continue

        if parsed is None:
            continue

        parsed['imap_id'] = eid.decode() if isinstance(eid, bytes) else str(eid)
        mail.store(eid, '+FLAGS', '\\Seen')
        emails.append(parsed)

    return emails

def mark_as_read(email_session: EmailSession, email_id: Union[bytes, str]):
    try:
        mail = email_session.get_mail()
        mail.select('INBOX')
        mail.store(email_id, '+FLAGS', '\\Seen')
    except Exception as e:
        print(f"Impossible de marquer l'email {email_id} comme lu : {e}")

def send_real_email_reply(to: str, subject: str, body: str, attachments: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    sender = "hamdizayen9@gmail.com"
    pwd    = "yqqo sfoc fobq cftk"
    server = "smtp.gmail.com"
    port   = 587

    msg = EmailMessage()
    msg["From"]    = sender
    msg["To"]      = to
    msg["Subject"] = subject
    msg.set_content(body)

    for att in attachments or []:
        mtype, subtype = att.get("mimetype", "application/octet-stream").split("/", 1)
        msg.add_attachment(att["content"], maintype=mtype, subtype=subtype, filename=att.get("filename"))

    with smtplib.SMTP(server, port) as s:
        s.starttls()
        s.login(sender, pwd)
        result = s.send_message(msg)
    return result  # {} si OK
