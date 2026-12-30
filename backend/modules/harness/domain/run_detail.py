"""Koşu ayrıntısı (KAY, ADR-112): aranan metin, komut, bağlı sisteme giden alanlar ve izin listesindeki sonuçlar. Saf.

`RunDetailLog` koşu boyunca HAM metni taşır ve `Step`'e karışmaz: cevap, akış, webhook, koşu özeti ve görev dökümü onu
görmez; checkpoint'e yalnızca araç iletisinin `artifact`'ında ayrı anahtarla girer. Yazılacak metin guard-service'te
kesilip maskelenir (`stored_steps`); buradaki kesme yalnızca guard'ın bakacağı payı bırakır (K6). Adı sır anlatan
alanın değeri hiç taşınmaz (K4)."""
from __future__ import annotations

import json
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from hisar_core.json_values import is_array, is_object
from modules.guard.contract import CUT_PADDING, ExcerptState
from modules.harness.contract import RUN_DETAIL_CHANNELS, RunDetailState

WRITE_WAIT = timedelta(seconds=60)          # maske ve yazma arka planda; bu süre içinde satır yoksa henüz sürüyor
HIDDEN_VALUE, HIDDEN_NAME = "[gizlendi]", "[alan]"
FIELDS_MAX, DEPTH_MAX = 40, 8               # çağrı başına alan ve iç içelik; fazlası `truncated`
NAME_CHARS = 60
KEY_CHARS = 500                             # daha uzun anahtar ad değildir: sır sayılır
TEXTS_MAX = 400                             # koşu başına maskeye giden farklı metin (20 istek)
_NAMES = ("files", "titles")
_RESULTS = ("output", "message")


@dataclass(frozen=True)
class MaskedText:
    text: str
    state: ExcerptState


class RunDetailStoreError(Exception):
    """Ayrıntı kaydedilemedi; yalnızca neden kodu (veritabanı hatasının metni parametreleri taşır)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class RunDetailLog:
    """Koşunun adımlarından yakalanan ham metin: çağrı kimliği → `{inputs, files, titles, output, message}`. Değerler
    JSON'dur (checkpoint). `inputs`: `[alan yolu, metin]`; metin None: gizli alan. `is_secret`: alan adı sır mı."""

    def __init__(self, text_chars: int, run_chars: int, is_secret: Callable[[str], bool]) -> None:
        self.text_chars, self._run_chars, self._is_secret = text_chars, run_chars, is_secret
        self._entries: dict[str, dict[str, Any]] = {}
        self._over = False

    def set_inputs(self, call_id: str, values: Mapping[str, Any]) -> None:
        fields = list[list[Any]]()
        for path, text in _fields(values, self._is_secret):
            if path is None or len(fields) >= FIELDS_MAX:
                self._over = True
                if path is not None:
                    break
                continue
            fields.append([path, None if text is None else self._kept(text)])
        self._entries.get(call_id, {}).pop("inputs", None)        # onayda silinen alan geride kalmaz
        self._put(call_id, "inputs", fields)

    def set_result(self, call_id: str, text: str, *, ok: bool) -> None:
        self._put(call_id, "output" if ok else "message", self._kept(_without_pairs(text, self._is_secret)))

    def set_titles(self, call_id: str, titles: Iterable[str]) -> None:
        self._put(call_id, "titles", [self._kept(t) for t in titles])

    def add_files(self, call_id: str, names: Iterable[str]) -> None:
        entry = self._entries.get(call_id, {})
        self._put(call_id, "files", [*entry.get("files", ()), *(self._kept(n) for n in names)])

    def share(self, call_id: str) -> dict[str, dict[str, Any]]:
        """Çağrının ve iç adımlarının payı (araç iletisinin `artifact`'ı)."""
        return {k: e for k, e in self._entries.items() if k == call_id or k.startswith(f"{call_id}/")}

    def restore(self, share: Mapping[str, dict[str, Any]]) -> None:
        self._entries.update(share)

    @property
    def size(self) -> int:
        """Taşınan ham karakter (bekleyen işin bellek sınırı)."""
        return sum(len(t) for e in self._entries.values() for t in _texts(e))

    def fitted(self) -> tuple[dict[str, dict[str, Any]], bool]:
        """Koşu sınırına sığan payı ve düşen metin olup olmadığı: önce bütün adımların girdisi, sonra ad ve başlıklar,
        en son sonuçlar. Ham uzunluk sayılır."""
        kept: dict[str, dict[str, Any]] = {k: {} for k in self._entries}
        room, seen, over = self._run_chars, set[str](), self._over

        def fits(texts: Collection[str]) -> bool:
            nonlocal room, over
            size = sum(min(len(t), self.text_chars) for t in texts)
            if size > room or len(seen.union(texts)) > TEXTS_MAX:
                over = True
                return False
            room -= size
            seen.update(texts)
            return True

        for call_id, entry in self._entries.items():
            kept[call_id]["inputs"] = [f for f in entry.get("inputs", ()) if fits(_field_texts(f))]
        for part in _NAMES:
            for call_id, entry in self._entries.items():
                kept[call_id][part] = [t for t in entry.get(part, ()) if fits((t,))]
        for part in _RESULTS:
            for call_id, entry in self._entries.items():
                if part in entry and fits((entry[part],)):
                    kept[call_id][part] = entry[part]
        return kept, over

    def _kept(self, text: str) -> str:
        return clean_text(text)[:self.text_chars + CUT_PADDING]

    def _put(self, call_id: str, part: str, value: list[Any] | str) -> None:
        if value and call_id.rpartition("/")[2]:            # kimliksiz çağrı özetle eşleşemez
            self._entries.setdefault(call_id, {})[part] = value


def clean_text(text: str) -> str:
    """jsonb'nin ve HTTP gövdesinin almadığı karakterler olmadan (NUL, eşi olmayan vekil)."""
    return text.encode("utf-8", "ignore").decode().replace("\x00", "")


def mask_texts(entries: Mapping[str, dict[str, Any]]) -> list[str]:
    """Maskeye gidecek farklı metinler; alan adları da (K7)."""
    return [t for t in dict.fromkeys(t for e in entries.values() for t in _texts(e)) if t]


def stored_steps(entries: Mapping[str, dict[str, Any]], masked: Mapping[str, MaskedText]) -> list[dict[str, Any]]:
    """`run_details.steps` (biçimi `RunDetail` sözleşmesinde): içeriği kalmayan adım yazılmaz."""
    def shown(text: str) -> dict[str, str]:
        found = masked[text] if text else MaskedText("", ExcerptState.FULL)
        return {"text": clean_text(found.text), "state": found.state.value}

    steps = list[dict[str, Any]]()
    for call_id, entry in entries.items():
        inputs = [{"name": _name(path, masked), **({"text": HIDDEN_VALUE, "state": ExcerptState.FULL.value}
                                                   if text is None else shown(text))}
                  for path, text in entry.get("inputs", ())]
        step = {"inputs": inputs, **{part: [shown(t) for t in entry.get(part, ())] for part in _NAMES},
                **{part: shown(entry[part]) for part in _RESULTS if part in entry}}
        if found := {k: v for k, v in step.items() if v}:
            steps.append({"id": call_id, **found})
    return steps


def missing_state(channel: str, age: timedelta, retention_days: int, *, detail_on: bool) -> RunDetailState:
    """Ayrıntı satırı yokken neden; `age`: koşu biteli geçen süre."""
    if channel not in RUN_DETAIL_CHANNELS:
        return RunDetailState.OUT_OF_SCOPE
    if not detail_on:
        return RunDetailState.OFF
    if age >= timedelta(days=retention_days):
        return RunDetailState.EXPIRED
    return RunDetailState.PENDING if age < WRITE_WAIT else RunDetailState.FAILED


def _fields(value: Any, is_secret: Callable[[str], bool],
            path: tuple[str | int, ...] = ()) -> Iterator[tuple[list[str | int] | None, str | None]]:
    """Değerin yaprakları: (alan yolu, metin). Adı sır anlatan alan bütünüyle gizli; yolu None: çok derin, düştü."""
    if value and (is_object(value) or is_array(value)):
        if len(path) >= DEPTH_MAX:
            yield None, None
            return
        items: Iterable[tuple[str | int, Any]] = value.items() if is_object(value) else enumerate(value)
        paired = is_object(value) and _names_secret(value, is_secret)
        for key, inner in items:
            if isinstance(key, str) and (len(key) > KEY_CHARS or is_secret(key) or paired and _is_value(key)):
                yield [*path, clean_text(key)[:NAME_CHARS + 1]], None
            else:
                yield from _fields(inner, is_secret, (*path, clean_text(key) if isinstance(key, str) else key))
    elif path:
        yield [*path], value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)


def _names_secret(pair: Mapping[str, Any], is_secret: Callable[[str], bool]) -> bool:
    """`{"name": "password", "value": "…"}`: sırrın adı alan adında değil, `name` ya da `key` alanının değerinde."""
    return any(k.casefold() in ("name", "key") and isinstance(v, str) and is_secret(v) for k, v in pair.items())


def _is_value(key: str) -> bool:
    return key.casefold() == "value"


def _without_pairs(text: str, is_secret: Callable[[str], bool]) -> str:
    """Sonuç bütünüyle JSON ise aynı çiftin değeri gizli; çift yoksa metin olduğu gibi."""
    def hidden(value: Any) -> Any:
        if is_object(value):
            paired = _names_secret(value, is_secret)
            return {k: HIDDEN_VALUE if paired and _is_value(k) else hidden(v) for k, v in value.items()}
        return [hidden(v) for v in value] if is_array(value) else value

    if not text.lstrip().startswith(("{", "[")):
        return text
    try:
        parsed = json.loads(text)
        shown = hidden(parsed)
    except (ValueError, RecursionError):
        return text
    return text if shown == parsed else json.dumps(shown, ensure_ascii=False)


def _named(part: str | int) -> bool:
    return isinstance(part, str) and 0 < len(part) <= NAME_CHARS and all(c.isalnum() or c in "_-." for c in part)


def _name(path: Iterable[str | int], masked: Mapping[str, MaskedText]) -> str:
    """Alan yolu; liste sırası olduğu gibi, kimlik biçiminde olmayan ya da maskeden değişerek çıkan parça gizli."""
    return ".".join(str(p) if isinstance(p, int) or _named(p) and masked[p] == MaskedText(p, ExcerptState.FULL)
                    else HIDDEN_NAME for p in path)


def _field_texts(field: list[Any]) -> list[str]:
    path, text = field
    return [*(p for p in path if _named(p)), *([] if text is None else [text])]


def _texts(entry: Mapping[str, Any]) -> list[str]:
    return [*(t for f in entry.get("inputs", ()) for t in _field_texts(f)),
            *(t for part in _NAMES for t in entry.get(part, ())), *(entry[p] for p in _RESULTS if p in entry)]
