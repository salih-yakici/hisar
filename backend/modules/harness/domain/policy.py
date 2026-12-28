"""İzin katmanı (docs/19 §4, ADR-044): her araç çağrısına tek yerde karar.

Karar: `allow` (çalışır) · `approve` (kullanıcı onayına kadar durur) · `dry_run` (dış sisteme gitmez, kuru sonuç) ·
`deny` (araç modele verilmez). Girdiler: aracın türü, kanal, asistanın onaylı yazma ayarı, kurumun izni (aracın
kurumda yazma için açık olması — bağlamada zaten süzülür), çağıranın kimliği. Kurum kuralları (ADR-049)
connections sözleşmesinin `evaluate`'i ile ayrıca değerlendirilir ve bu kararı yalnızca daraltır.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from modules.harness.contract import Channel
from modules.harness.domain.tasks import AUTONOMOUS, FULL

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
# Görev kanalında kademeye göre (OT): 0 yazmasız, 1 taslak (kuru), 2–3 onay (3'te `auto` kuralı kaldırır)
_WRITE_BY_TASK_LEVEL: dict[int, Decision] = {1: "dry_run", 2: "approve", 3: "approve", 4: "approve"}


@dataclass(frozen=True)
class PolicyInput:
    kind: ToolKind
    channel: Channel
    assistant_write: bool        # asistanda "Onaylı yazma" açık mı (ADR-040)
    has_user: bool               # onay verecek özne var mı (portal kullanıcısı, API anahtarı, gömme ziyaretçisi)
    approvals_available: bool    # onay deposu ve checkpointer bağlı mı
    api_write: str = "off"       # API kanalında asistanın kipi: off | approve | auto (ADR-046)
    embed_write: bool = False    # gömülü pencerede kurum yazmaya izin verdi mi
    task_level: int = 0          # otonom görev kademesi: 0 yok · 1 kuru · 2 sahibinin onayıyla · 3 kurala uyan onaysız


def decide(request: PolicyInput) -> Decision:
    if request.kind == "read":
        return "allow"
    if not request.assistant_write:
        return "deny"
    if request.channel == Channel.TASK:
        decision = _WRITE_BY_TASK_LEVEL.get(request.task_level, "deny")
    else:
        decision = _WRITE_BY_CHANNEL.get(request.channel, "deny")
    if request.channel == Channel.API and request.api_write not in ("approve", "auto"):
        return "deny"
    if request.channel == Channel.EMBED and not request.embed_write:
        return "deny"
    if decision == "approve" and not (request.has_user and request.approvals_available):
        return "deny"                       # onaylayacak kimse yoksa yazma yok (eski anahtar, depo yok)
    return decision


def write_mode(channel: Channel, *, assistant_write: bool, has_user: bool, approvals_available: bool,
               api_write: str = "off", embed_write: bool = False, task_level: int = 0) -> Decision:
    """Bu çalıştırmada yazma araçlarının kaderi: `deny` ise modele hiç verilmez."""
    return decide(PolicyInput("write", channel, assistant_write, has_user, approvals_available, api_write, embed_write,
                              task_level))


def draft_write_allowed(channel: Channel, *, draft: bool) -> bool:
    """Form taslağı (kaydedilmemiş tanım; portal "Dene") yazma aracı almaz. Tek istisna değerlendirme kanalı: yazma
    orada zaten kuru, taslak da kayıtlı asistan gibi ölçülür (IAK 0b)."""
    return not draft or channel == Channel.EVAL


def task_auto(channel: Channel, task_level: int, *, rule_auto: bool, per_user: bool) -> bool:
    """OT O3–O4 (ADR-075/076): görevde onaysız yazma — kademe 3'te `auto` kuralına uyan, kademe 4'te onaylı yazma
    listesindeki her araç; ikisinde de yalnızca kullanıcı kimlikli bağlantıda (sahibinin belirteci; ADR-072 K1).
    `deny` / `approve` kuralı eşleştiyse buraya gelinmez (çağıran). Bütçe ve tekrar koruması çağıranda."""
    if channel != Channel.TASK or not per_user:
        return False
    return task_level == FULL or (task_level == AUTONOMOUS and rule_auto)


def auto_approved(channel: Channel, api_write: str, auto_tools: tuple[str, ...], tool: str) -> bool:
    """API'de `auto` kipinde yöneticinin açıkça seçtiği araç onaysız çalışır (her çağrı denetime yazılır, ADR-046).
    Başka kanalda ya da listede olmayan araçta hiçbir zaman."""
    return channel == Channel.API and api_write == "auto" and tool in auto_tools


def planner_sees_results(channel: Channel, *, embed: bool, task_level: int, api_write: str,
                         auto_tools: tuple[str, ...], plan_approval: bool) -> bool:
    """Planlayıcı bu turun araç sonuçlarını görür mü (GNS, security şart 2). Görmez: onaysız yazabilen koşuda (görev
    kademesi 3 ve üstü; API'de `auto` kipi ve seçili araç), çünkü adım metni belgedeki talimattan doğabilir ve onay
    kartı yoktur; plan onayı açık gömülü pencerede, çünkü kart adım metnini ziyaretçiye gösterir."""
    if channel == Channel.TASK and task_level >= AUTONOMOUS:
        return False
    if channel == Channel.API and api_write == "auto" and auto_tools:
        return False
    return not (embed and plan_approval)


# Tarayıcı (TA): görevde de (yazmalar kademe kurallarıyla onaylı); gömülü pencerede yok — sitenin anonim ziyaretçisi
# kurum adına tarayıcı sürmez
BROWSER_CHANNELS = frozenset({"portal", "preview", "eval", "api", "task"})


def browser_tools_allowed(channel: str, *, assistant_browser: bool, recording: bool = False) -> bool:
    """`recording`: değerlendirmenin kayıt kipi okumaları canlı yapar; sayfa adresiyle dışarı veri taşınabildiği için
    tarayıcı o kipte verilmez (DAK S1). Olağan değerlendirmede verilir, çağrısı kayıtlı yanıttan döner."""
    return assistant_browser and channel in BROWSER_CHANNELS and not recording


def web_search_allowed(channel: str) -> bool:
    """Web araması (WA, ADR-107): tarayıcıyla aynı kanallar; gömülü pencere, ses ve telefonda yok. Alt asistan ve alt
    görev kökün kanalıyla koşar (`RunContext`), kural onlarda da aynı."""
    return channel in BROWSER_CHANNELS


def code_tools_allowed(*, assistant_code_exec: bool) -> bool:
    """Kod çalıştırma (ADR-042): asistanın ayarıyla her kanalda — görevde de (ADR-086: görev asistanı tetikler,
    yeteneğini değiştirmez); ağı ayrıca kanala bağlı (`code_network_allowed`: önizleme ve değerlendirmede
    yok). API ve gömülü pencerede dosya teslimi ADR-046 ile."""
    return assistant_code_exec



def code_network_allowed(channel: str, *, assistant_network: bool) -> bool:
    """Kodun ağı (ADR-053): asistanın ayarıyla, değerlendirme ve önizleme hariç — değerlendirme (kayıt kipi dahil)
    yalnız ölçer (DAK), önizleme yalnız dener (KGD); ikisinde de kod dışarı çıkmaz. Alt asistan, alt görev ve plan adımı
    kökün kanalıyla koşar: kural aynı."""
    return assistant_network and channel not in (Channel.EVAL, Channel.PREVIEW)
