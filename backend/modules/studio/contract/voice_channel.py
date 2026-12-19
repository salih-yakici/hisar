"""Asistanın ses kanalı (SES S6, ADR-089; docs/03 › Asistan tanımı şeması): tanımın `voice` alanı."""
from __future__ import annotations

import unicodedata
from dataclasses import asdict, dataclass
from typing import Any

from hisar_core.errors import AppError
from modules.inference.contract import ReasoningEffort
from modules.studio.contract.reasoning import stored_reasoning
from modules.voice.contract import DEFAULT_VOICE

VOICE_ID_MAX, VOICE_LINE_MAX = 40, 300                        # ses kanalı: ses kimliği, açılış / devir cümlesi
SILENCE_MIN_S, SILENCE_MAX_S, CALL_MAX_MINUTES = 5, 120, 30
CHECKLIST_MAX, CHECKLIST_ITEM_MAX = 10, 200
FILLER_AFTER_S, FILLER_AFTER_MAX = 2.0, 10.0      # ses kanalı: ara cümle gecikmesi (asistan ayarı)


@dataclass(frozen=True)
class VoiceChannel:
    """Ses kanalı (SES S6, ADR-089): asistanla sesli görüşme. `voice`: ses kimliği (hazır ses ya da kurum sesinin
    UUID'si); `interruptions`: kullanıcı söze girince asistan susar; `silence_s`: sessizlikte görüşme kapanır;
    `max_minutes`: en uzun görüşme; `handoff`: insana aktarma istenince söylenecek cümle (aktarma S7'de santralle);
    `checklist`: kalite kontrol listesi (S6b; görüşme analizinde madde madde değerlendirilir); `reasoning_effort`:
    seste düşünme seviyesi (RE; boş → gönderilmez, sunucu varsayılanı; model listesine göre denetim tanımda)."""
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
    reasoning_effort: ReasoningEffort | None = None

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
        if self.reasoning_effort is None:           # boşken sözlüğe girmez: parmak izi değişmez (RE)
            d.pop("reasoning_effort")
        else:
            d["reasoning_effort"] = str(self.reasoning_effort)
        return d

    def validated(self) -> VoiceChannel:
        """Sınırlar (portal şemasıyla aynı): ses kimliği 1–40, cümleler ≤ 300 (boşluk düzeltilir), sessizlik 5–120 sn,
        süre 1–30 dk, kontrol listesi en çok 10 madde, madde ≤ 200 (boş madde atlanır, tekrar birleşir), ara cümle
        gecikmesi 0–10 sn (0,5'lik adım). Düşünme seviyesi aynen kalır (modelin listesine göre
        `Definition.validated`)."""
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
                            items, bool(self.filler), bool(self.silence_check), float(self.filler_after_s),
                            self.reasoning_effort)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> VoiceChannel:
        return cls(voice=str(d.get("voice") or DEFAULT_VOICE), greeting=str(d.get("greeting") or ""),
                   interruptions=bool(d.get("interruptions", True)), silence_s=int(d.get("silence_s", 20)),
                   max_minutes=int(d.get("max_minutes", 10)), handoff=str(d.get("handoff") or ""),
                   checklist=tuple(str(x) for x in d.get("checklist") or () if isinstance(x, str)),
                   filler=bool(d.get("filler", True)), silence_check=bool(d.get("silence_check", True)),
                   filler_after_s=float(d.get("filler_after_s", FILLER_AFTER_S)),
                   reasoning_effort=stored_reasoning(d.get("reasoning_effort")))
