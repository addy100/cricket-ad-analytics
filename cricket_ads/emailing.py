from __future__ import annotations

import smtplib
from email.message import EmailMessage
from pathlib import Path


def send_report(
    subject: str,
    body: str,
    attachment_path: str | Path,
    recipients: list[str],
    host: str,
    port: int,
    username: str,
    password: str,
    sender: str | None = None,
) -> None:
    if not recipients:
        raise ValueError("At least one email recipient is required.")
    attachment = Path(attachment_path)
    if not attachment.is_file():
        raise FileNotFoundError(f"Email attachment not found: {attachment}")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender or username
    message["To"] = ", ".join(recipients)
    message.set_content(body)
    message.add_attachment(
        attachment.read_bytes(),
        maintype="text",
        subtype="csv",
        filename=attachment.name,
    )

    with smtplib.SMTP_SSL(host, port, timeout=30) as server:
        server.login(username, password)
        server.send_message(message)
