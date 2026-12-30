"""Süren araç çağrısının izi (KAY): adımın çağrı kimliği ve aracın yapılandırılmış sonucundan gelenler (bulunan
dosyaların adı, teslim edilen dosya, alt koşudan taşınan olaylar). Aracın metin sonucu okunmaz.

Aynı turdaki çağrılar paralel koşar; her biri kendi bağlamında (`ContextVar`) kendi kaydına yazar."""
from __future__ import annotations

from collections.abc import Generator, Iterable, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from typing import Any

from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.run_detail import RunDetailLog
from modules.harness.domain.run_timeline import KEPT

ARGUMENT_CHARS = 200                 # adımda gösterilen girdinin alan başına uzunluğu
FOUND_TITLES = 8                     # adımda gösterilen dosya adı ve başlık sayısı
FROM_SEARCH = "aramadan gelen sayfa"


@dataclass(frozen=True)
class RunTrail:
    """Koşunun izi: `prefix` çağrı kimliklerinin zincir öneki (alt koşuda `c1/`), `pages` web aramasının verdiği
    adresler (kök ve alt koşular ortak). `details`: koşu ayrıntısının ham metni; kayıt kapalıysa ve mühürlü ajanda
    None (içerik hiç yakalanmaz)."""
    prefix: str = ""
    pages: set[str] = field(default_factory=set[str])
    details: RunDetailLog | None = None

    def child(self, call_id: str, *, sealed: bool = False) -> RunTrail:
        return RunTrail(f"{self.prefix}{call_id}/", self.pages, None if sealed else self.details)


@dataclass
class CallTrail:
    id: str
    run: RunTrail
    running: tuple[str, str] | None = None       # süren alt koşunun adım adı ve kimliği
    titles: list[str] = field(default_factory=list[str])
    full_titles: list[str] = field(default_factory=list[str])    # kısaltılmamış (yalnız koşu ayrıntısına)
    raw: str | None = None                       # aracın kısaltmadan önceki sonucu (yalnız koşu ayrıntısına)
    files: list[Any] = field(default_factory=list[Any])
    events: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    inner: list[Step] = field(default_factory=list[Step])        # alt koşuların adımları, kesilenlerle

    def owns(self, step: Step) -> bool:
        """Bu çağrının adımı mı; planın adımları kendi kimliğini taşır (`<çağrı>/<adım>`)."""
        return step.call_id == self.id or (step.call_id or "").startswith(f"{self.id}/")


_current: ContextVar[CallTrail | None] = ContextVar("hisar_tool_call", default=None)


def current_call() -> CallTrail | None:
    return _current.get()


@contextmanager
def open_call(run: RunTrail, call_id: str) -> Generator[CallTrail]:
    call = CallTrail(f"{run.prefix}{call_id}", run)
    token = _current.set(call)
    try:
        yield call
    finally:
        _current.reset(token)


def tagged(step: Step) -> Step:
    """Adım, süren çağrının kimliğiyle (kendi kimliği varsa o)."""
    call = _current.get()
    return step if call is None or step.call_id is not None else replace(step, call_id=call.id)


def note_running(step_name: str, step_id: str | None = None) -> None:
    """Alt koşu başlıyor: kesilirse izde bu adla ve kimlikle kalır."""
    if (call := _current.get()) is not None:
        call.running = step_name, step_id or call.id


def note_titles(places: Iterable[tuple[str, Sequence[str]]]) -> None:
    """Doküman aramasının / okumasının bulduğu yerler: dosya adı ve başlık yolu."""
    if (call := _current.get()) is not None:
        names = [" › ".join((filename, *headings)) for filename, headings in places]
        call.titles = list(dict.fromkeys((*call.titles, *(n[:ARGUMENT_CHARS] for n in names))))[:FOUND_TITLES]
        call.full_titles = list(dict.fromkeys((*call.full_titles, *names)))[:FOUND_TITLES]
        if call.run.details is not None:
            call.run.details.set_titles(call.id, call.full_titles)


def found_titles() -> tuple[str, ...] | None:
    call = _current.get()
    return tuple(call.titles) or None if call is not None else None


def note_pages(urls: Iterable[str]) -> None:
    if (call := _current.get()) is not None:
        call.run.pages.update(u[:ARGUMENT_CHARS] for u in urls)


def note_files(files: Sequence[Any]) -> None:
    """Çağrının kendisinin ürettiği dosyalar."""
    if (call := _current.get()) is not None:
        call.files.extend(files)
        if call.run.details is not None:
            call.run.details.add_files(call.id, (f.name for f in files))


def note_raw(text: str) -> None:
    if (call := _current.get()) is not None:
        call.raw = text


def note_event(result: AgentResult, event: dict[str, Any]) -> None:
    """Çağrının içinde doğan olay: ize ve çağrının checkpoint'e giden payına (kurtarılan koşu)."""
    result.trace.append(event)
    if (call := _current.get()) is not None:
        call.events.append(event)


def carry(result: AgentResult, child: AgentResult) -> None:
    """Alt koşunun kararları, sınıra takılan çağrıları ve dosyaları üst koşunun izine. Biten alt koşunun adımları
    `Step.children`'da gelir; kesilenin adımları çağrının izine. Model turları taşınmaz."""
    for event in child.trace:
        if event["k"] in KEPT:
            note_event(result, event)
    if (call := _current.get()) is not None:
        call.files.extend(child.files)
        call.inner += [*child.steps, *child.unfinished]


def with_cut(step: Step, cut: Sequence[Step]) -> Step:
    """Adım, kesilen iç çağrılarıyla (yalnız iz olayı için): her biri kimliğindeki üst adımın altında."""
    own = [s for s in cut if s.call_id and s.call_id.rpartition("/")[0] == step.call_id]
    return replace(step, children=tuple(with_cut(c, cut) for c in (*step.children, *own)))


def inside(step: Step, steps: Iterable[Step]) -> bool:
    """`step`, verilen adımlardan birinin (iç adımlar dahil) altında kesilmiş mi."""
    parent = (step.call_id or "").rpartition("/")[0]
    return any(s.call_id == parent or inside(step, s.children) for s in steps)


def without_found_page(step: Step, run: RunTrail) -> Step:
    """Tarayıcı adımı: açılan adres bu koşunun web aramasından birebir geldiyse yazılmaz (sağlayıcı koşulu, ADR-107)."""
    return replace(step, arguments={k: FROM_SEARCH if isinstance(v, str) and v in run.pages else v
                                    for k, v in step.arguments.items()})
