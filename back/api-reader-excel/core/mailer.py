"""Envío de correos de la aplicación (por ahora, el código para cambiar la contraseña).

- Con ``SMTP_HOST`` configurado se envía por SMTP. En desarrollo sirve
  Mailpit, que viene con Laragon: ``SMTP_HOST=127.0.0.1`` y ``SMTP_PORT=1025``;
  los correos se ven en http://127.0.0.1:8025.
- Sin ``SMTP_HOST`` el correo no sale: se guarda como ``.eml`` en
  ``SMTP_OUTBOX_DIR`` (por defecto ``outbox/`` junto a la API) y se registra
  en el log, para poder probar sin servidor de correo.
"""

import logging
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from core.config import settings
from core.exceptions import ApplicationError

logger = logging.getLogger(__name__)

API_DIR = Path(__file__).resolve().parents[1]


class MailDeliveryError(ApplicationError):
    def __init__(self) -> None:
        super().__init__(503, "No fue posible enviar el correo. Inténtalo de nuevo en unos minutos.")


def send_email(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    if not settings.SMTP_HOST:
        _save_to_outbox(message)
        return
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_STARTTLS:
                smtp.starttls()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        logger.error("No se pudo enviar el correo a %s: %s", mask_email(to), error)
        raise MailDeliveryError() from None
    logger.info("Correo enviado a %s: %s", mask_email(to), subject)


def _save_to_outbox(message: EmailMessage) -> None:
    folder = Path(settings.SMTP_OUTBOX_DIR) if settings.SMTP_OUTBOX_DIR else API_DIR / "outbox"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}.eml"
    path.write_bytes(bytes(message))
    logger.warning("SMTP_HOST no está configurado: el correo se guardó en %s", path)


def mask_email(email: str) -> str:
    """``laura@x.edu`` → ``l***@x.edu`` (para el log y los avisos)."""
    user, _, domain = email.partition("@")
    return (user[:1] + "***@" + domain) if domain else "***"
