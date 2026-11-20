"""voice sözleşmesi (ANAYASA §2, B2; ADR-088): diğer modüllerin ve süreçlerin voice'a dayandığı TEK yüzey. Sözleşme
paketi (platform emsali): alt dosyalar aynı kurala tabidir; dışarıdan yalnızca `modules.voice.contract` import edilir.
"""
from modules.voice.contract.access import *  # noqa: F401, F403
from modules.voice.contract.batches import *  # noqa: F401, F403
from modules.voice.contract.calls import *  # noqa: F401, F403
from modules.voice.contract.core import *  # noqa: F401, F403
