"""voice sözleşmesi (ANAYASA §2, B2; ADR-088): diğer modüllerin ve süreçlerin voice'a dayandığı TEK yüzey. Sözleşme
paketi (platform emsali): alt dosyalar aynı kurala tabidir; dışarıdan yalnızca `modules.voice.contract` import edilir.
"""
from modules.voice.contract.access import *  # noqa: F403
from modules.voice.contract.batches import *  # noqa: F403
from modules.voice.contract.batches import BATCH_CLASS, BATCH_WORKFLOW
from modules.voice.contract.calls import *  # noqa: F403
from modules.voice.contract.calls import CALL_CLASS, CALL_WORKFLOW
from modules.voice.contract.core import *  # noqa: F403

# İş akışı sınıfları (ADR-096): üretici istemci iş akışı adını bununla DBOS sınıfına ve örneğine çözer
WORKFLOW_CLASSES = {BATCH_WORKFLOW: BATCH_CLASS, CALL_WORKFLOW: CALL_CLASS}
