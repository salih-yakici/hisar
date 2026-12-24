"""voice modülünün dış bağımlılıkları (ANAYASA §4, ADR-088). `Transcriber` / `Synthesizer` SpeechEngine
bağdaştırıcılarıdır: model ailesine özgü fark (biçimler, ses adı, parametre) yalnızca bunlarda; ailesi
`models.toml` `family` alanından seçilir. Model değişince aile aynıysa kod değişmez.

Paket (GS adım 4, §4 M6): `core` (ses hizmeti, sözlük, kütüphane, filigran, toplu iş, tasarlama) ve `calls`
(görüşme kaydı, analiz, maske, sonuç okuma), `phone` (telefon numaraları, TEL). Servisler yalnızca bu paketi bilir."""
from modules.voice.ports.calls import CallLog as CallLog
from modules.voice.ports.calls import CallOutcomes as CallOutcomes
from modules.voice.ports.calls import PendingAnalysis as PendingAnalysis
from modules.voice.ports.calls import TextMasker as TextMasker
from modules.voice.ports.core import AudioObjects as AudioObjects
from modules.voice.ports.core import BatchFile as BatchFile
from modules.voice.ports.core import BatchStore as BatchStore
from modules.voice.ports.core import CentralLexiconSource as CentralLexiconSource
from modules.voice.ports.core import CentralLexiconStore as CentralLexiconStore
from modules.voice.ports.core import ConsentRecord as ConsentRecord
from modules.voice.ports.core import DesignCandidates as DesignCandidates
from modules.voice.ports.core import ItemResult as ItemResult
from modules.voice.ports.core import LexiconSource as LexiconSource
from modules.voice.ports.core import LexiconStore as LexiconStore
from modules.voice.ports.core import Marked as Marked
from modules.voice.ports.core import RateLimiter as RateLimiter
from modules.voice.ports.core import Reading as Reading
from modules.voice.ports.core import SynthesisEntry as SynthesisEntry
from modules.voice.ports.core import SynthesisLog as SynthesisLog
from modules.voice.ports.core import Synthesizer as Synthesizer
from modules.voice.ports.core import TenantCaller as TenantCaller
from modules.voice.ports.core import TenantLimits as TenantLimits
from modules.voice.ports.core import Transcriber as Transcriber
from modules.voice.ports.core import VoiceRecord as VoiceRecord
from modules.voice.ports.core import VoiceStore as VoiceStore
from modules.voice.ports.core import Watermarker as Watermarker
from modules.voice.ports.phone import PhoneNumberStore as PhoneNumberStore
