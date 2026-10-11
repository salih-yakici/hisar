"""İzin katmanı (docs/19 §4, ADR-044): her araç çağrısına tek yerde karar.

Karar: `allow` (çalışır) · `approve` (kullanıcı onayına kadar durur) · `dry_run` (dış sisteme gitmez, kuru sonuç) ·
`deny` (araç modele verilmez). Girdiler: aracın türü, kanal, asistanın onaylı yazma ayarı, kurumun izni (aracın
kurumda yazma için açık olması — bağlamada zaten süzülür), çağıranın kimliği. Kurum kuralları için kanca noktası
(`PolicyHook`) vardır; H2'de kayıtlı kanca yok.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

Decision = Literal["allow", "approve", "dry_run", "deny"]
ToolKind = Literal["read", "write"]

# Yazma kararı kanala göre (okuma her kanalda allow). API ve gömülü pencere ayarla açılır (ADR-046):
# API → asistanın `api_write` kipi (çağıran uygulama onaylar); gömme → kurumun "yazmaya izin ver" ayarı + ziyaretçi
_WRITE_BY_CHANNEL: dict[str, Decision] = {
    "portal": "approve",     # sohbetteki kimliği doğrulanmış kullanıcı onaylar
    "preview": "dry_run",    # asistan önizlemesi: denemek için, gerçek sisteme gitmez
    "eval": "dry_run",       # değerlendirme: dış sisteme yazmaz, "onay istendi" olarak ölçülür
    "api": "approve",        # yalnızca api_write approve | auto ise (aşağıda)
    "embed": "approve",      # yalnızca kurum açtıysa ve ziyaretçi kimliği varsa (aşağıda)
}


@dataclass(frozen=True)
class PolicyInput:
    kind: ToolKind
    channel: str
    assistant_write: bool        # asistanda "Onaylı yazma" açık mı (ADR-040)
    has_user: bool               # onay verecek özne var mı (portal kullanıcısı, API anahtarı, gömme ziyaretçisi)
    approvals_available: bool    # onay deposu ve checkpointer bağlı mı
    api_write: str = "off"       # API kanalında asistanın kipi: off | approve | auto (ADR-046)
    embed_write: bool = False    # gömülü pencerede kurum yazmaya izin verdi mi


class PolicyHook(Protocol):
    """Kurum kuralı (ör. "SCRUM dışına yazma yok"): karar döner ya da None (karışmaz). Sonraki adımda bağlanır."""

    def __call__(self, tool: str, arguments: dict, current: Decision) -> Decision | None: ...


def decide(request: PolicyInput) -> Decision:
    if request.kind == "read":
        return "allow"
    if not request.assistant_write:
        return "deny"
    decision = _WRITE_BY_CHANNEL.get(request.channel, "deny")
    if request.channel == "api" and request.api_write not in ("approve", "auto"):
        return "deny"
    if request.channel == "embed" and not request.embed_write:
        return "deny"
    if decision == "approve" and not (request.has_user and request.approvals_available):
        return "deny"                       # onaylayacak kimse yoksa yazma yok (eski anahtar, depo yok)
    return decision


def write_mode(channel: str, assistant_write: bool, has_user: bool, approvals_available: bool,
               api_write: str = "off", embed_write: bool = False) -> Decision:
    """Bu çalıştırmada yazma araçlarının kaderi: `deny` ise modele hiç verilmez."""
    return decide(PolicyInput("write", channel, assistant_write, has_user, approvals_available, api_write, embed_write))


def auto_approved(channel: str, api_write: str, auto_tools: tuple[str, ...], tool: str) -> bool:
    """API'de `auto` kipinde yöneticinin açıkça seçtiği araç onaysız çalışır (her çağrı denetime yazılır, ADR-046).
    Başka kanalda ya da listede olmayan araçta hiçbir zaman."""
    return channel == "api" and api_write == "auto" and tool in auto_tools


CODE_CHANNELS = frozenset({"portal", "preview", "eval", "api", "embed"})


def code_tools_allowed(channel: str, assistant_code_exec: bool) -> bool:
    """Kod çalıştırma (ADR-042): yan etkisi sandbox'ta kalır; her kanalda (API ve gömülü pencerede dosya teslimi
    ADR-046 ile)."""
    return assistant_code_exec and channel in CODE_CHANNELS


def apply_hooks(hooks: tuple[PolicyHook, ...], tool: str, arguments: dict, decision: Decision) -> Decision:
    """Kancalar yalnızca daraltabilir: allow → approve / deny, approve → deny; genişletemez."""
    order = {"allow": 0, "dry_run": 1, "approve": 1, "deny": 2}
    for hook in hooks:
        verdict = hook(tool, arguments, decision)
        if verdict is not None and order[verdict] >= order[decision]:
            decision = verdict
    return decision
