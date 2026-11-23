"""inference sözleşmesinin sahteleri (ANAYASA §9): bellek içi, gerçek uygulamanın (LiteLLM, vLLM-Omni, Postgres)
anlamıyla aynı."""
from tests.contracts.inference.fakes.audio_gateway import FakeAudioGateway  # noqa: F401
from tests.contracts.inference.fakes.chat_gateway import FakeChatGateway  # noqa: F401
from tests.contracts.inference.fakes.embeddings import FakeEmbeddings  # noqa: F401
from tests.contracts.inference.fakes.model_deployments import FakeModelDeployments  # noqa: F401
from tests.contracts.inference.fakes.model_price_log import FakeModelPriceLog  # noqa: F401
from tests.contracts.inference.fakes.rerank_gateway import FakeRerankGateway  # noqa: F401
from tests.contracts.inference.fakes.speaker_registry import FakeSpeakerRegistry  # noqa: F401
from tests.contracts.inference.fakes.speech_streamer import FakeSpeechStreamer  # noqa: F401
