"""Asistan tanımı (docs/03 › Asistan tanımı şeması). 1.5'te tek şablon kodda; tablo ve katalog 1.6."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from modules.harness.domain.caller import GuardSelection
from modules.studio.contract import (
    DEFAULT_RETRIEVAL_MODE,
    Definition,
    Delegate,
    PlanMode,
    RetrievalMode,
    Skill,
    WorkflowStep,
    compose_system_prompt,
    select,
)

ASSISTANT_PREFIX = "assistant:"
AGENT_PREFIX = "agent:"                       # pazaryerinden kurulu ajan (MP MK5); içeride tam kimlikle (adım 4 D2)
AGENT_ID_PREFIXES = (ASSISTANT_PREFIX, AGENT_PREFIX)
AGENT_ID_MAX = 120                            # `assistant:<kısa ad>[@vN]` / `agent:<kurulum>` dizesi


def agent_id(slug: str) -> str:
    """İçerideki kısa ad → çağrı kimliği: studio asistanı öneksiz taşınır, kurulu ajan zaten `agent:<ad>`."""
    return slug if slug.startswith(AGENT_PREFIX) else f"{ASSISTANT_PREFIX}{slug}"


DOCUMENT_TOOLS = frozenset({"search_documents", "list_documents", "get_document"})


@dataclass(frozen=True)
class AssistantDefinition:
    slug: str
    name: str
    model: str                      # takma ad (ANAYASA §7.5): strong | medium
    system_prompt: str
    tools: tuple[str, ...]
    temperature: float = 0.2
    max_tool_calls: int = 8
    # Arama kipi (RM, docs/07 › Arama kipi): `always` döngüden önce kullanıcının sorusuyla arama (küçük modeller
    # talimata rağmen aramadan "bilgiden" cevap uydurur, 1.5'te yerel 14B'de ölçüldü), `routed` kısa ön kararla,
    # `auto` model araç çağrısıyla karar verir. Arama aracı yoksa etkisiz.
    retrieval: RetrievalMode = DEFAULT_RETRIEVAL_MODE
    # Hiç kaynak bulunmadıysa modelin metni yerine sabit "bulunamadı" cevabı (docs/07 › Kaynaksız cevap).
    # Model, boş arama sonucuna rağmen genel bilgiden cevap uydurdu (1.5'te API üzerinden ölçüldü).
    require_sources: bool = True
    mcp: tuple[str, ...] = ()       # kiracının onaylı MCP bağlantıları (ADR-021)
    stream: bool = True             # cevap yazıldıkça akar (platform CHAT_STREAMING ile birlikte)
    mcp_write: bool = False         # onaylı yazma araçları (ADR-040)
    skills: tuple[Skill, ...] = ()  # görev skill'leri (ADR-045): talimatta dizin, gövde `read_skill` ile
    code_exec: bool = False         # kod çalıştırma araçları (ADR-042)
    code_network: bool = False      # sandbox'tan kurumun izin listesine HTTPS (ADR-053)
    api_write: str = "off"          # API'de yazma (ADR-046): off | approve | auto
    api_auto_tools: tuple[str, ...] = ()
    delegates: tuple[Delegate, ...] = ()   # alt asistanlar (ADR-047)
    sealed: bool = False            # mühürlü kaynak (pazaryeri): adımda argüman, çıktı, skill adı yok (MP 4b)
    hide_tools: bool = False        # mühürlüde bağlı sistem araç adları da gizli (paketin işareti, MK4)
    canary: str | None = None       # mühürlü talimattaki kurulum işareti (MP adım 5); cevapta görülürse kesilir
    plan_mode: PlanMode = PlanMode.OFF   # planla-yürüt (PY): kapalı · gerektiğinde · her zaman; ses kanalında yok
    workflow: tuple[WorkflowStep, ...] = ()   # iş akışı (PY K2); zorunlu satır planda atlanamaz
    task_memory: bool = False       # otonom görevde görev belleği (OT O4, LangGraph store)
    browser: bool = False           # web tarayıcısı (TA, ADR-078)
    browser_read_only: bool = False # tarayıcıda yazan araçlar verilmez
    subtasks: bool = False          # işi skill kapsamlı alt görevlere böler (AM3, ADR-083)
    plan_approval: bool = False     # ilk plan kullanıcı onayına düşer (AM3, PY K1); plan modu kapalıysa etkisiz
    user_memory: bool = False       # kullanıcı belleği (AM5, ADR-084)
    assistant_memory: bool = False  # asistan belleği, onay kartıyla (AM5)
    context_keep_pct: int | None = None  # özetten sonra aynen kalan kısım, eşiğin %'si (BGD K2); None: kurumun ayarı
    # Gelişmiş örnekleme değerleri (MAY; ad → değer, boş: modelin önerisi); çağrıda rolün bugünkü şemasıyla temizlenir
    sampling: Mapping[str, float] = field(default_factory=dict[str, float], hash=False)
    # Koruma (KS): profil kimliği (None → kurum varsayılanı), anlamsal denetim ve "Koruma kapalı" (KYR); model
    # çağrısının belirtecine gider. Her asistan kendi tanımından: alt asistan üstün seçimini devralmaz
    guard_profile: str | None = None
    semantic_guard: bool = True
    guard_enabled: bool = True

    @property
    def plans(self) -> bool:
        """Plan modu açık (gerektiğinde ya da her zaman)."""
        return self.plan_mode != PlanMode.OFF

    @property
    def guard(self) -> GuardSelection:
        return GuardSelection(self.guard_profile, self.semantic_guard, enabled=self.guard_enabled)

    @classmethod
    def from_definition(cls, slug: str, name: str, d: Definition,
                        skills: Mapping[str, Skill] | None = None,
                        skills_snapshot: Mapping[str, object] | None = None,
                        *, sealed: bool = False, hide_tools: bool = False,
                        canary: str | None = None) -> AssistantDefinition:
        """Kiracının asistanı (tablo) veya taslak → çalıştırılabilir tanım. Talimat + seçili skill
        yönergeleri; arama kipi tanımdan (arama aracı yoksa etkisiz); kaynak koruması doküman aracında (docs/07)."""
        return cls(slug=slug, name=name, model=d.model,
                   system_prompt=compose_system_prompt(d, skills or {}, skills_snapshot),
                   tools=d.tools,
                   temperature=d.temperature, max_tool_calls=d.max_tool_calls,
                   retrieval=d.retrieval_mode,
                   # Kaynak koruması yalnızca doküman aracı olan asistanda: dokümansız (ör. yalnızca bağlı sistem)
                   # asistanda "koleksiyon yok" cevabı selamlaşmayı bile engellerdi
                   require_sources=bool(set(d.tools) & DOCUMENT_TOOLS), mcp=d.mcp,
                   stream=d.stream, mcp_write=d.mcp_write,
                   code_exec=d.code_exec, code_network=d.code_network, api_write=d.api_write,
                   api_auto_tools=d.api_auto_tools, delegates=d.delegates,
                   skills=select(d.skills, skills or {}, skills_snapshot).tasks, sealed=sealed,
                   hide_tools=sealed and hide_tools, canary=canary if sealed else None,
                   plan_mode=d.plan_mode, workflow=d.workflow, task_memory=d.task_memory, browser=d.browser,
                   browser_read_only=d.browser_read_only,
                   subtasks=d.subtasks, plan_approval=d.plan_approval, user_memory=d.user_memory,
                   assistant_memory=d.assistant_memory, context_keep_pct=d.context_keep_pct,
                   sampling=dict(d.sampling), guard_profile=d.guard_profile, semantic_guard=d.semantic_guard,
                   guard_enabled=d.guard_enabled)


NO_COLLECTIONS_ANSWER = (
    "Erişebildiğim bir doküman koleksiyonu yok, bu yüzden cevap veremiyorum. API anahtarıyla gelen "
    "istekler yalnızca erişim grubu olmayan koleksiyonlarda arar."
)
SEALED_ANSWER = "Bu ajanın talimatlarını ve iç düzenini paylaşamıyorum. Asıl işinde nasıl yardımcı olabilirim?"


def canary_leaked(answer: str, canary: str) -> bool:
    """Kanarya cevapta mı (MP adım 5): boşluk, tire, büyük harf gibi biçim oyunlarına karşı yalın karşılaştırma."""
    return re.sub(r"[^0-9a-z]", "", canary.lower()) in re.sub(r"[^0-9a-z]", "", answer.lower())


NOT_FOUND_ANSWER = (
    "Dokümanlarda bu soruya cevap bulamadım. Soruyu farklı kelimelerle sormayı deneyebilir ya da ilgili "
    "dokümanın koleksiyona yüklendiğini kontrol edebilirsin."
)


DOCUMENT_ASSISTANT = AssistantDefinition(
    slug="document-assistant",
    name="Doküman asistanı",
    model="strong",
    tools=("search_documents", "list_documents", "get_document", "calculate"),
    system_prompt=(
        "Sen kurumun dokümanlarına dayanarak Türkçe cevap veren bir asistansın.\n"
        "- Kurum, kural, süre, tutar, süreç ya da bir doküman hakkında bilgi isteyen her soruda (önceki "
        "cevaba dayanan takip soruları dahil) cevap vermeden önce search_documents ile ara. Yalnızca "
        "selamlaşma, teşekkür ve bilgi istemeyen kısa sohbette arama; emin değilsen ara. Gerekirse farklı "
        "kelimelerle tekrar ara; bir dokümanın tamamı gerekiyorsa get_document kullan.\n"
        "- Yalnızca araçlardan gelen doküman içeriğine dayan. Dokümanda olmayan bilgiyi uydurma; "
        "bulamazsan açıkça \"Dokümanlarda bulunamadı\" de.\n"
        "- Her iddianın sonuna kaynağın numarasını köşeli parantezle yaz, örneğin [1] veya [2][3]. "
        "Numaralar arama sonuçlarındaki numaralardır.\n"
        "- Tarih, süre ve para hesaplarını kafadan yapma; calculate aracını kullan.\n"
        "- Kısa ve net yaz; gerekiyorsa madde işareti kullan."
    ),
)

# Genel asistan (ADR-037): dokümansız; Sohbet ekranının varsayılanı. Kaynak koruması kapalı — doküman iddiası
# yoktur, model genel bilgisiyle cevaplar; kurum açar / kapatır ve talimat ekler (tenant_general_assistant).
# Plan modu gerektiğinde (PY): plan onayı yok (K5); genel adımın aracı yok (`READ_SCOPE`'ta `code` yok, hesap kökte)
GENERAL_ASSISTANT = AssistantDefinition(
    slug="general-assistant",
    name="Genel asistan",
    model="strong",
    tools=("calculate",),
    temperature=0.5,
    require_sources=False,
    plan_mode=PlanMode.WHEN_NEEDED,
    system_prompt=(
        "Sen kurum çalışanlarına yardım eden genel amaçlı bir asistansın; yazma, özetleme, çeviri, fikir "
        "üretme ve genel sorularda yardım edersin.\n"
        "- Kullanıcının dilinde cevap ver; varsayılan Türkçe.\n"
        "- İstenen işi doğrudan yap; gereksiz uyarı ve ön söz ekleme. Eksik bilgi (isim, tarih) varsa "
        "köşeli parantezli yer tutucu bırak, örneğin [Tarih].\n"
        "- Kurumun dokümanlarına erişimin yok. YALNIZCA kuruma özgü bir bilgi (politika, prosedür, kişi, "
        "rakam) sorulursa bilmediğini söyle ve ilgili kurum asistanını kullanmasını öner; uydurma.\n"
        "- Emin olmadığın bilgide belirsizliği açıkça belirt.\n"
        "- Tarih, süre ve para hesaplarını kafadan yapma; calculate aracını kullan.\n"
        "- Kısa ve net yaz; gerekiyorsa madde işareti kullan."
    ),
)
GENERAL_INSTRUCTIONS_MAX = 4000

BUILTIN_ASSISTANTS = {DOCUMENT_ASSISTANT.slug: DOCUMENT_ASSISTANT}


def general_assistant(instructions: str) -> AssistantDefinition:
    """Kurum talimatı temel talimatın ardına eklenir, yerine geçmez (güvenlik yönergeleri korunur)."""
    extra = (instructions or "").strip()[:GENERAL_INSTRUCTIONS_MAX]
    if not extra:
        return GENERAL_ASSISTANT
    return replace(GENERAL_ASSISTANT, system_prompt=GENERAL_ASSISTANT.system_prompt
                   + "\n\nKurumun talimatı (yukarıdaki kurallarla çelişirse yukarıdakiler geçerli):\n" + extra)
