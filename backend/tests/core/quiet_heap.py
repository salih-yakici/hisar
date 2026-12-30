"""Süre ölçümünde test sürecinin yığını: tam çöp toplama bütün toplanmış testlerin nesnelerini gezer (yüzlerce ms) ve
ölçülen işe yazılır; üründe böyle bir yığın yok."""
import gc
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def quiet_heap() -> Iterator[None]:
    """İçeride toplayıcı açıktır, yalnızca önceden var olan nesneleri gezmez."""
    gc.collect()
    gc.freeze()
    try:
        yield
    finally:
        gc.unfreeze()
