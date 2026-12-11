"""Sending an email through SMTP (the settings in config, "Email"). Standard library only.

SMTP is what every email service speaks (Brevo, Resend, Amazon SES, Postmark…), and Mailpit catches the emails on
your own computer, so changing service is only a change in .env. Sending waits for the email server: call it
from a helper thread (services/accounts.py does), never while a request waits.
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

from . import config

log = logging.getLogger("choufly.mail")


def enabled() -> bool:
    return bool(config.SMTP_HOST)


def send(to: str, subject: str, text: str, html: str | None = None) -> bool:
    """Sends one email (plain text, plus an HTML version if given). False if emails are off or it failed: the
    reason is logged, never shown to anyone."""
    if not enabled():
        log.warning("email not sent: no SMTP_HOST in .env subject=%r", subject)
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = config.MAIL_FROM, to, subject
    msg["Message-ID"] = make_msgid(domain=config.MAIL_FROM.rsplit("@", 1)[-1].strip("> "))
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        if config.SMTP_SECURITY == "ssl":
            server = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=20,
                                      context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20)
        with server:
            if config.SMTP_SECURITY == "starttls":
                server.starttls(context=ssl.create_default_context())
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:
        log.error("email not sent subject=%r error=%s: %s", subject, type(e).__name__, e)
        return False
    log.info("email sent subject=%r", subject)          # never the address or the content: they are personal
    return True
