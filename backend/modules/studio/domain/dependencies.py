"""Asistan bağımlılık uyarıları (ADR-049): saf hesap, tablo yok — istekte kurumun güncel durumundan çıkarılır.

Taslak ve kanallarda çalışan sürümler (üretim / test) ayrı ayrı denetlenir. Çalışan asistan durdurulmaz; uyarı
yalnızca görünür kılar. Yayındaki sürüm skill'i kendi kopyasıyla çalıştırır → orada skill kaybı "bilgi"dir.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from hisar_core.digest import canonical_digest
from hisar_core.resource_access import effective_groups
from modules.connections.contract import ConnectionStatus
from modules.evaluation.contract import EvalCase, tool_matches
from modules.studio.contract import (
    BUILTIN_TOOLS,
    INFO,
    WARNING,
    Definition,
    Issue,
    IssueKind,
    IssueTarget,
    write_connections,
)

# Ajanın kendi araçları (bağlı sistem değil): değerlendirme beklentisinde katalogda aranmaz
AGENT_TOOLS = frozenset({*BUILTIN_TOOLS, "read_skill", "ask_assistant", "sub_task", "search_tools", "run_code",
                         "write_file", "read_file", "list_files"})


@dataclass(frozen=True)
class Connection:
    status: ConnectionStatus
    write_tools: tuple[str, ...]
    tools: dict[str, str] = field(default_factory=dict[str, str])  # katalog: araç → şema özeti
    allowed_groups: tuple[str, ...] = ()                   # kullanabilen gruplar (YT3 K9): boş = herkes


@dataclass(frozen=True)
class Peer:
    published: bool
    delegates: tuple[str, ...] = ()       # yayındaki sürümün alt asistanları (döngü denetimi)
    allowed_groups: tuple[str, ...] = ()  # kullanabilen gruplar (AY; YT3 kademe birleşimi): boş = herkes


@dataclass(frozen=True)
class TenantState:
    connections: dict[str, Connection]
    skills: frozenset[str]                # şu an seçilebilen: platform + kurumun yayınlanmış skill'leri
    assistants: dict[str, Peer]
    # gruba kısıtlı kurum sesleri (YT3 K9)
    voices: dict[str, tuple[str, ...]] = field(default_factory=dict[str, tuple[str, ...]])


def mock_hash(description: str | None, schema: dict[str, Any] | None) -> str:
    """connections `McpTool.schema_hash` ile aynı özet (kayıtlı şema ↔ katalog)."""
    return canonical_digest({"d": description or "", "s": schema or {}})[:32]


def definition_issues(own_slug: str, d: Definition, state: TenantState, target: IssueTarget,
                      version: int | None = None, own_groups: tuple[str, ...] = ()) -> list[Issue]:
    """`own_groups`: bu asistanı kullanabilen gruplar (AY; YT3 kademe birleşimi) — alt asistan, bağlantı ya da ses
    daha dar gruba açıksa uyarı (K3, K9; engel değil: çalışmada kural son kullanıcıya uygulanır)."""
    out: list[Issue] = []

    def add(kind: IssueKind, subject: str, message: str, severity: str = WARNING) -> None:
        out.append(Issue(kind, severity, target, subject, message, version))

    _connection_issues(add, d, state, own_groups)
    _write_issues(add, d, state)
    _skill_issues(add, d, state, target)
    _delegate_issues(add, own_slug, d, state, own_groups)
    return out


_Add = Callable[..., None]


def _connection_issues(add: _Add, d: Definition, state: TenantState, own_groups: tuple[str, ...]) -> None:
    for slug in d.mcp:
        conn = state.connections.get(slug)
        if conn is None:
            add(IssueKind.CONNECTION_MISSING, slug, f"“{slug}” bağlantısı silinmiş; asistan bu sistemi kullanamıyor")
        elif conn.status != ConnectionStatus.APPROVED:
            add(IssueKind.CONNECTION_UNAPPROVED, slug, f"“{slug}” bağlantısı onaylı değil ({conn.status})")
        elif narrower(own_groups, conn.allowed_groups):
            add(IssueKind.CONNECTION_NARROWER_ACCESS, slug,
                f"“{slug}” bağlantısı yalnızca {', '.join(conn.allowed_groups)} grubuna açık; bu asistanı kullanan "
                "diğer kişilerin sohbetinde bu sistemin araçları olmaz")
    voice = d.voice.voice if d.voice is not None else None
    if voice is not None and narrower(own_groups, state.voices.get(voice, ())):
        add(IssueKind.VOICE_NARROWER_ACCESS, voice,
            f"Asistanın sesi yalnızca {', '.join(state.voices[voice])} grubuna açık; diğer kişiler sesli görüşme "
            "başlatamaz")


def _write_issues(add: _Add, d: Definition, state: TenantState) -> None:
    chosen = write_connections(d)            # asistanın yazmaya açtığı sistemler (ARC)
    live = [state.connections[s] for s in chosen if s in state.connections and
            state.connections[s].status == ConnectionStatus.APPROVED]
    writable = {t for c in live for t in c.write_tools}
    if chosen and not writable:
        add(IssueKind.WRITE_TOOLS_GONE, ",".join(chosen),
            "Onaylı yazma açık ama yazması açık bağlantılarda açık yazma aracı kalmadı")
    if d.api_write == "auto":
        for tool in d.api_auto_tools:
            if tool not in writable:
                add(IssueKind.AUTO_TOOL_STALE, tool,
                    f"API otomatik yazma listesindeki “{tool}” artık açık yazma aracı değil")


def _skill_issues(add: _Add, d: Definition, state: TenantState, target: IssueTarget) -> None:
    for skill in d.skills:
        if skill not in state.skills:
            if target == IssueTarget.DRAFT:
                add(IssueKind.SKILL_MISSING, skill, f"“{skill}” skill'i kaldırılmış ya da yayından çekilmiş")
            else:
                add(IssueKind.SKILL_MISSING, skill,
                    f"“{skill}” skill'i kaldırılmış; bu sürüm yayın anındaki kopyasıyla "
                    "çalışıyor", INFO)


def _delegate_issues(add: _Add, own_slug: str, d: Definition, state: TenantState,
                     own_groups: tuple[str, ...]) -> None:
    for delegate in d.delegates:
        peer = state.assistants.get(delegate.assistant)
        if peer is None:
            add(IssueKind.DELEGATE_MISSING, delegate.assistant, f"Alt asistan “{delegate.assistant}” silinmiş")
        elif not peer.published:
            add(IssueKind.DELEGATE_UNPUBLISHED, delegate.assistant, f"Alt asistan “{delegate.assistant}” yayında değil")
        elif own_slug in peer.delegates:
            add(IssueKind.DELEGATE_CYCLE, delegate.assistant,
                f"“{delegate.assistant}” de bu asistana soruyor (iki yönlü bağ)")
        elif narrower(own_groups, peer.allowed_groups):
            # AY K3: engel değil; çalışmada kural son kullanıcıya uygulanır, grubu dışındaki kişi alt asistana soramaz
            add(IssueKind.DELEGATE_NARROWER_ACCESS, delegate.assistant,
                f"Alt asistan “{delegate.assistant}” yalnızca {', '.join(peer.allowed_groups)} grubuna açık; bu "
                "asistanı kullanan diğer kişiler ona soramaz")


def narrower(own: tuple[str, ...], peer: tuple[str, ...]) -> bool:
    """Alt asistanın kitlesi bu asistanınkinden dar mı (YT3 kademe kuralı, grup ağacı): kendi kitlesi herkesse ya da
    bir grubu ne kendisi ne üst yolu alt asistanın gruplarında değilse — üst gruba açık alt asistan alt grubu
    kapsar (`departman` → `departman/finans`)."""
    if not peer:
        return False
    return not own or any(not set(effective_groups((g,))) & set(peer) for g in own)


def _known(expected: str, d: Definition, state: TenantState) -> bool:
    name = expected.strip().lower()
    if name in AGENT_TOOLS or name.startswith(("assistant:", "sub_task:")) or name in {
            x.assistant for x in d.delegates}:
        return True
    return any(tool_matches(expected, f"mcp:{slug}/{tool}")
               for slug in d.mcp if slug in state.connections for tool in state.connections[slug].tools)


def eval_issues(d: Definition, cases: Sequence[EvalCase], mock_tools: list[dict[str, Any]],
                state: TenantState) -> list[Issue]:
    """Değerlendirme soruları taslağın bağlantılarına göre: beklenen / yasak / kayıtlı araç katalogda yok;
    kayıtlı şema katalogdakinden farklı → yeniden kayıt."""
    out: list[Issue] = []
    for n, case in enumerate(cases, start=1):
        names = ([e.tool for e in case.expect_tools] + list(case.forbid_tools) + [m.tool for m in case.mocks])
        for name in dict.fromkeys(names):
            if not _known(name, d, state):
                out.append(Issue(IssueKind.EVAL_TOOL_MISSING, WARNING, IssueTarget.EVAL, name,
                                 f"{n}. soru “{name}” aracını bekliyor; asistanın bağlantılarında yok", case=n))
    for m in mock_tools:
        conn = state.connections.get(m["connection"])
        current = conn.tools.get(m["tool"]) if conn is not None else None
        if current is not None and current != mock_hash(m.get("description"), m.get("input_schema")):
            out.append(Issue(IssueKind.EVAL_SCHEMA_CHANGED, WARNING, IssueTarget.EVAL, f"{m['connection']}/{m['tool']}",
                             f"“{m['tool']}” aracının tanımı kayıttan sonra değişti; yanıtları yeniden kaydet"))
    return out


def uses(d: Definition, connection: str | None = None, skill: str | None = None) -> bool:
    """Silme / araç kapatma / geri çekme öncesi etki: tanım bu bağlantıyı ya da bu skill'i kullanıyor mu."""
    return (connection is not None and connection in d.mcp) or (skill is not None and skill in d.skills)
