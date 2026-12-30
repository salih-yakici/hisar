"""Koşu ayrıntısının yakalanması (KAY, ADR-112): süren çağrının girdisi ve sonucu, kısaltılmadan önce, `Step`'ten ayrı
`RunDetailLog`'a. Kayıt kapalıysa ya da çağrı mühürlü ajanınsa izde günlük yoktur, hiçbir şey yakalanmaz (K11).

Hangi aracın sonucu ve girdisi saklanır: sohbet kaydıyla aynı izin listesi (`step_retention`). Listede olmayan aracın
girdisi yazılmaz; ayrıca yalnızca tarayıcının adresi, alt görevin metni ve alt asistana sorulan soru yazılır."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from hisar_core.json_values import as_array, is_object
from modules.conversations.contract.step_retention import BROWSER, INPUTS_KEPT, TITLE_TOOLS, keeps_text
from modules.harness.domain.run_trail import RUN_KEY
from modules.harness.domain.subtask import SUB_TASK_TOOL
from modules.harness.services.call_trail import ARGUMENT_CHARS, FROM_SEARCH, RunTrail, current_call

DETAIL_KEY = "hisar_detail"           # araç iletisinin `artifact`'ında ayrı pay; thread dökümünde yok
_TASK_INPUTS = frozenset({"task"})      # beklenen çıktı ekranda gösterilmez, saklanmaz


def capture_inputs(step: str, args: Mapping[str, Any]) -> None:
    """Çağrının girdisi; onayda düzenlendiyse yeni girdi öncekinin yerine geçer."""
    call = current_call()
    if call is not None and call.run.details is not None:
        call.run.details.set_inputs(call.id, _kept(step, args, call.run.pages))


def capture_question(question: str) -> None:
    """Alt asistana sorulan soru: çağıran, alt asistanın mühürsüz olduğunu gördükten sonra."""
    call = current_call()
    if call is not None and call.run.details is not None:
        call.run.details.set_inputs(call.id, {"question": question})


def capture_result(step: str, text: str, *, ok: bool) -> None:
    """Sonuç ya da hata iletisi; araç kısaltmadan önceki metni bıraktıysa (`note_raw`) o."""
    call = current_call()
    if call is not None and call.run.details is not None and keeps_text(step):
        call.run.details.set_result(call.id, call.raw or text, ok=ok)


def detail_share(trail: RunTrail, call_id: str, pages: Iterable[str], run_id: str | None) -> dict[str, Any]:
    """Çağrının payı, iletinin `artifact`'ına: kurtarılan koşu önceki adımların ayrıntısını ve web aramasının verdiği
    adresleri (`pages`) buradan geri alır."""
    entries = trail.details.share(call_id) if trail.details is not None else {}
    found = sorted(pages)
    return {DETAIL_KEY: {RUN_KEY: run_id, "entries": entries, "pages": found}} if entries or found else {}


def restore_details(artifact: Any, trail: RunTrail, run_id: str) -> None:
    share = artifact.get(DETAIL_KEY) if is_object(artifact) else None
    if not is_object(share) or share.get(RUN_KEY) != run_id:
        return
    trail.pages.update(str(p) for p in as_array(share.get("pages")))
    entries = share.get("entries")
    if trail.details is not None and is_object(entries):
        trail.details.restore({k: e for k, e in entries.items() if is_object(e)})


def _kept(step: str, args: Mapping[str, Any], pages: set[str]) -> Mapping[str, Any]:
    if step.startswith(BROWSER):
        url = args.get("url")
        return {} if not isinstance(url, str) else {"url": FROM_SEARCH if url[:ARGUMENT_CHARS] in pages else url}
    if keeps_text(step) or step in TITLE_TOOLS:
        return args
    names = _TASK_INPUTS if step == SUB_TASK_TOOL else INPUTS_KEPT.get(step, frozenset[str]())
    return {k: v for k, v in args.items() if k in names}
