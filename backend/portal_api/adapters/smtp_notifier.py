"""Notifier'ın SMTP uygulaması — standart kütüphane, iş parçacığında (ADR-014 madde 8)."""
import asyncio
import smtplib
from email.message import EmailMessage


class SmtpNotifier:
    def __init__(self, host: str, port: int, sender: str, portal_url: str) -> None:
        self._host, self._port, self._sender, self._portal_url = host, port, sender, portal_url

    async def tenant_approved(self, email: str, tenant_name: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, email
        msg["Subject"] = f"{tenant_name} başvurun onaylandı"
        msg.set_content(
            f"Merhaba,\n\n{tenant_name} için Hisar başvurun onaylandı. "
            f"Portala giriş yapıp ilk API anahtarını oluşturabilirsin:\n\n{self._portal_url}\n"
        )
        await asyncio.to_thread(self._send, msg)

    def _send(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
            smtp.send_message(msg)
