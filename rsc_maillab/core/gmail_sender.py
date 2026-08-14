from __future__ import annotations

import mimetypes
import smtplib
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path


class MailLabError(Exception):
    pass


def _validate_common(
    gmail_address: str,
    app_password: str,
    recipient: str,
) -> tuple[str, str]:

    gmail_address = gmail_address.strip()
    recipient = recipient.strip()

    if not gmail_address:
        raise MailLabError(
            "Debe indicar la cuenta Gmail."
        )

    if not app_password:
        raise MailLabError(
            "Debe indicar el App Password."
        )

    if not recipient:
        raise MailLabError(
            "Debe indicar un destinatario."
        )

    return gmail_address, recipient


def _apply_sender(
    message: EmailMessage,
    gmail_address: str,
    sender_name: str | None,
) -> None:

    sender_name = (
        sender_name.strip()
        if sender_name
        else ""
    )

    if sender_name:
        message["From"] = formataddr(
            (
                sender_name,
                gmail_address,
            )
        )

    else:
        message["From"] = gmail_address


def _add_attachments(
    message: EmailMessage,
    attachments: list[str | Path] | None,
) -> None:

    if not attachments:
        return

    for item in attachments:
        path = Path(
            item
        ).expanduser()

        if not path.is_file():
            raise MailLabError(
                f"No existe el archivo adjunto: {path}"
            )

        mime_type, _ = mimetypes.guess_type(
            path.name
        )

        if mime_type:
            maintype, subtype = mime_type.split(
                "/",
                1,
            )

        else:
            maintype = "application"
            subtype = "octet-stream"

        data = path.read_bytes()

        message.add_attachment(
            data,
            maintype=maintype,
            subtype=subtype,
            filename=path.name,
        )


def _send_message(
    gmail_address: str,
    app_password: str,
    message: EmailMessage,
) -> None:

    try:
        with smtplib.SMTP(
            "smtp.gmail.com",
            587,
            timeout=30,
        ) as smtp:

            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()

            smtp.login(
                gmail_address,
                app_password,
            )

            smtp.send_message(
                message
            )

    except smtplib.SMTPAuthenticationError as exc:
        raise MailLabError(
            "Gmail rechazó la autenticación. "
            "Revise el correo y el App Password."
        ) from exc

    except Exception as exc:
        raise MailLabError(
            f"Error enviando el correo: {exc}"
        ) from exc


def send_plain_email(
    gmail_address: str,
    app_password: str,
    recipient: str,
    subject: str,
    body: str,
    sender_name: str | None = None,
    attachments: list[str | Path] | None = None,
) -> None:

    gmail_address, recipient = _validate_common(
        gmail_address,
        app_password,
        recipient,
    )

    message = EmailMessage()

    _apply_sender(
        message,
        gmail_address,
        sender_name,
    )

    message["To"] = recipient
    message["Subject"] = subject

    message.set_content(
        body
    )

    _add_attachments(
        message,
        attachments,
    )

    _send_message(
        gmail_address,
        app_password,
        message,
    )


def send_html_email(
    gmail_address: str,
    app_password: str,
    recipient: str,
    subject: str,
    html_body: str,
    plain_body: str | None = None,
    sender_name: str | None = None,
    attachments: list[str | Path] | None = None,
) -> None:

    gmail_address, recipient = _validate_common(
        gmail_address,
        app_password,
        recipient,
    )

    if plain_body is None:
        plain_body = (
            "Este mensaje contiene una versión HTML. "
            "Utilice un cliente compatible con HTML para visualizarlo."
        )

    message = EmailMessage()

    _apply_sender(
        message,
        gmail_address,
        sender_name,
    )

    message["To"] = recipient
    message["Subject"] = subject

    message.set_content(
        plain_body
    )

    message.add_alternative(
        html_body,
        subtype="html",
    )

    _add_attachments(
        message,
        attachments,
    )

    _send_message(
        gmail_address,
        app_password,
        message,
    )
