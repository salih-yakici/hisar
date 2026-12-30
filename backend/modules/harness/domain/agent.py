"""Ajan çalıştırmasının girdisi ve çıktısı (docs/03 › Asistan isteği)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from hisar_core.json_values import is_array, is_object
from modules.conversations.contract import ChatStep
from modules.harness.domain.four_eyes import ActionStatus
from modules.harness.domain.image_input import content_text
from modules.knowledge.contract import MAX_COLLECTIONS

UNDEFINED_TOOL = "undefined_tool"


@dataclass(frozen=True)
class Source:
    """Cevapta [n] ile atıf yapılan kaynak."""

    n: int
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None


@dataclass(frozen=True)
class Step(ChatStep):
    """Ajanın attığı bir araç adımı. Alanlar sohbet adımıyla ortak (conversations `ChatStep`; DZ4 adım 8, tek alan
    listesi): agent-service yanıtı portalda aynı tipe okunur. Çıktı ve bağlı sistem iletisi yalnızca portal sohbetinde,
    kullanıcının kendi cevabında; gömülü pencere ve API'de yok, loglanmaz, koşu özetine yazılmaz (ANAYASA §7.7,
    ADR-031). `children` alt asistanın adımları (ADR-047)."""

    children: tuple[Step, ...] = ()   # alanın yeri sohbet adımındaki gibi; tip harness adımı
    auto: bool = False            # görev kendisi yaptı: kurala uyan onaysız yazma (OT O3, kademe 3)
    not_found: bool = False       # alt asistan kaynak bulamadı: kökün olgusunda dayanak değil; dışarı yazılmaz
    # Koşu izinin iç alanları (KAY), dışarı yazılmaz: çağrı kimliği (alt koşuda zincir önekli) ve çağrının süresi
    call_id: str | None = field(default=None, compare=False)
    ms: int | None = field(default=None, compare=False)
    undefined: bool = field(default=False, compare=False)    # model listede olmayan bir araç adı yazdı

    @property
    def recorded_name(self) -> str:
        """Kurumun koşu kaydındaki ad: modelin uydurduğu ad serbest metindir, aynen yazılmaz."""
        return UNDEFINED_TOOL if self.undefined else self.tool


@dataclass(frozen=True)
class ProposedAction:
    """Kullanıcının onayını bekleyen yazma işlemi (ADR-040): sohbette onay kartı olarak gösterilir."""

    id: UUID
    connection: str               # bağlantının görünen adı
    tool: str
    arguments: dict[str, Any]               # kullanıcının kendi verisi; kartta gösterilir, loglanmaz (ANAYASA §7.7)
    expires_at: str               # ISO 8601
    via: tuple[str, ...] = ()     # alt asistan zinciri (ADR-054): öneriyi yapan alt asistan(lar), üstten alta
    catalog: str | None = None    # katalog kartı ve sunucu başlığı (onay kartının okunur adı; yalnızca portal)
    title: str | None = None
    four_eyes: bool = False       # kurum kuralı ikinci onay istedi (KK-B): kart "İkinci onaya gönder" olur
    outcome_unknown_before: bool = False     # aynı işlemin önceki denemesine cevap gelmedi (CY2): kart uyarır


@dataclass(frozen=True)
class ActionDecision:
    """Bu turda uygulanan karar: approved (çalıştı) | rejected | failed (onaylandı ama araç hata verdi)."""

    id: UUID
    status: ActionStatus


@dataclass
class AgentResult:
    answer: str
    steps: list[Step] = field(default_factory=list[Step])
    sources: list[Source] = field(default_factory=list[Source])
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
    executed_write: bool = False                   # koşu ya da alt koşuları bir yazmayı yürüttü (YI K6); iç alan
    unknown_write: bool = False                    # sonucu bilinmeyen yazma var (CY); iç alan, `executed_write` gibi
    files: list[Any] = field(default_factory=list[Any])      # sandbox'ta üretilip teslim edilen dosyalar (ADR-042)
    sandbox: str | None = None                     # kullanıldıysa yalıtım: gvisor | runc-dev
    # Kayıt kipi (ADR-047, yalnızca portal sohbet anahtarı + değerlendirme): okunan bağlı sistem yanıtları
    recorded: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    # Koşu izi (ADR-050): model turları, araç adımları, yeniden deneme / yedek olayları — içeriksiz
    trace: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    unfinished: list[Step] = field(default_factory=list[Step])   # adımını yazamadan kesilen çağrılar; yalnız izde (KAY)
    retries: int = 0
    fallback_used: bool = False
    turn_limited: bool = False
    # Biten arka plan koşusunun durumunu siler; sonucu kaydeden (`RunService`) kayıttan sonra çağırır (CY); iç alan
    release: Callable[[], Awaitable[None]] | None = None


def conversation(messages: object) -> list[dict[str, Any]]:
    """İstemcinin iletilerinden yalnızca user/assistant metinleri: sistem promptu asistandan gelir,
    istemci onu ezemez; araç iletileri istemciden kabul edilmez. Parça dizisi içerik (GR, K5; biçimi `ChatService`
    denetler) metin parçalarıyla okunur, resim yerine ad yer tutucusu (`[resim n]`): resmin baytı iletiye ve onun
    kalıcı kopyalarına (checkpoint, koşu kaydı) girmez."""
    out: list[dict[str, Any]] = []
    seen = 0
    for m in messages if is_array(messages) else []:
        if not is_object(m) or m.get("role") not in ("user", "assistant"):
            continue
        if isinstance(content := m.get("content"), str):
            out.append({"role": m["role"], "content": content})
        elif is_array(content):
            text, seen = content_text(content, seen)
            out.append({"role": m["role"], "content": text})
    return out


def requested_collections(body: dict[str, Any]) -> tuple[UUID, ...] | None:
    """metadata.collection_ids: geçersiz kimlikler atılır; alan yoksa None (= çağırana açık hepsi)."""
    meta = body.get("metadata")
    raw = meta.get("collection_ids") if is_object(meta) else None
    if raw is None:
        return None
    ids: list[UUID] = []
    for value in raw if is_array(raw) else []:
        try:
            ids.append(UUID(str(value)))
        except ValueError:
            continue
    return tuple(dict.fromkeys(ids))[:MAX_COLLECTIONS]
