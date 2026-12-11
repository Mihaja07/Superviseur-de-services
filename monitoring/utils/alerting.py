import smtplib
from email.mime.text import MIMEText
from database.db_manager import get_db_connection
from dotenv import load_dotenv
import os

load_dotenv()

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = os.getenv("SMTP_USER", "")       # adresse email utilisée pour envoyer les alertes
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")   # mot de passe d'application associé

if not SMTP_USER or not SMTP_PASSWORD:
    print(f"Les alertes email sont desactivés, veuillez configurer l'addresse d'envoie dans \"{os.getcwd()}\\.env\"")



def _build_message(status, service_name, host, port, protocol):
    """Construit le sujet et le corps (en français) du message d'alerte."""
    if status:
        subject = f"[Moniteur de services] {service_name} est de nouveau actif"
        state_text = "est de nouveau ACTIF"
    else:
        subject = f"[Moniteur de services] {service_name} est en panne"
        state_text = "est EN PANNE"

    body = (
        f"Bonjour,\n\n"
        f"Le service « {service_name} » {state_text}.\n\n"
        f"Protocole : {protocol}\n"
        f"Hôte : {host}\n"
        f"Port : {port}\n\n"
        f"Ceci est un message automatique envoyé par votre Moniteur de services.\n"
    )
    return subject, body


def alertUser(status, service_name, host, port, protocol):
    """Envoyer une alerte à une adresse email"""
    #Récuperation de l'email dans la base de données
    database = get_db_connection()
    email = database.get_settings_email()
    database.close()
    if not email:
        print("Erreur lors de l'envoie de l'alerte, e-mail du destinataire non configuré")
        return
    if not SMTP_USER or not SMTP_PASSWORD:
        return
    
    subject, body = _build_message(status, service_name, host, port, protocol)
    message = MIMEText(body, _charset="utf-8")
    message["Subject"] = subject
    message["From"] = SMTP_USER
    message["To"] = email

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.starttls()
            if SMTP_USER and SMTP_PASSWORD:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, [email], message.as_string())
    except Exception as e:
        print(f"Échec de l'envoi de l'alerte email pour {service_name} :", e)