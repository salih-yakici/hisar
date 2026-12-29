"""sandbox modülünün dış bağımlılıkları (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any, Protocol
from uuid import UUID

from modules.sandbox.contract import InternetMode, SandboxDomain


class DomainStore(Protocol):
    """İzin / engel listesi ve kip (göç 0046, 0074); her yazma denetim kaydıyla aynı transaction'da."""

    async def list(self, tenant_id: UUID) -> list[SandboxDomain]: ...

    async def add(self, tenant_id: UUID, domain: str, note: str | None, actor: str,
                  kind: str = "allow") -> SandboxDomain: ...

    async def add_many(self, tenant_id: UUID, domains: list[str], note: str | None, actor: str,
                       kind: str = "allow") -> list[SandboxDomain]:
        """Tek transaction; listede zaten olanlar (yarış) sessizce atlanır, dönen yalnızca eklenenler."""
        ...

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> str | None:
        """Silinen alan adı; yoksa None."""
        ...

    async def mode(self, tenant_id: UUID) -> InternetMode:
        """Satır yoksa `allowlist`."""
        ...

    async def set_mode(self, tenant_id: UUID, mode: InternetMode, actor: str) -> InternetMode:
        """Önceki kip (denetime eski → yeni)."""
        ...


class SandboxObjects(Protocol):
    """Sandbox kovası (ADR-042): kiracı önekli ham ek ve üretilen dosya; süpürme için."""

    async def expired(self, prefix: str, older_than: timedelta) -> list[str]:
        """Öneki taşıyan ve `older_than`'dan eski nesneler."""
        ...

    async def delete(self, keys: list[str]) -> None: ...


class McpRelay(Protocol):
    """Tarayıcılı oturumun MCP isteğini pod'a aktarır (TA): (durum, yanıt başlıkları, gövde akışı)."""

    async def forward(self, method: str, url: str, headers: dict[str, str],
                      body: bytes) -> tuple[int, dict[str, str], AsyncIterator[bytes]]: ...


class SandboxCluster(Protocol):
    """Kubernetes'teki sandbox'lar (M1 adım 3): kurum alanının nesneleri ve agent-sandbox claim'leri. `namespace`
    kurumun alanıdır (`domain/k8s.namespace_of`); claim adı oturum kimliğidir."""

    async def ensure(self, namespace: str, objects: list[dict[str, Any]], keep: set[str]) -> None:
        """Nesneler idempotent kurulur; adı `keep`'te olmayan eski şablon / havuz silinir (sınır değişti)."""
        ...

    async def active(self, namespace: str) -> int:
        """Kurumun açık claim sayısı (bütün kopyalar için ortak)."""
        ...

    async def claim(self, namespace: str, pool: str, name: str, ttl_s: int, labels: dict[str, str],
                    env: dict[str, str] | None = None) -> None:
        """Havuzdan sandbox; hazır olana kadar bekler. `env` (ağlı oturumun vekil belirteci) verilirse yeni pod.
        Açılamazsa ya da iptal edilirse bırakılır: `sandbox_unavailable`, `sandbox.open_failed` günlüğü (CAK)."""
        ...

    async def run(self, namespace: str, name: str, command: str, timeout_s: int) -> tuple[int, str, str, bool]:
        """(çıkış kodu, stdout, stderr, zaman aşımı). Oturum yoksa `sandbox_session_not_found`."""
        ...

    async def write(self, namespace: str, name: str, path: str, data: bytes) -> None: ...

    async def read(self, namespace: str, name: str, path: str, max_bytes: int) -> bytes | None:
        """Yoksa None; akışta sayılır, `max_bytes` aşılırsa `sandbox_file_too_large`."""
        ...

    async def release(self, namespace: str, name: str) -> None:
        """Claim silinir (yoksa sessiz); silinemezse `sandbox_unavailable`."""
        ...

    async def annotations(self, namespace: str, name: str) -> dict[str, str]:
        """Claim'in üst verisi (tarayıcının MCP oturumu, TA); claim yoksa boş."""
        ...

    async def annotate(self, namespace: str, name: str, values: dict[str, str]) -> None: ...

    async def renew(self, namespace: str, name: str, ttl_s: int) -> None:
        """Claim'in ömrü şimdiden `ttl_s` (sürdürülen tarayıcı oturumu, süren kod oturumu)."""
        ...

    async def age_s(self, namespace: str, name: str) -> float | None:
        """Claim'in açılışından bu yana saniye; yoksa, siliniyorsa ya da ömrü dolduysa None."""
        ...

    async def pod_ip(self, namespace: str, name: str) -> str:
        """Oturumun pod adresi (tarayıcılı oturumun MCP ucu, TA). Oturum yoksa `sandbox_session_not_found`."""
        ...

    # --- kalıcı alan (M1 adım 5): agent-sandbox askıya alma / sürdürme (operatingMode) -----------------------
    async def state(self, namespace: str, name: str) -> tuple[str, dict[str, str]] | None:
        """(Running | Suspended | Pending, claim etiketleri); claim yoksa None."""
        ...

    async def suspend(self, namespace: str, name: str, ttl_s: int) -> None:
        """Pod kapanır, disk kalır; claim'in silinme zamanı `ttl_s` sonraya ertelenir."""
        ...

    async def resume(self, namespace: str, name: str, ttl_s: int, env: dict[str, str] | None) -> None:
        """Aynı diskle yeni pod; `env` verilirse (ağlı oturumun yeni belirteci) pod ortamı yenilenir. Hazır olana
        kadar bekler."""
        ...
