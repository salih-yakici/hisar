"""Notifier'ın SMTP uygulaması — standart kütüphane, iş parçacığında (ADR-014 madde 8)."""
import asyncio
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage


@dataclass(frozen=True)
class SmtpSecurity:
    """1. tur Ö10: davet ve onay e-postaları bağlantı taşır — sunucuda TLS ve kimlik doğrulama şart (check-env)."""

    starttls: bool = False
    ssl: bool = False           # doğrudan TLS (465)
    user: str = ""
    password: str = ""


class SmtpNotifier:
    def __init__(self, host: str, port: int, sender: str, portal_url: str, console_url: str = "",
                 security: SmtpSecurity = SmtpSecurity()) -> None:
        self._host, self._port, self._sender, self._portal_url = host, port, sender, portal_url
        self._console_url, self._security = console_url, security

    async def tenant_approved(self, email: str, tenant_name: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, email
        msg["Subject"] = f"{tenant_name} başvurun onaylandı"
        msg.set_content(
            f"Merhaba,\n\n{tenant_name} için Hisar başvurun onaylandı. "
            f"Portala giriş yapıp ilk API anahtarını oluşturabilirsin:\n\n{self._portal_url}\n"
        )
        await asyncio.to_thread(self._send, msg)

    async def signup_received(self, to: str, tenant_name: str, slug: str, requester_domain: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        msg["Subject"] = f"Yeni kurum başvurusu: {tenant_name}"
        msg.set_content(
            f"Yeni bir kurum başvurusu onay bekliyor.\n\n"
            f"Kurum: {tenant_name}\nKısa ad: {slug}\nBaşvuranın alan adı: {requester_domain}\n\n"
            f"İncele ve onayla/reddet:\n{self._console_url}\n"
        )
        await asyncio.to_thread(self._send, msg)

    def _send(self, msg: EmailMessage) -> None:
        sec, context = self._security, ssl.create_default_context()      # sertifika ve ana makine adı doğrulanır
        if sec.ssl:
            client = smtplib.SMTP_SSL(self._host, self._port, timeout=10, context=context)
        else:
            client = smtplib.SMTP(self._host, self._port, timeout=10)
        with client as smtp:
            if sec.starttls and not sec.ssl:
                smtp.starttls(context=context)
            if sec.user:
                smtp.login(sec.user, sec.password)
            smtp.send_message(msg)
