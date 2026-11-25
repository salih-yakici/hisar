"""inference sözleşmesinin sahteleri (ANAYASA §9): bellek içi, gerçek uygulamanın (LiteLLM, vLLM-Omni, Postgres)
anlamıyla aynı."""
from tests.contracts.inference.fakes.audio_gateway import FakeAudioGateway as FakeAudioGateway
from tests.contracts.inference.fakes.chat_gateway import FakeChatGateway as FakeChatGateway
from tests.contracts.inference.fakes.embeddings import FakeEmbeddings as FakeEmbeddings
from tests.contracts.inference.fakes.model_deployments import FakeModelDeployments as FakeModelDeployments
from tests.contracts.inference.fakes.model_price_log import FakeModelPriceLog as FakeModelPriceLog
from tests.contracts.inference.fakes.rerank_gateway import FakeRerankGateway as FakeRerankGateway
from tests.contracts.inference.fakes.speaker_registry import FakeSpeakerRegistry as FakeSpeakerRegistry
from tests.contracts.inference.fakes.speech_streamer import FakeSpeechStreamer as FakeSpeechStreamer
