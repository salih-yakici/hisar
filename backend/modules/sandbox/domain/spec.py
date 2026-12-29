"""Sandbox'ın sınırları ve saf yardımcılar (ADR-042). IO yok: test edilebilir.

Sandbox (agent-sandbox şablonu, `domain/k8s.py`): kök değil (10001), kök dosya sistemi salt okunur, yazılabilir
yalnızca /workspace ve /tmp, ağ yok (ADR-053: kurumun izin listesi varsa yalnızca kümedeki vekil, DNS yok), bütün
yetenekler düşük, bellek / CPU sınırı, süre claim'in ömrü.
"""
from __future__ import annotations

import posixpath
from dataclasses import dataclass

USER = "10001:10001"
WORKSPACE = "/workspace"
TRANSIENT_PREFIX = "s-"                                   # geçici oturum: s-<24 onaltılık>
BROWSER_PREFIX = "b-"                                     # konuşmaya bağlı tarayıcı: b-<24 onaltılık anahtar> (TA)
UNAVAILABLE = ("sandbox_unavailable", 502, "Kod çalıştırma ortamına ulaşılamadı")


@dataclass(frozen=True)
class Limits:
    cpu_millis: int
    memory_mb: int
    pids: int
    disk_mb: int
    exec_timeout_s: int
    ttl_s: int

    def clamped(self, caps: Limits) -> Limits:
        """Kiracı kısıtı platform tavanını aşamaz; alt sınır 1."""
        return Limits(*(max(1, min(v, c)) for v, c in zip(
            (self.cpu_millis, self.memory_mb, self.pids, self.disk_mb, self.exec_timeout_s, self.ttl_s),
            (caps.cpu_millis, caps.memory_mb, caps.pids, caps.disk_mb, caps.exec_timeout_s, caps.ttl_s),
            strict=True)))


@dataclass(frozen=True)
class Room:
    """Açık alan sınırı (CAK): kurumun payı ve bütün kurumların toplamı."""
    tenant: int
    platform: int

    def full(self, tenant: int, platform: int) -> str | None:
        """Bu kadar alan açıkken yenisine yer yoksa dolan sınır (`platform` | `tenant`)."""
        return "platform" if platform >= self.platform else "tenant" if tenant >= self.tenant else None


class SpaceFullError(Exception):
    """Açık alan sınırı dolu; `scope`: dolan sınır."""

    def __init__(self, scope: str) -> None:
        super().__init__(scope)
        self.scope = scope


@dataclass(frozen=True)
class Network:
    """Ağ çıkışı (ADR-053): vekil adresi (küme IP'si:port) + oturum belirteci (vekil parolası)."""
    proxy_addr: str
    token: str

    def env(self) -> list[str]:
        url = f"http://hisar:{self.token}@{self.proxy_addr}"
        return [f"HTTPS_PROXY={url}", f"https_proxy={url}", f"HTTP_PROXY={url}", f"http_proxy={url}",
                "NO_PROXY="]


class PathError(ValueError):
    pass


WORKSPACE_PATH_MAX = 300


def workspace_path(path: str) -> str:
    """Kullanıcı / model yolu → /workspace altında mutlak yol. Dışarı çıkış (.., mutlak başka yer) reddedilir."""
    raw = (path or "").strip()
    if not raw or "\x00" in raw or len(raw) > WORKSPACE_PATH_MAX:
        raise PathError("Geçersiz yol")
    joined = raw if raw.startswith("/") else posixpath.join(WORKSPACE, raw)
    norm = posixpath.normpath(joined)
    if norm != WORKSPACE and not norm.startswith(WORKSPACE + "/"):
        raise PathError("Yol /workspace dışında olamaz")
    return norm


def clip(data: bytes, limit: int) -> tuple[str, bool]:
    text = data.decode("utf-8", errors="replace")
    if len(text) <= limit:
        return text, False
    half = limit // 2
    return text[:half] + "\n…(kısaltıldı)…\n" + text[-half:], True
