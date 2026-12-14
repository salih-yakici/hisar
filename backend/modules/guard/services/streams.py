"""Geçitte akış durumu ve sayım (KS › Geçit akışı 5, 7): çağrı başına yargılanmış önek (uzunluk + özet) ve bir kez
sayılan bulgular. Durum anahtarı kurum ve anahtar özetiyle kapsanır: çağrı kimliğini istemci belirleyebilir (LiteLLM
`_scoped_store_key` emsali). Sayım atomik kümeyle (`StreamStates.first_seen`): eşzamanlı iki tur aynı bulguyu iki kez
saymaz. Metin yok."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from modules.guard.contract import Finding
from modules.guard.domain.decision import seen_key
from modules.guard.domain.segments import prefix_digest
from modules.guard.ports import StreamState, StreamStates

EMPTY_STATE = StreamState({}, {})


def stream_key(tenant_id: UUID, key_hash: str | None, call_id: str | None) -> str | None:
    return f"{tenant_id}:{key_hash or '-'}:{call_id}" if call_id else None


class StreamTracker:
    def __init__(self, streams: StreamStates) -> None:
        self._streams = streams

    async def state(self, key: str | None, texts: Sequence[str]) -> StreamState:
        """Gelen metin yargılanmış önekle başlamıyorsa (yeni akış, aynı çağrı kimliği) durum sıfırlanır."""
        found = (await self._streams.get(key) if key else None) or EMPTY_STATE
        valid = all(i < len(texts) and len(texts[i]) >= n and prefix_digest(texts[i], n) == found.digests.get(i)
                    for i, n in found.judged.items())
        if key and not valid:
            await self._streams.put(key, EMPTY_STATE)
            return EMPTY_STATE
        return found

    async def save(self, key: str | None, judged: Mapping[int, int], digests: Mapping[int, str]) -> None:
        if key:
            await self._streams.put(key, StreamState(dict(judged), dict(digests)))

    async def fresh(self, key: str | None, findings: Sequence[Finding]) -> tuple[Finding, ...]:
        """Bu çağrıda ilk kez görülen bulgular (her (tür, etiket, sonuç) bir kez); çağrı kimliği yoksa hepsi."""
        if not key:
            return tuple(findings)
        new = await self._streams.first_seen(key, [seen_key(f) for f in findings])
        out: list[Finding] = []
        for f in findings:
            if seen_key(f) in new:
                out.append(f)
                new -= {seen_key(f)}
        return tuple(out)
