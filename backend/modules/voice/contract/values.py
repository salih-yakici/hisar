"""voice sözleşmesinin değer kümeleri (DZ4 adım 5; DZ6): ses, seslendirme kanalı, sözlük, rıza, kurum sesi durumu,
duygu, kontrol sonucu, tını, ses etiketi. `modules.voice.contract` bunları dışa verir."""
from __future__ import annotations

from enum import StrEnum
from typing import Literal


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


class VoiceUnfitReason(StrEnum):
    """Ses genel sohbete neden uygun değil (GSS; `VoiceAccess.unfit_for_general`). İç kod: yalnız sunucu kaydına
    girer, yanıta değil (ayırt etmeyen tek alan hatası)."""
    UNAVAILABLE = "unavailable"        # kurulumda seslendirilemez (seslendirme rolü ya da kayıt defteri yok)
    SAMPLELESS = "sampleless"          # örneksiz hazır ses (istek başına başka konuşmacı)
    NOT_FOUND = "not_found"            # katalogda ya da kurumda yok
    NOT_APPROVED = "not_approved"      # taslak, rıza / onay bekliyor, askıda, geri çekildi
    RESTRICTED = "restricted"          # gruba kısıtlı kurum sesi


class CallChannel(StrEnum):
    """Sesli görüşmenin geldiği yol (TEL, ADR-106): tarayıcıdaki "Sesli dene" ya da telefon (Asterisk)."""
    BROWSER = "browser"
    PHONE = "phone"


class LexiconKind(StrEnum):
    TTS = "tts"                # yazılış → okunuş
    STT = "stt"                # tanınacak kelime (Whisper ipucu)


# DZ6 (SON V3–V4, ADR-099): dış API'ye ve model çıktısına değen değerler İngilizce (eski Türkçe değerler göç 0110 ile
# çevrildi, 0112 sonrası saklanamaz).
class Sentiment(StrEnum):
    """Görüşmenin / kaydın genel tonu (model çıktısı; toplu iş ve sesli görüşme analizi)."""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class CheckResult(StrEnum):
    """Kontrol maddesinin sonucu (model çıktısı): uydu · uymadı · görüşmede gerektiren durum olmadı."""
    MET = "met"
    NOT_MET = "not_met"
    NOT_APPLICABLE = "not_applicable"


class VoiceGender(StrEnum):
    """Hazır ya da tasarlanmış sesin tınısı."""
    FEMALE = "female"
    MALE = "male"


class VoiceTag(StrEnum):
    """Ses kataloğunun kullanım alanı."""
    CALL_CENTER = "call_center"
    ANNOUNCEMENT = "announcement"
    NARRATION = "narration"


SENTIMENTS = tuple(Sentiment)
CHECK_RESULTS = tuple(CheckResult)
VOICE_GENDERS = tuple(VoiceGender)
VOICE_TAGS = tuple(VoiceTag)

# Portal sorgu parametresi ve `CheckOut.result` için satır içi tip (DZ6): şemada adlı enum değil satır içi değer
# listesi kalır ki üretilen ön yüz dizilerinin adı değişmesin (ADR-098 ek 3). Tek tanım; üyeleri enum'la aynı
# (tests/modules/voice/test_values.py).
SentimentIn = Literal["positive", "neutral", "negative"]
CheckResultIn = Literal["met", "not_met", "not_applicable"]
