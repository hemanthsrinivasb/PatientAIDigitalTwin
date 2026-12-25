"""Email over SMTP with TLS."""
import smtplib
import ssl
from email.message import EmailMessage as Mail

from app.core import config


def configured():
    return bool(config.SMTP_HOST and config.SMTP_FROM)


def send(recipient, subject, body):
    mail = Mail()
    mail["From"], mail["To"], mail["Subject"] = config.SMTP_FROM, recipient, subject
    mail.set_content(body)
    context = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        client = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=30, context=context)
    else:
        client = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30)
    with client:
        if config.SMTP_PORT != 465:
            client.starttls(context=context)
        if config.SMTP_USER:
            client.login(config.SMTP_USER, config.SMTP_PASSWORD)
        client.send_message(mail)
