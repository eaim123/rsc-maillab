from getpass import getpass

from rsc_maillab.core.gmail_sender import (
    MailLabError,
    send_html_email,
)


gmail = input(
    "Cuenta Gmail: "
).strip()

password = getpass(
    "App Password: "
)

recipient = input(
    "Destinatario: "
).strip()

subject = input(
    "Asunto: "
).strip()

print()
print(
    "Pegue el HTML."
)
print(
    "Finalice con una línea que contenga solo: Fin"
)

lines = []

while True:
    line = input()

    if line == "Fin":
        break

    lines.append(
        line
    )

html_body = "\n".join(
    lines
)

print()
print(
    "Enviando correo HTML..."
)

try:
    send_html_email(
        gmail_address=gmail,
        app_password=password,
        recipient=recipient,
        subject=subject,
        html_body=html_body,
    )

except MailLabError as exc:
    print(
        f"ERROR: {exc}"
    )
    raise SystemExit(1)

print(
    "OK - Correo HTML enviado correctamente"
)
