"""voice sözleşme testlerinin bellek içi depoları (Postgres'teki davranışın aynısı: kurum ayrımı, tekil yazılış)."""
from tests.contracts.voice.fakes.batch_store import FakeBatchStore  # noqa: F401
from tests.contracts.voice.fakes.call_insights import FakeCallInsights  # noqa: F401
from tests.contracts.voice.fakes.central_lexicon_store import FakeCentralLexiconStore  # noqa: F401
from tests.contracts.voice.fakes.design_candidates import FakeDesignCandidates  # noqa: F401
from tests.contracts.voice.fakes.jobs import FakeJobs  # noqa: F401
from tests.contracts.voice.fakes.lexicon_store import FakeLexiconStore  # noqa: F401
from tests.contracts.voice.fakes.objects import FakeObjects  # noqa: F401
from tests.contracts.voice.fakes.synthesis_log import FakeSynthesisLog  # noqa: F401
from tests.contracts.voice.fakes.voice_access import FakeVoiceAccess  # noqa: F401
from tests.contracts.voice.fakes.voice_store import FakeVoiceStore  # noqa: F401
from tests.contracts.voice.fakes.watermarker import MEDIA, FakeWatermarker  # noqa: F401
