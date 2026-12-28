"""Araç öncesi söz (AHD adım 21): gerçek Pipecat hattı `HisarAgent` → `HisarTTS` → asistan toplayıcısı (sahte istemci).
Pipecat bir cümleyi ancak arkasından metin ya da cevap sonu gelince seslendirir; araç başlayınca söylenmiş söz hemen
okunur, sonraki cevapla bitişmez. Sayılanlar: seslendirilen metinler, kayıttaki asistan turları, ilk ses ölçüsü."""
import asyncio

from pipecat.frames.frames import EndFrame, InterruptionFrame, LLMContextFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.frame_processor import FrameDirection
from pipecat.tests.utils import QueuedFrameProcessor
from pipecat.workers.runner import WorkerRunner

from agent.clients import ToolStarted
from agent.services import CallStats, Fillers, HisarAgent, HisarTTS
from agent.session import track_turns

SEARCH, CALCULATE = ToolStarted("Belgelere bakıyorum."), ToolStarted("Hesaplıyorum.")
WAIT_S = 2.0


class Spoken(str):
    """Betikte bekleme: bu metin seslendirilene kadar araç "çalışır" (gelmezse test düşer)."""


class Client:
    def __init__(self, script):
        self.script, self.chats, self.spoken, self.changed = script, 0, [], asyncio.Condition()

    async def chat(self, _assistant, _messages):
        self.chats += 1
        for item in self.script:
            if isinstance(item, Spoken):
                await self.heard(item)
            else:
                yield item

    async def speak_stream(self, text, _voice):
        async with self.changed:
            self.spoken.append(text)
            self.changed.notify_all()
        yield b"\x01\x00" * 480

    async def heard(self, text):
        async with self.changed:
            await asyncio.wait_for(self.changed.wait_for(lambda: text in self.spoken), WAIT_S)


async def _call(script, *, fillers=None, interrupt_after=None):
    """Bir cevabı hattan geçirir; `interrupt_after` seslendirilip kayda girince kullanıcı araya girer."""
    client, stats = Client(script), CallStats()
    context = LLMContext([{"role": "user", "content": "İzin kaç gün?"}])
    user_agg, assistant_agg = LLMContextAggregatorPair(context)
    track_turns(user_agg, assistant_agg, stats)
    source = QueuedFrameProcessor(queue=asyncio.Queue(), queue_direction=FrameDirection.UPSTREAM, ignore_start=True)
    sink = QueuedFrameProcessor(queue=asyncio.Queue(), queue_direction=FrameDirection.DOWNSTREAM, ignore_start=True)
    agent = HisarAgent(client, "destek", stats, fillers=fillers)
    worker = PipelineWorker(Pipeline([source, agent, HisarTTS(client, "ebru", stats), assistant_agg, sink]),
                            cancel_on_idle_timeout=False)
    started = asyncio.Event()

    @worker.event_handler("on_pipeline_started")
    async def _started(_worker, _frame):
        started.set()

    async def push():
        await asyncio.wait_for(started.wait(), WAIT_S)
        await worker.queue_frame(LLMContextFrame(context))
        try:
            if interrupt_after is not None:
                await client.heard(interrupt_after)
                await asyncio.sleep(0.1)
                assert agent.busy
                await worker.queue_frame(InterruptionFrame())
                await asyncio.sleep(0.1)
                assert not agent.busy
        finally:
            await worker.queue_frame(EndFrame())        # beklenti düşse de hat kapanır (test asılı kalmaz)
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    async with asyncio.timeout(15):
        pushing = asyncio.create_task(push())
        await runner.run()
        await pushing
    assert client.chats == 1                    # söz turu kapatmak yeni model çağrısı açmaz
    turns = [(t["text"], t["interrupted"]) for t in stats.transcript if t["role"] == "assistant"]
    return client.spoken, turns, stats


async def test_words_before_a_tool_are_spoken_while_it_runs():
    spoken, turns, stats = await _call(["Hemen ", "bakıyorum.", SEARCH, Spoken("Hemen bakıyorum."), "On dört gün."])
    assert spoken == ["Hemen bakıyorum.", "On dört gün."]
    assert turns == [("Hemen bakıyorum.", False), ("On dört gün.", False)]       # kayıtta iki tur
    # ilk ses ölçüsüne iki örnek; model süresi ve tur sayısı cevap başına bir kalır
    assert (len(stats.tts), len(stats.tts_total), len(stats.llm), stats.summary()["turns"]) == (2, 2, 1, 1)
    assert stats.errors == []


async def test_unpunctuated_words_do_not_run_into_the_answer():
    spoken, *_ = await _call(["Hemen bakıyorum", SEARCH, Spoken("Hemen bakıyorum"), "On dört gün."])
    assert spoken == ["Hemen bakıyorum", "On dört gün."]


async def test_tool_without_words_keeps_the_filler_and_a_single_turn():
    fillers = Fillers((), 5, tool_after_s=0)
    spoken, turns, stats = await _call([SEARCH, Spoken(SEARCH.say), "On dört gün."], fillers=fillers)
    assert spoken == [SEARCH.say, "On dört gün."] and stats.fillers == 1
    assert turns == [(f"{SEARCH.say} On dört gün.", False)]
    assert (len(stats.tts), len(stats.tts_total)) == (1, 2)


async def test_parallel_tools_split_once_and_later_words_split_again():
    fillers = Fillers((), 5, tool_after_s=0)
    spoken, turns, stats = await _call(
        ["Hemen bakıyorum.", SEARCH, CALCULATE, Spoken("Hemen bakıyorum."), "Şimdi hesaplıyorum.", CALCULATE,
         Spoken("Şimdi hesaplıyorum."), "On dört gün."], fillers=fillers)
    assert spoken == ["Hemen bakıyorum.", "Şimdi hesaplıyorum.", "On dört gün."]
    assert [t for t, _ in turns] == spoken and len(stats.tts) == 3
    assert stats.fillers == 0                    # söz söylendi: ara cümle eklenmez


async def test_interruption_during_the_tool_keeps_the_spoken_words():
    spoken, turns, stats = await _call(["Hemen bakıyorum.", SEARCH, Spoken("hiç söylenmez"), "On dört gün."],
                                       interrupt_after="Hemen bakıyorum.")
    assert spoken == ["Hemen bakıyorum."] and turns == [("Hemen bakıyorum.", False)]    # söz tam okundu
    assert len(stats.tts) == 1 and stats.errors == []
