from getpass import getpass

from rsc_maillab.core.gmail_sender import (
    MailLabError,
    send_plain_email,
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
    "Escriba el cuerpo del mensaje."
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

body = "\n".join(
    lines
)

print()
print(
    "Enviando correo..."
)

try:
    send_plain_email(
        gmail_address=gmail,
        app_password=password,
        recipient=recipient,
        subject=subject,
        body=body,
    )

except MailLabError as exc:
    print(
        f"ERROR: {exc}"
    )
    raise SystemExit(1)

print(
    "OK - Correo enviado correctamente"
)
