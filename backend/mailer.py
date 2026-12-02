"""Sends email. Without SMTP settings it just prints the message, so development needs no mail account."""
import logging
import smtplib
from email.message import EmailMessage

from config import EMAIL_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER

log = logging.getLogger("studyos.mail")

# Tests read what would have been sent from here.
outbox: list[dict] = []


def send_email(to: str, subject: str, body: str) -> None:
    outbox.append({"to": to, "subject": subject, "body": body})
    if len(outbox) > 200:
        del outbox[:100]

    if not SMTP_HOST:
        print(f"\n===== EMAIL (not sent, no SMTP configured) =====\nTo: {to}\nSubject: {subject}\n\n{body}\n=====\n", flush=True)
        return

    message = EmailMessage()
    message["From"] = EMAIL_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(message)
    except Exception:  # a mail problem must never break signup or password reset
        log.exception("Could not send email to %s", to)
