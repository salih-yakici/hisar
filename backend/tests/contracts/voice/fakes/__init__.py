"""voice sözleşme testlerinin bellek içi depoları (Postgres'teki davranışın aynısı: kurum ayrımı, tekil yazılış)."""
from tests.contracts.voice.fakes.batch_store import FakeBatchStore as FakeBatchStore
from tests.contracts.voice.fakes.call_insights import FakeCallInsights as FakeCallInsights
from tests.contracts.voice.fakes.central_lexicon_store import FakeCentralLexiconStore as FakeCentralLexiconStore
from tests.contracts.voice.fakes.design_candidates import FakeDesignCandidates as FakeDesignCandidates
from tests.contracts.voice.fakes.jobs import FakeJobs as FakeJobs
from tests.contracts.voice.fakes.lexicon_store import FakeLexiconStore as FakeLexiconStore
from tests.contracts.voice.fakes.objects import FakeObjects as FakeObjects
from tests.contracts.voice.fakes.phone_book import FakePhoneBook as FakePhoneBook
from tests.contracts.voice.fakes.synthesis_log import FakeSynthesisLog as FakeSynthesisLog
from tests.contracts.voice.fakes.voice_access import FakeVoiceAccess as FakeVoiceAccess
from tests.contracts.voice.fakes.voice_store import FakeVoiceStore as FakeVoiceStore
from tests.contracts.voice.fakes.watermarker import MEDIA as MEDIA
from tests.contracts.voice.fakes.watermarker import FakeWatermarker as FakeWatermarker
