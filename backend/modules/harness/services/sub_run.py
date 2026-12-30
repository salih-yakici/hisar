"""Alt koşunun (alt asistan, alt görev) biriken sonucunu köke aktarma (SA adım 1). Alt koşu her nasıl biterse bitsin
(cevap, onay, zaman aşımı, hata) harcadığı jeton ve kayıtlı okumaları kökün sonucuna yazılır; kullanım kaydı,
`run_token_budget` ve çağrı sayacı eksik kalmaz."""
from __future__ import annotations

from modules.harness.domain.agent import AgentResult
from modules.harness.services.approval_check import WRITE_INTERRUPTED
from modules.harness.services.call_trail import carry


def absorb(result: AgentResult, child: AgentResult) -> None:
    """Alt koşunun biriken sonucunu (`SubRun.result`) üst koşuya ekler: kullanım toplamı, kayıt kipinin canlı
    okumaları (ADR-047), teslim edilen dosyalar (SM), yürütülmüş (YI K6) ve sonucu bilinmeyen yazma (CY), onay
    kararları ve sınıra takılan çağrılar (KAY); torun → çocuk → kök aynı yoldan. Her alt koşu için tek kez, aracın
    `finally`'sinde çağrılır."""
    for key in result.usage:
        result.usage[key] += child.usage.get(key, 0)
    result.recorded.extend(child.recorded)
    result.files.extend(child.files)          # alt koşunun teslim ettiği dosyalar (sunum, alt asistanın kod çıktısı)
    result.executed_write |= child.executed_write
    result.unknown_write |= child.unknown_write
    carry(result, child)


def failure_text(text: str, child: AgentResult) -> str:
    """Hatayla biten alt koşunun köke dönen metni: dış yazması başlamış ve sonucu bilinmiyorsa bu da söylenir (AHD)."""
    return f"{text}. {WRITE_INTERRUPTED}" if child.unknown_write else text
