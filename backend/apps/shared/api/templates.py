"""Asistan şablonunun ortak biçimi: katalog şablonunun çıkışı ve tanım şeması (portal-api şablon seçimi, ops-api
şablon yönetimi), asistandan dışa aktarılan şablonun YAML'ı (portal-api indirme, ops-api CLI). OpenAPI bileşen adları
portal şemalarıyla aynı."""
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import yaml
from pydantic import Field, StrictFloat, StrictInt

from apps.shared.api.schemas import OutModel
from modules.inference.contract import ReasoningEffort, SamplingName
from modules.studio.contract import (
    CONTEXT_KEEP_PCT_RANGE,
    DEFAULT_RETRIEVAL_MODE,
    WORKFLOW_MAX,
    WORKFLOW_TEXT_MAX,
    FieldType,
    PlanMode,
    RetrievalMode,
)
from modules.studio.domain.template_export import TemplateExport
from modules.voice.contract import DEFAULT_VOICE


class DefinitionIO(OutModel):
    model: str = Field(min_length=1, max_length=40)        # rol; izinli olanlar GET /models (H18)
    system_prompt: str = Field(min_length=1)    # üst sınır kurumun kısıtı (assistant_prompt_max_chars), serviste
    tools: list[str] = Field(max_length=10)
    temperature: float = Field(default=0.2, ge=0, le=1)
    output_format: Literal["markdown", "text"] = "markdown"
    max_tool_calls: int = Field(default=8, ge=1, le=64)
    skills: list[str] = Field(default_factory=list[str], max_length=100)    # kurumun sınırı `skills_per_assistant`
    mcp: list[str] = Field(default_factory=list[str], max_length=100)   # bağlantı kısa adları; sınır mcp_per_assistant
    stream: bool = True                                           # cevap yazıldıkça aksın
    mcp_write: bool = False                                       # onaylı yazma (ADR-040)
    code_exec: bool = False                                       # kod çalıştırma, sandbox (ADR-042)
    api_write: Literal["off", "approve", "auto"] = "off"           # API'de yazma (ADR-046)
    api_auto_tools: list[str] = Field(default_factory=list[str])       # auto: onaysız çalışan yazma araçları
    delegates: list["DelegateIO"] = Field(default_factory=list["DelegateIO"], max_length=5)   # alt asistanlar (ADR-047)
    code_network: bool = False                                    # sandbox'tan izin listesine HTTPS (ADR-053)
    # Plan modu (PY): boş → `off`; kapalıyken iş akışı ve plan onayı 422 (eski `planning` yalnız saklı tanımda okunur)
    plan_mode: PlanMode | None = None
    # İş akışı (PY K2): satır sınırı kurumun `plan_steps_per_run` kısıtı (studio); boş → yok
    workflow: list["WorkflowStepIO"] | None = Field(default=None, max_length=WORKFLOW_MAX)
    subtasks: bool = False
    plan_approval: bool = False
    user_memory: bool = False                                     # kullanıcı belleği (AM5)
    assistant_memory: bool = False                                # asistan belleği (AM5)
    task_memory: bool = False                                     # otonom görevde görev belleği (OT O4)
    browser: bool = False                                         # web tarayıcısı (TA, ADR-078)
    browser_read_only: bool = False                               # tarayıcıda yalnızca adres açma ve okuma
    voice: "VoiceChannelIO | None" = None                         # ses kanalı (SES S6); yoksa kapalı
    retrieval_mode: RetrievalMode = DEFAULT_RETRIEVAL_MODE        # doküman araması kipi (RM)
    outcome: "OutcomeIO | None" = None                            # görüşme sonucu şeması (ADR-100); yoksa kapalı
    # Özetten sonra aynen kalan kısım, özet eşiğinin yüzdesi (BGD); boş → kurumun ayarı (context_summary_keep_pct)
    context_keep_pct: int | None = Field(default=None, ge=CONTEXT_KEEP_PCT_RANGE[0], le=CONTEXT_KEEP_PCT_RANGE[1])
    # Gelişmiş model ayarları (MAY): ad → değer; adlar ve aralık rolün modelinin şemasından (GET /models `sampling`),
    # boş alan gönderilmez (model kendi önerisiyle çalışır); bilinmeyen ad, bool ve dize burada 422, modelin şeması ve
    # aralığı studio'da (422 `sampling.<ad>`)
    sampling: dict[SamplingName, StrictFloat | StrictInt] | None = None
    # Koruma (KS): profil kimliği (boş → kurum varsayılanı) ve anlamsal denetim (boş → açık; K1). Kurumun profili
    # yoksa 404 `guard_profile_not_found`; taban anlamsal kategori zorluyorken `false` 409 `guard_semantic_required`
    guard_profile: UUID | None = None
    semantic_guard: bool | None = None
    # "Koruma kapalı" (KYR; boş → açık): `false` → bu asistanda profil kuralları uygulanmaz, kurum tabanı yine
    # uygulanır; profil seçiliyken 422 `validation_error`. Yetki asistanınki (`studio.assistants.manage`)
    guard_enabled: bool | None = None
    # Düşünme seviyesi (RE): rolün modelinin listesinden (GET /models `reasoning`); boş → gönderilmez (sunucu
    # varsayılanı). Listede olmayan 422 `validation_error` (`field: reasoning_effort`); şablon ve paket taşımaz
    reasoning_effort: ReasoningEffort | None = None
    # Sistem başına yazma izni (ARC): `mcp` içinden yazmaya açık olanlar; verilirse `mcp_write` ondan türetilir. Boş
    # liste hiçbiri; null / yok → "alan yok": kayıtlı liste korunur, listesiz eski asistanda izin seçili hepsi için
    mcp_write_connections: list[str] | None = Field(default=None, max_length=100)


class WorkflowStepIO(OutModel):
    """İş akışı satırı (PY K2): planın içermesi gereken adım; `required` → plan bu adımı atlayamaz."""
    text: str = Field(min_length=1, max_length=WORKFLOW_TEXT_MAX)
    required: bool = False


class VoiceChannelIO(OutModel):
    """Ses kanalı (SES S6, ADR-089): sesli görüşmede ses, karşılama, araya girme, sessizlik, süre, insana aktarma."""
    voice: str = Field(default=DEFAULT_VOICE, min_length=1, max_length=40)   # hazır ses ya da kurum sesinin UUID'si
    greeting: str = Field(default="", max_length=300)
    interruptions: bool = True
    silence_s: int = Field(default=20, ge=5, le=120)
    max_minutes: int = Field(default=10, ge=1, le=30)
    handoff: str = Field(default="", max_length=300)
    checklist: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=10)  # S6b
    filler: bool = True             # araç başlarken / cevap gecikince ara cümle (bekleme ifadeleri)
    silence_check: bool = True      # sessizlikte önce sor, sürerse vedalaşıp kapat
    filler_after_s: float = Field(default=2.0, ge=0, le=10, multiple_of=0.5)   # ara cümle bu süre cevap yoksa
    # Seste düşünme (RE): tanımın rolünün modelinin listesinden; boş → gönderilmez (sunucu varsayılanı, Qwen4 kapalı);
    # listede olmayan 422 (`field: voice.reasoning_effort`)
    reasoning_effort: ReasoningEffort | None = None


class OutcomeFieldIO(OutModel):
    """Görüşme sonucu alanı: makinenin okuduğu ad, tür, türün kuralı (aralık, değer listesi, uzunluk, tarih aralığı,
    para birimi) ve modele giden açıklama. Kural doğrulaması studio sözleşmesinde (`OutcomeField.validated`)."""
    key: str = Field(min_length=1, max_length=40)
    type: FieldType
    description: str = Field(default="", max_length=200)
    rule: dict[str, Any] = Field(default_factory=dict[str, Any])


class RecordWhenIO(OutModel):
    """Kayıt koşulu: yalnızca `field` alanı `equals` değerini aldıysa sonuç yazılır."""
    field: str = Field(min_length=1, max_length=40)
    equals: str | int | bool


class OutcomeIO(OutModel):
    """Görüşme sonucu şeması (ADR-100): varsayılan kapalı; açıkken görüşme sonrası analiz alanları dökümden çıkarır."""
    enabled: bool = False
    name: str = Field(default="", max_length=50)
    fields: list[OutcomeFieldIO] = Field(default_factory=list[OutcomeFieldIO], max_length=20)
    record_when: RecordWhenIO | None = None


class DelegateIO(OutModel):
    """Alt asistan: kurumun yayınlanmış başka bir asistanı; `when` modele ne zaman soracağını söyler."""
    assistant: str = Field(min_length=3, max_length=50)
    when: str = Field(min_length=1, max_length=300)


class EvaluationOut(OutModel):
    passed: int
    total: int
    date: str


class HowItWorksStepOut(OutModel):
    """Kartın "Nasıl çalışır" satırı (SGT); `optional`: kullanıcı isterse yapılan adım."""
    text: str
    note: str
    optional: bool


class TemplateOut(OutModel):
    slug: str
    version: int
    name: str
    description: str
    document_types: list[str]
    example_questions: list[str]
    verified: bool
    evaluation: EvaluationOut | None
    definition: DefinitionIO
    category: str = "Genel"         # şablon seçiminde süzgeç
    task_prompt: str = ""           # görev oluşturulurken önerilen istek (GK)
    published_at: datetime | None = None    # operatörün yayımladığı şablon (SK): "yeni" rozeti
    # SGT kart alanları; varsayılan değersiz isteğe bağlı (ADR-098 ek 2). Daraltılmayacak, çünkü ön yüz
    # `listed !== false` ve boş alanı "yok" diye okur; daraltma yalnızca test fikstürü değişikliği getirir.
    listed: bool | None = None      # false: seçim ızgarasında gösterilmez (vitrin düzeni; gizlilik değil)
    how_it_works: list[HowItWorksStepOut] | None = None
    data_note: str | None = None


def render(out: TemplateExport) -> str:
    head = ["# Hisar asistanından dışa aktarılan şablon. Kataloğa eklemeden önce gözden geçir (catalog/README.md):",
            "#   talimatta kuruma özgü bilgi, açıklama, kategori, örnek sorular."]
    if out.dropped:
        head.append("# Dosyaya girmeyenler (kuruma özgü): "
                    + ", ".join(f"{n} {kind}" for kind, n in out.dropped.items()))
    if out.cards:
        head.append("# önerilen bağlantılar: " + ", ".join(out.cards))
    body = yaml.safe_dump(out.document, allow_unicode=True, sort_keys=False, width=110)
    return "\n".join(head) + "\n" + body

