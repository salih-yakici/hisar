"""voice sözleşmesinin değer kümeleri (DZ4 adım 5): ses, seslendirme kanalı, sözlük, rıza ve kurum sesi durumu.
`core.py` bunları içe aktarır; `modules.voice.contract` oradan dışa verir."""
from __future__ import annotations

from enum import StrEnum


class VoiceKind(StrEnum):
    """Seçilebilen sesin kaynağı: katalog | kurum sesi (S4; kimlik sesin UUID'si)."""
    PRESET = "preset"
    CLONE = "clone"


class VoiceProfileKind(StrEnum):
    CLONE = "clone"            # rızalı kişi sesi
    DESIGNED = "designed"      # modelin ürettiği yapay ses


class VoiceStatus(StrEnum):
    DRAFT = "draft"
    CONSENT_PENDING = "consent_pending"
    APPROVAL_PENDING = "approval_pending"
    APPROVED = "approved"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class ConsentStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"      # cümle doğrulandı, örnek bekleniyor
    ACCEPTED = "accepted"
    DECLINED = "declined"
    EXPIRED = "expired"


class SynthesisChannel(StrEnum):
    """Seslendirme kaydının kanalı (S4b)."""
    API = "api"
    STUDIO = "studio"
    PREVIEW = "preview"


class LexiconKind(StrEnum):
    TTS = "tts"                # yazılış → okunuş
    STT = "stt"                # tanınacak kelime (Whisper ipucu)
