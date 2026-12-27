"""Notifier'ın SMTP uygulaması — standart kütüphane, iş parçacığında (ADR-014 madde 8)."""
import asyncio
import copy
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Self

from hisar_core.digest import canonical_digest

SMTP_TIMEOUT_S = 10              # SMTP bağlantısı ve komutları (bildirim adımı yeniden dener)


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
        self._console_url, self._security, self._job_id = console_url, security, ""

    def for_job(self, job_id: str) -> Self:
        bound = copy.copy(self)
        bound._job_id = job_id
        return bound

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

    async def change_requested(self, to: str, tenant_name: str, kind_label: str, target_label: str,
                               requester: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        msg["Subject"] = f"{tenant_name}: onay isteği — {kind_label}"
        msg.set_content(
            f"{requester} bir değişiklik için onayını istiyor (dört göz).\n\n"
            f"İşlem: {kind_label}\nHedef: {target_label}\n\n"
            f"İncele, onayla ya da reddet:\n{self._portal_url}/onaylar\n"
        )
        await asyncio.to_thread(self._send, msg)

    async def change_decided(self, to: str, tenant_name: str, kind_label: str, target_label: str,
                             *, approved: bool, note: str | None) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        verdict = "onaylandı ve uygulandı" if approved else "reddedildi"
        msg["Subject"] = f"{tenant_name}: onay isteğin {verdict}"
        msg.set_content(
            f"İşlem: {kind_label}\nHedef: {target_label}\nSonuç: {verdict}\n"
            + (f"Gerekçe: {note}\n" if note else "") + f"\n{self._portal_url}/onaylar\n"
        )
        await asyncio.to_thread(self._send, msg)

    async def restore_notice(self, to: str, tenant_name: str, assistant_name: str, version: int) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        msg["Subject"] = f"{tenant_name}: {assistant_name} acil geri dönüşle v{version} içeriğine alındı"
        msg.set_content(
            f"{assistant_name} asistanı v{version} sürümünün içeriğine geri döndürüldü. Acil geri dönüş dört gözden "
            f"muaftır; denetim kaydında işaretlidir.\n\n{self._portal_url}/asistanlar\n"
        )
        await asyncio.to_thread(self._send, msg)

    async def task_notice(self, to: str, tenant_name: str, task_id: str, kind: str) -> None:
        """OT O1: görev durdu ya da koşusu bitti. Cevap metni e-postaya girmez (içerik portalda)."""
        subject, body = {
            "paused": ("otonom görevin durdu", "Otonom görevin durduruldu. Nedeni ve geçmişi portalda:"),
            "completed": ("otonom görevin tamamlandı", "Otonom görevin çalıştı. Sonucu portalda gör:"),
            "failed": ("otonom görevin başarısız oldu", "Otonom görevin bu kez tamamlanamadı. Ayrıntı portalda:"),
            "awaiting": ("otonom görevin onayını bekliyor",
                         "Otonom görevin bir işlem yapmak için onayını bekliyor. Görevler sayfasında karar ver:"),
            "budget": ("otonom görevin bütçesine takıldı",
                       "Otonom görevin bu koşuda kurumun görev bütçesine takıldı ve durdu. Ayrıntı portalda:"),
            "lowered": ("otonom görevin onaylı kademeye indi",
                        "Otonom görevin artık yazmaları kendisi yapmıyor; her yazma onayına düşecek. Nedeni portalda:"),
        }.get(kind, ("otonom görev", "Ayrıntı portalda:"))
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        msg["Subject"] = f"{tenant_name}: {subject}"
        path = "gorevler" if kind == "awaiting" else f"gorevler/{task_id}"
        msg.set_content(f"{body}\n\n{self._portal_url}/{path}\n")
        await asyncio.to_thread(self._send, msg)

    async def task_result(self, to: str, tenant_name: str, task_id: str, task_name: str, text: str,
                          *, truncated: bool) -> None:
        """TB3 (K-E): cevap metni kurumun koruma kurallarıyla maskelenmiş gelir; dosya eklenmez, portala bağlantı."""
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        msg["Subject"] = f"{tenant_name}: {task_name} — görev sonucu"
        more = "\n\n(Metin kısaltıldı; tamamı portalda.)" if truncated else ""
        msg.set_content(f"{text}{more}\n\n---\nKişisel veriler kurumunun koruma kurallarıyla maskelendi. "
                        f"Dosyalar ve görev geçmişi:\n{self._portal_url}/tasks/{task_id}\n")
        await asyncio.to_thread(self._send, msg)

    async def task_digest(self, to: str, tenant_name: str, writes: int, failed: int, lowered: int) -> None:
        """OT O4: haftalık özet — yalnızca sayılar (içerik portalda)."""
        msg = EmailMessage()
        msg["From"], msg["To"] = self._sender, to
        msg["Subject"] = f"{tenant_name}: otonom görevlerinin haftalık özeti"
        lines = [f"Son 7 günde görevlerin {writes} işlemi kendisi yaptı."]
        if failed:
            lines.append(f"{failed} işlem bağlı sistemde başarısız oldu.")
        if lowered:
            lines.append(f"{lowered} kez bir görev kendiliğinden daha onaylı bir kademeye indi.")
        msg.set_content("\n".join(lines) + f"\n\nAyrıntı ve görev geçmişi:\n{self._portal_url}/gorevler\n")
        await asyncio.to_thread(self._send, msg)

    def _send(self, msg: EmailMessage) -> None:
        if self._job_id:            # özet: iş ve alıcı; iş kimliğindeki kayıt ve kişi kimlikleri dışarı çıkmaz
            domain = parseaddr(self._sender)[1].rpartition("@")[2]
            msg["Message-ID"] = f"<{canonical_digest([self._job_id, str(msg['To'])])[:32]}@{domain}>"
        sec, context = self._security, ssl.create_default_context()      # sertifika ve ana makine adı doğrulanır
        if sec.ssl:
            client = smtplib.SMTP_SSL(self._host, self._port, timeout=SMTP_TIMEOUT_S, context=context)
        else:
            client = smtplib.SMTP(self._host, self._port, timeout=SMTP_TIMEOUT_S)
        with client as smtp:
            if sec.starttls and not sec.ssl:
                smtp.starttls(context=context)
            if sec.user:
                smtp.login(sec.user, sec.password)
            smtp.send_message(msg)
