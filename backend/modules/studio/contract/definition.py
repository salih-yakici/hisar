"""Asistan tanımı (docs/03 › Asistan tanımı şeması, docs/07): portal doğrular ve saklar, harness çalıştırır."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from hisar_core.text import clean_text
from modules.inference.contract import SAMPLING_BOUNDS, SamplingParam, clean_sampling
from modules.studio.contract.outcome import OutcomeSchema
from modules.studio.contract.skills import Skill, select
from modules.voice.contract import DEFAULT_VOICE

# --- Asistan tanımı (docs/03 › Asistan tanımı şeması, docs/07) ------------------------------------------------
BUILTIN_TOOLS = ("search_documents", "list_documents", "get_document", "calculate", "web_search", "create_presentation")
MODELS = ("strong", "medium")                    # takma ad (ANAYASA §7.5)
OUTPUT_FORMATS = ("markdown", "text")
SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")
# Kurum bağlamı olmayan doğrulamanın (şablon, paket) tavanı; kurumda `assistant_prompt_max_chars` kısıtı geçerli
PROMPT_MAX = 20000
NAME_MAX = 80
DESCRIPTION_MAX = 500
VOICE_ID_MAX, VOICE_LINE_MAX = 40, 300                        # ses kanalı: ses kimliği, açılış / devir cümlesi
SILENCE_MIN_S, SILENCE_MAX_S, CALL_MAX_MINUTES = 5, 120, 30
MAX_TOOL_CALLS = 64                # tavan; koşuda kurumun agent_max_turns kısıtı da ayrıca keser (TB1.3)
DEFAULT_TOOL_CALLS = 8             # kayıtlı tanımların varsayılanı (parmak izi değişmesin)
MAX_SKILLS = 100                   # tavan (şablon, paket, koşu); kurumun sınırı `skills_per_assistant` (KA)
INSTALLED_AGENT = re.compile(r"agent:[a-z0-9][a-z0-9-]{1,62}")   # pazaryerinden kurulu ajan (MP adım 4)
RESERVED_SLUGS = frozenset({"document-assistant", "general-assistant", "draft"})   # yerleşik + taslak (docs/03)
DRAFT_SLUG = "draft"
MAX_MCP = 100                                     # üst sınır; kurumun sınırı `mcp_per_assistant` (ADR-048)
API_WRITE_MODES = ("off", "approve", "auto")     # API'de yazma (ADR-046): kapalı / uygulama onaylar / listede otomatik
MAX_AUTO_TOOLS = 20
TOOL_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,120}")
MCP_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,30}[a-z0-9]")
MAX_DELEGATES = 5                                 # üst sınır; kurumun sınırı `delegates_per_assistant` (ADR-047)
DELEGATE_WHEN_MAX = 300
# Özetten sonra aynen kalan kısım (BGD K2): asistanın değeri kurumun `context_summary_keep_pct` ayarının yerine geçer;
# aralık kurum ayarınınkiyle aynı (tek kaynak `BOUNDS`)
CONTEXT_KEEP_PCT_RANGE = BOUNDS[Limit.CONTEXT_SUMMARY_KEEP_PCT]
# Model şeması verilmeyen doğrulamada (taslak, ölçüm kurulumu) gelişmiş ayar yalnızca ad ve geçerli sınıra göre (MAY)
_ANY_SAMPLING = tuple(SamplingParam(n, i, lo, hi, lo) for n, (i, lo, hi) in SAMPLING_BOUNDS.items())


class RetrievalMode(StrEnum):
    """Doküman araması kipi (RM, docs/07 › Arama kipi): ilk turda aramaya kim karar verir."""
    AUTO = "auto"            # model karar verir (araç çağrısı; LangGraph agentic RAG)
    ROUTED = "routed"        # kısa ön karar; gerekiyorsa ön arama
    ALWAYS = "always"        # her ilk turda ön arama


# Anahtarı olmayan tanımın kipi (RM K4): bugünkü davranış. Yeni asistan ve doküman şablonları `auto` yazar (AKK).
# Varsayılan sözlüğe yazılmaz: kayıtlı sürümlerin parmak izi ve davranışı değişmez
DEFAULT_RETRIEVAL_MODE = RetrievalMode.ALWAYS
_RETRIEVAL_VALUES = frozenset(m.value for m in RetrievalMode)


def _retrieval_mode(value: object) -> RetrievalMode:
    """Saklı değer: bilinmeyen ya da eksik → varsayılan (saklanan veri zaten doğrulanmış; geri alma sonrası okuma
    bozulmasın)."""
    return RetrievalMode(value) if isinstance(value, str) and value in _RETRIEVAL_VALUES else DEFAULT_RETRIEVAL_MODE


def _sampling(value: object) -> dict[str, float]:
    """Saklı değer: sayı olmayan (`bool` dahil) atlanır; ad ve aralık `validated`'da (MAY)."""
    items = value.items() if is_object(value) else ()
    return {str(k): v for k, v in items if not isinstance(v, bool) and isinstance(v, int | float)}


def _keep_pct(value: object) -> int | None:
    """Saklı değer: tamsayı değilse (`bool` dahil) kurum ayarı (None); saklanan veri zaten doğrulanmış."""
    return value if type(value) is int else None


@dataclass(frozen=True)
class Delegate:
    """Alt asistan (ADR-047): kurumun yayınlanmış başka bir asistanı, `ask_assistant` aracıyla çağrılır."""
    assistant: str            # kısa ad
    when: str                 # ne zaman çağrılacağı (modele araç açıklaması olarak gider)


CHECKLIST_MAX, CHECKLIST_ITEM_MAX = 10, 200
FILLER_AFTER_S, FILLER_AFTER_MAX = 2.0, 10.0      # ses kanalı: ara cümle gecikmesi (asistan ayarı)


@dataclass(frozen=True)
class VoiceChannel:
    """Ses kanalı (SES S6, ADR-089): asistanla sesli görüşme. `voice`: ses kimliği (hazır ses ya da kurum sesinin
    UUID'si); `interruptions`: kullanıcı söze girince asistan susar; `silence_s`: sessizlikte görüşme kapanır;
    `max_minutes`: en uzun görüşme; `handoff`: insana aktarma istenince söylenecek cümle (aktarma S7'de santralle);
    `checklist`: kalite kontrol listesi (S6b; görüşme analizinde madde madde değerlendirilir)."""
    voice: str = DEFAULT_VOICE
    greeting: str = ""
    interruptions: bool = True
    silence_s: int = 20
    max_minutes: int = 10
    handoff: str = ""
    checklist: tuple[str, ...] = ()
    filler: bool = True                     # araç başlarken / cevap gecikince ara cümle (bekleme ifadeleri, göç 0096)
    silence_check: bool = True              # sessizlikte önce sor, sürerse vedalaşıp kapat (kapalıysa doğrudan kapanır)
    filler_after_s: float = FILLER_AFTER_S  # araç başlayınca ara cümle bu süre içinde cevap gelmezse söylenir

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if not self.checklist:              # boşken sözlüğe girmez: eski tanımların parmak izi değişmez
            d.pop("checklist")
        else:
            d["checklist"] = list(self.checklist)
        for flag in ("filler", "silence_check"):    # açıkken (varsayılan) sözlüğe girmez: parmak izi değişmez
            if d[flag]:
                d.pop(flag)
        if self.filler_after_s == FILLER_AFTER_S:   # varsayılanken sözlüğe girmez: parmak izi değişmez
            d.pop("filler_after_s")
        return d

    def validated(self) -> VoiceChannel:
        """Sınırlar (portal şemasıyla aynı): ses kimliği 1–40, cümleler ≤ 300 (boşluk düzeltilir), sessizlik 5–120 sn,
        süre 1–30 dk, kontrol listesi en çok 10 madde, madde ≤ 200 (boş madde atlanır, tekrar birleşir), ara cümle
        gecikmesi 0–10 sn (0,5'lik adım)."""
        voice = self.voice.strip()
        greeting, handoff = (" ".join(unicodedata.normalize("NFC", x).split()) for x in (self.greeting, self.handoff))
        if not 1 <= len(voice) <= VOICE_ID_MAX or len(greeting) > VOICE_LINE_MAX or len(handoff) > VOICE_LINE_MAX:
            raise AppError("validation_error", 422,
                           f"Ses kanalı: ses 1–{VOICE_ID_MAX}, cümleler en çok {VOICE_LINE_MAX} karakter")
        if not SILENCE_MIN_S <= self.silence_s <= SILENCE_MAX_S or not 1 <= self.max_minutes <= CALL_MAX_MINUTES:
            raise AppError("validation_error", 422, f"Ses kanalı: sessizlik {SILENCE_MIN_S}–{SILENCE_MAX_S} sn, "
                                                    f"süre 1–{CALL_MAX_MINUTES} dk")
        if not 0 <= self.filler_after_s <= FILLER_AFTER_MAX or (self.filler_after_s * 2) % 1:
            raise AppError("validation_error", 422, "Ses kanalı: ara cümle gecikmesi 0–10 sn, 0,5 sn adımla")
        items = tuple(dict.fromkeys(x for x in (" ".join(unicodedata.normalize("NFC", c).split())
                                                for c in self.checklist) if x))
        if len(items) > CHECKLIST_MAX or any(len(x) > CHECKLIST_ITEM_MAX for x in items):
            raise AppError("validation_error", 422,
                           f"Kalite kontrol listesi: en çok {CHECKLIST_MAX} madde, madde en çok {CHECKLIST_ITEM_MAX} "
                           "karakter")
        return VoiceChannel(voice, greeting, bool(self.interruptions), self.silence_s, self.max_minutes, handoff,
                            items, bool(self.filler), bool(self.silence_check), float(self.filler_after_s))

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> VoiceChannel:
        return cls(voice=str(d.get("voice") or DEFAULT_VOICE), greeting=str(d.get("greeting") or ""),
                   interruptions=bool(d.get("interruptions", True)), silence_s=int(d.get("silence_s", 20)),
                   max_minutes=int(d.get("max_minutes", 10)), handoff=str(d.get("handoff") or ""),
                   checklist=tuple(str(x) for x in d.get("checklist") or () if isinstance(x, str)),
                   filler=bool(d.get("filler", True)), silence_check=bool(d.get("silence_check", True)),
                   filler_after_s=float(d.get("filler_after_s", FILLER_AFTER_S)))


@dataclass(frozen=True)
class Definition:
    model: str
    system_prompt: str
    tools: tuple[str, ...]
    temperature: float = 0.2
    output_format: str = "markdown"
    max_tool_calls: int = DEFAULT_TOOL_CALLS
    skills: tuple[str, ...] = ()          # skill deposu (ADR-045): platform ya da kurumun yayınlanmış skill'leri
    mcp: tuple[str, ...] = ()             # kiracının onaylı MCP bağlantılarının kısa adları (ADR-021)
    stream: bool = True                   # cevap yazıldıkça akar (platform CHAT_STREAMING kapalıysa etkisiz)
    # Onaylı yazma (ADR-040): bağlantıların yazma araçları portal sohbetinde, kullanıcı onayıyla çalışır
    mcp_write: bool = False
    # Kod çalıştırma (ADR-042): sandbox'ta Python / komut, dosya üretimi. Varsayılan kapalı; portal ve önizlemede
    code_exec: bool = False
    # API'de yazma (ADR-046): yalnızca onaylı yazma açıkken anlamlı; `auto`: listedeki araçlar onaysız çalışır
    api_write: str = "off"
    api_auto_tools: tuple[str, ...] = ()
    delegates: tuple[Delegate, ...] = ()  # alt asistanlar (ADR-047): derinlik 1, yazma yok
    # Sandbox ağ çıkışı (ADR-053); kapalıyken sözlükte yok (eski tanımların parmak izi değişmesin)
    code_network: bool = False
    # Otonom görev (OT O4, kademe 3–4 görevlerinde): uzun işte plan (LangChain TodoListMiddleware) ve görev belleği
    # (LangGraph store); kapalıyken sözlükte yok (eski tanımların parmak izi değişmesin)
    planning: bool = False
    task_memory: bool = False
    # Web tarayıcısı (TA, ADR-078): kurumun izin listesindeki sitelerde gezinme, okuma, onaylı form doldurma;
    # kapalıyken sözlükte yok
    browser: bool = False
    browser_read_only: bool = False     # adres açar ve okur; tıklama, yazma, form yok
    # Alt görev (AM3, ADR-083): orkestratör işi skill kapsamlı alt ajanlara böler; kök tek yazma işini kendisi yapar,
    # büyük işleri alt göreve böler; plan onayı: ilk plan kullanıcıya sorulur. Kapalıyken sözlükte yok
    subtasks: bool = False
    plan_approval: bool = False
    # Bellek (AM5, ADR-084): kullanıcının tercihleri, asistana özgü bilgi; kapalıyken sözlükte yok
    user_memory: bool = False
    assistant_memory: bool = False
    # Ses kanalı (SES S6, ADR-089): None → kapalı, sözlükte yok (eski tanımların parmak izi değişmesin)
    voice: VoiceChannel | None = None
    # Doküman araması kipi (RM): varsayılanken sözlükte yok; yalnızca `search_documents` araçlı tanımda anlamlı
    retrieval_mode: RetrievalMode = DEFAULT_RETRIEVAL_MODE
    # Görüşme sonucu şeması (ADR-100, GS): None → yok, sözlükte yok (eski tanımların parmak izi değişmesin)
    outcome: OutcomeSchema | None = None
    # Özetten sonra aynen kalan kısım, özet eşiğinin yüzdesi (BGD): None → kurumun ayarı, sözlükte yok (parmak izi)
    context_keep_pct: int | None = None
    # Gelişmiş model ayarları (MAY): ad → değer, rolün modelinin şemasından (models.toml); boşken sözlükte yok
    sampling: Mapping[str, float] = field(default_factory=dict[str, float], hash=False)   # tanım hash'lenebilir kalır
    # Koruma: profil (None → kurum varsayılanı), anlamsal (K1), "Koruma kapalı" (KYR: yalnızca taban); varsayılan yok
    guard_profile: str | None = None
    semantic_guard: bool = True
    guard_enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        d = {**asdict(self), "tools": list(self.tools), "skills": list(self.skills), "mcp": list(self.mcp),
             "api_auto_tools": list(self.api_auto_tools),
             "delegates": [{"assistant": d.assistant, "when": d.when} for d in self.delegates]}
        for flag in ("code_network", "planning", "task_memory", "browser", "browser_read_only", "subtasks",
                     "plan_approval", "user_memory", "assistant_memory"):
            if not getattr(self, flag):
                d.pop(flag)
        if self.voice is None:
            d.pop("voice")
        else:
            d["voice"] = self.voice.to_dict()
        if self.retrieval_mode == DEFAULT_RETRIEVAL_MODE:
            d.pop("retrieval_mode")
        else:
            d["retrieval_mode"] = str(self.retrieval_mode)
        if self.outcome is None:
            d.pop("outcome")
        else:
            d["outcome"] = self.outcome.to_dict()
        if self.context_keep_pct is None:
            d.pop("context_keep_pct")
        if not self.sampling:
            d.pop("sampling")
        if self.guard_profile is None:
            d.pop("guard_profile")
        for on in ("semantic_guard", "guard_enabled"):          # varsayılanı açık: açıkken sözlükte yok
            if getattr(self, on):
                d.pop(on)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Definition:
        return cls(model=str(d.get("model", "strong")), system_prompt=str(d.get("system_prompt", "")),
                   tools=tuple(d.get("tools") or ()), temperature=float(d.get("temperature", 0.2)),
                   output_format=str(d.get("output_format", "markdown")),
                   max_tool_calls=int(d.get("max_tool_calls", DEFAULT_TOOL_CALLS)),
                   skills=tuple(d.get("skills") or ()), mcp=tuple(d.get("mcp") or ()),
                   stream=bool(d.get("stream", True)), mcp_write=bool(d.get("mcp_write", False)),
                   code_exec=bool(d.get("code_exec", False)), api_write=str(d.get("api_write") or "off"),
                   api_auto_tools=tuple(d.get("api_auto_tools") or ()),
                   delegates=tuple(Delegate(str(x.get("assistant", "")), str(x.get("when", "")))
                                   for x in d.get("delegates") or () if is_object(x)),
                   code_network=bool(d.get("code_network", False)), planning=bool(d.get("planning", False)),
                   task_memory=bool(d.get("task_memory", False)), browser=bool(d.get("browser", False)),
                   browser_read_only=bool(d.get("browser_read_only", False)),
                   subtasks=bool(d.get("subtasks", False)), plan_approval=bool(d.get("plan_approval", False)),
                   user_memory=bool(d.get("user_memory", False)),
                   assistant_memory=bool(d.get("assistant_memory", False)),
                   voice=VoiceChannel.from_dict(d["voice"]) if isinstance(d.get("voice"), dict) else None,
                   retrieval_mode=_retrieval_mode(d.get("retrieval_mode")),
                   outcome=OutcomeSchema.from_dict(d["outcome"]) if is_object(d.get("outcome")) else None,
                   context_keep_pct=_keep_pct(d.get("context_keep_pct")), sampling=_sampling(d.get("sampling")),
                   guard_profile=str(d["guard_profile"]) if d.get("guard_profile") else None,
                   semantic_guard=d.get("semantic_guard") is not False,
                   guard_enabled=d.get("guard_enabled") is not False)

    def validated(self, max_tools: int, known_skills: frozenset[str] | set[str] | None = None,
                  known_mcp: frozenset[str] | set[str] | None = None, max_mcp: int = MAX_MCP,
                  models: frozenset[str] | None = None, max_prompt: int = PROMPT_MAX,
                  max_skills: int = MAX_SKILLS,
                  sampling_params: Mapping[str, Sequence[SamplingParam]] | None = None) -> Definition:
        """Kullanıcı girdisi → temiz tanım; kural dışı → AppError(validation_error / tool_limit_reached).
        `models`: kurumun seçebileceği roller (inference kataloğu, H18); verilmezse yerleşik roller.
        `sampling_params`: rol → modelin örnekleme şeması (MAY); verilmezse yalnızca ad ve geçerli sınır."""
        prompt, tools = self._basics(max_tools, models, max_prompt)
        skills, mcp, auto = self._links(known_skills, known_mcp, max_mcp, max_skills)
        delegates = self._delegates()
        write = bool(self.mcp_write) and bool(mcp)
        api_write = self.api_write if write else "off"          # onaylı yazma kapalıysa API'de de yok
        return Definition(self.model, prompt, tools, round(self.temperature, 2), self.output_format,
                          self.max_tool_calls, skills, mcp, bool(self.stream), write, bool(self.code_exec),
                          api_write, auto if api_write == "auto" else (), tuple(delegates.values()),
                          code_network=bool(self.code_network) and bool(self.code_exec),
                          planning=bool(self.planning), task_memory=bool(self.task_memory),
                          browser=bool(self.browser), browser_read_only=bool(self.browser_read_only),
                          subtasks=bool(self.subtasks), assistant_memory=bool(self.assistant_memory),
                          plan_approval=bool(self.plan_approval), user_memory=bool(self.user_memory),
                          voice=self.voice.validated() if self.voice else None,
                          retrieval_mode=self._retrieval(tools), outcome=self._outcome(),
                          context_keep_pct=self._keep_pct(), sampling=self._sampling(sampling_params),
                          guard_profile=self.guard_profile, semantic_guard=bool(self.semantic_guard),
                          guard_enabled=bool(self.guard_enabled))

    def _keep_pct(self) -> int | None:
        """Özetten sonra kalan kısım: boş (kurum ayarı) ya da kurum ayarının aralığında tamsayı; dışı → 422."""
        value: object = self.context_keep_pct
        if value is None:
            return None
        low, high = CONTEXT_KEEP_PCT_RANGE
        if type(value) is not int or not low <= value <= high:       # `bool` tamsayı sayılmaz
            raise AppError("validation_error", 422, f"Özetten sonra kalan kısım {low}–{high} arası tamsayı olmalı",
                           [{"field": "context_keep_pct", "issue": f"range:{low}-{high}"}])
        return value

    def _sampling(self, params: Mapping[str, Sequence[SamplingParam]] | None) -> dict[str, float]:
        """Gelişmiş model ayarları: şemada olmayan ad, aralık dışı ya da tamsayı alanda kesirli değer → 422."""
        kept, dropped = clean_sampling(self.sampling, _ANY_SAMPLING if params is None else params.get(self.model, ()))
        if dropped:
            raise AppError("validation_error", 422, f"Bu model için geçersiz parametre: {', '.join(dropped)}",
                           [{"field": f"sampling.{name}", "issue": "invalid"} for name in dropped])
        return kept

    def _outcome(self) -> OutcomeSchema | None:
        """Sonuç şeması: boş ve kapalıysa saklanmaz (None) — parmak izi değişmesin."""
        if self.outcome is None:
            return None
        clean = self.outcome.validated()
        return clean if clean.enabled or clean.fields else None

    def _basics(self, max_tools: int, models: frozenset[str] | None, max_prompt: int) -> tuple[str, tuple[str, ...]]:
        """Talimat, model, çıktı biçimi, yerleşik araçlar, sıcaklık, tur sayısı."""
        prompt = unicodedata.normalize("NFC", self.system_prompt).strip()
        if not prompt or len(prompt) > max_prompt:
            raise AppError("validation_error", 422, f"Sistem promptu 1–{max_prompt} karakter olmalı",
                           [{"field": "system_prompt", "issue": f"max:{max_prompt}"}])
        allowed = models if models is not None else frozenset(MODELS)
        if self.model not in allowed:
            raise AppError("validation_error", 422, f"Model: {', '.join(sorted(allowed))}")
        if self.output_format not in OUTPUT_FORMATS:
            raise AppError("validation_error", 422, f"Çıktı biçimi: {', '.join(OUTPUT_FORMATS)}")
        tools = tuple(dict.fromkeys(self.tools))
        unknown = [t for t in tools if t not in BUILTIN_TOOLS]
        if unknown:
            raise AppError("validation_error", 422, f"Bilinmeyen araç: {', '.join(unknown)}")
        if len(tools) > max_tools:
            raise AppError("tool_limit_reached", 409, f"Asistan başına en fazla {max_tools} araç")
        if not 0 <= self.temperature <= 1:
            raise AppError("validation_error", 422, "Sıcaklık 0–1 arası olmalı")
        if not 1 <= self.max_tool_calls <= MAX_TOOL_CALLS:
            raise AppError("validation_error", 422, f"Araç turu 1–{MAX_TOOL_CALLS} arası olmalı")
        return prompt, tools

    def _retrieval(self, tools: tuple[str, ...]) -> RetrievalMode:
        """Değer kümesi dışı → 422; `search_documents` yoksa varsayılana iner (anlamsız ayar saklanmaz)."""
        value = str(self.retrieval_mode)
        if value not in _RETRIEVAL_VALUES:
            raise AppError("validation_error", 422, f"Arama kipi: {', '.join(sorted(_RETRIEVAL_VALUES))}")
        return RetrievalMode(value) if "search_documents" in tools else DEFAULT_RETRIEVAL_MODE

    def _links(self, known_skills: frozenset[str] | set[str] | None, known_mcp: frozenset[str] | set[str] | None,
               max_mcp: int, max_skills: int) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
        """Skill'ler, bağlı sistemler, API yazma kipi ve otomatik araçlar."""
        skills = tuple(dict.fromkeys(self.skills))
        if len(skills) > min(max_skills, MAX_SKILLS):
            raise AppError("validation_error", 422, f"En fazla {min(max_skills, MAX_SKILLS)} skill")
        if known_skills is not None and (unknown_skills := [k for k in skills if k not in known_skills]):
            raise AppError("validation_error", 422, f"Bilinmeyen skill: {', '.join(unknown_skills)}")
        mcp = tuple(dict.fromkeys(self.mcp))
        cap = min(max_mcp, MAX_MCP)
        if len(mcp) > cap or not all(MCP_SLUG.fullmatch(m) for m in mcp):
            raise AppError("validation_error", 422, f"En fazla {cap} bağlı sistem")
        if known_mcp is not None and (unknown_mcp := [m for m in mcp if m not in known_mcp]):
            raise AppError("validation_error", 422, f"Onaylı olmayan MCP bağlantısı: {', '.join(unknown_mcp)}")
        if self.api_write not in API_WRITE_MODES:
            raise AppError("validation_error", 422, f"API'de yazma: {', '.join(API_WRITE_MODES)}")
        auto = tuple(dict.fromkeys(self.api_auto_tools))
        if len(auto) > MAX_AUTO_TOOLS or not all(TOOL_NAME.fullmatch(t) for t in auto):
            raise AppError("validation_error", 422, f"Otomatik araç listesi en çok {MAX_AUTO_TOOLS} geçerli ad")
        return skills, mcp, auto

    def _delegates(self) -> dict[str, Delegate]:
        delegates: dict[str, Delegate] = {}
        for x in self.delegates:
            slug = x.assistant.strip()
            if not (INSTALLED_AGENT.fullmatch(slug) or SLUG_PATTERN.match(slug) and slug not in RESERVED_SLUGS):
                raise AppError("delegate_invalid", 422, f"Geçersiz alt asistan: {slug[:60]}")
            when = clean_text(x.when, DELEGATE_WHEN_MAX, 'Alt asistan için "ne zaman"', min_len=1)
            delegates.setdefault(slug, Delegate(slug, when))
        if len(delegates) > MAX_DELEGATES:
            raise AppError("validation_error", 422, f"En fazla {MAX_DELEGATES} alt asistan")
        return delegates


def fingerprint(definition: Definition, collection_ids: Iterable[UUID | str]) -> str:
    """Asistanın çalışan içeriğinin parmak izi (ADR-043): tanım + koleksiyonlar. Taslak yayınla aynı mı, son
    değerlendirme bu taslakla mı koştu — ikisi bununla karşılaştırılır."""
    payload = {"definition": definition.to_dict(), "collections": sorted(str(c) for c in collection_ids)}
    return canonical_digest(payload)


def compose_system_prompt(definition: Definition, skills: Mapping[str, Skill],
                          snapshot: Mapping[str, object] | None = None) -> str:
    """Asistan talimatı + seçili **biçim** skill'lerinin yönergeleri. Görev skill'leri talimata girmez (yalnızca
    dizin, `read_skill` ile yüklenir; ADR-045). Yayın sürümü skill'i kendi anlık görüntüsünden alır (`snapshot`,
    ADR-043); yoksa canlı depo. Bilinmeyen skill atlanır."""
    extra = [s.instruction for s in select(definition.skills, skills, snapshot).formats]
    if not extra:
        return definition.system_prompt
    return definition.system_prompt + "\n\nEk yönergeler:\n" + "\n".join(f"- {e.strip()}" for e in extra)


