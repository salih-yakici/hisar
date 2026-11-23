"""Ajan çalıştırmasının girdisi ve çıktısı (docs/03 › Asistan isteği)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from modules.harness.domain.four_eyes import ActionStatus
from modules.knowledge.contract import MAX_COLLECTIONS


@dataclass(frozen=True)
class Source:
    """Cevapta [n] ile atıf yapılan kaynak."""

    n: int
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None


@dataclass(frozen=True)
class Step:
    """Ajanın attığı bir araç adımı. Çıktı burada YOK (ANAYASA §7.7: müşteri verisi)."""

    tool: str
    arguments: dict
    ok: bool
    # başarısızsa: unreachable | tool_error | timeout | failed | rejected | auth_required (içerik yok)
    error: str | None = None
    pending: bool = False         # yazma aracı: çalışmadı, kullanıcı onayı bekliyor (ADR-040)
    # Bağlı sistemin döndürdüğü hata metni (kısa): yalnızca portal sohbetinde (kurumun kendi kullanıcısı);
    # gömülü pencere ve API'de yok (iç ayrıntı dış kullanıcıya gitmez, ADR-031). Loglanmaz, koşu özetine yazılmaz
    message: str | None = None
    count: int | None = None      # araç sonucunda tanınan kayıt sayısı (ör. Jira kayıtları)
    empty: bool = False           # araç boş sonuç döndü (araç sonucu sözleşmesi, docs/19 §3.3)
    dry_run: bool = False         # kuru çalıştırma: yazma aracı dış sisteme gitmedi (önizleme, değerlendirme)
    auto: bool = False            # görev kendisi yaptı: kurala uyan onaysız yazma (OT O3, kademe 3)
    # Araç sonucu (kısaltılmış; kodda çıktı): yalnızca portal sohbetinde, kullanıcının kendi cevabında; loglanmaz,
    # koşu özetine yazılmaz
    output: str | None = None
    children: tuple[Step, ...] = ()   # alt asistanın adımları (ADR-047; `assistant:<ad>` adımında)
    link: str | None = None       # `auth_required`: kullanıcının kendi hesabını bağlaması gereken bağlantı (ADR-072)
    duration_ms: int | None = None    # aracın çalışma süresi (adım ayrıntısı; yavaş adım görünsün)
    catalog: str | None = None    # bağlı sistemin katalog kartı (okunur ad katalog etiketinden; yalnızca portal)
    title: str | None = None      # sunucunun verdiği araç adı (katalogda etiket yoksa; yalnızca portal)


@dataclass(frozen=True)
class ProposedAction:
    """Kullanıcının onayını bekleyen yazma işlemi (ADR-040): sohbette onay kartı olarak gösterilir."""

    id: UUID
    connection: str               # bağlantının görünen adı
    tool: str
    arguments: dict               # kullanıcının kendi verisi; kartta gösterilir, loglanmaz (ANAYASA §7.7)
    expires_at: str               # ISO 8601
    via: tuple[str, ...] = ()     # alt asistan zinciri (ADR-054): öneriyi yapan alt asistan(lar), üstten alta
    catalog: str | None = None    # katalog kartı ve sunucu başlığı (onay kartının okunur adı; yalnızca portal)
    title: str | None = None
    four_eyes: bool = False       # kurum kuralı ikinci onay istedi (KK-B): kart "İkinci onaya gönder" olur


@dataclass(frozen=True)
class ActionDecision:
    """Bu turda uygulanan karar: approved (çalıştı) | rejected | failed (onaylandı ama araç hata verdi)."""

    id: UUID
    status: ActionStatus


@dataclass
class AgentResult:
    answer: str
    steps: list[Step] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0,
                                                           "total_tokens": 0})
    # Dayanak bulunamadı (cevap sabit metinle değişti): aranan koleksiyonların adları — yalnızca çağıranın
    # erişebildiği koleksiyonlar; "no_collections" → aranacak koleksiyon yoktu
    not_found: str | None = None             # no_match | no_collections
    guarded: str | None = None               # cevap koruma kuralıyla değişti: "sealed" (kanarya, MP adım 5)
    searched_collections: tuple[str, ...] = ()
    history_dropped: int = 0                 # bağlam bütçesi penceresinden düşen geçmiş ileti (ADR-032)
    structured: Any = None                   # alt görevin tipli sonucu (AM3, `response_format`)
    summary: str | None = None               # bu koşuda yenilenen konuşma özeti (AM2, portal); içerik, loglanmaz
    summary_covered: int = 0                 # özetin kapsadığı, gelen geçmişin baştan ileti sayısı
    context_tokens: int = 0                  # modele giden en büyük tahmini bağlam (token)
    harness_version: int | None = None       # hangi platform kurallarıyla çalıştı (catalog/harness/system.md)
    mcp_tools_dropped: int = 0               # bağlama sığmadığı için bu koşuda verilmeyen MCP aracı
    attachments_truncated: bool = False      # ekli dosya metni bağlama sığmadı, kırpıldı (ADR-038)
    pending_action: ProposedAction | None = None   # onay bekleyen yazma (ADR-040), koşu başına en çok bir
    decision: ActionDecision | None = None         # bu turda uygulanan onay / ret
    files: list = field(default_factory=list)      # sandbox'ta üretilip teslim edilen dosyalar (ADR-042)
    sandbox: str | None = None                     # kullanıldıysa yalıtım: gvisor | runc-dev
    # Kayıt kipi (ADR-047, yalnızca portal sohbet anahtarı + değerlendirme): okunan bağlı sistem yanıtları
    recorded: list[dict] = field(default_factory=list)
    # Koşu izi (ADR-050): model turları, araç adımları, yeniden deneme / yedek olayları — içeriksiz
    trace: list[dict] = field(default_factory=list)
    retries: int = 0
    fallback_used: bool = False
    turn_limited: bool = False


def conversation(messages: object) -> list[dict]:
    """İstemcinin iletilerinden yalnızca user/assistant metinleri: sistem promptu asistandan gelir,
    istemci onu ezemez; araç iletileri istemciden kabul edilmez."""
    out: list[dict] = []
    for m in messages if isinstance(messages, list) else []:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            out.append({"role": m["role"], "content": m["content"]})
    return out


def requested_collections(body: dict) -> tuple[UUID, ...] | None:
    """metadata.collection_ids: geçersiz kimlikler atılır; alan yoksa None (= çağırana açık hepsi)."""
    raw = (body.get("metadata") or {}).get("collection_ids") if isinstance(body.get("metadata"), dict) else None
    if raw is None:
        return None
    ids: list[UUID] = []
    for value in raw if isinstance(raw, list) else []:
        try:
            ids.append(UUID(str(value)))
        except ValueError:
            continue
    return tuple(dict.fromkeys(ids))[:MAX_COLLECTIONS]
