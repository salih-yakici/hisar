"""Koşunun resimleri (GR; docs/07 › Resim girdisi): numarası, (portal ekinde) adı ve modele gidecek temizlenmiş baytı.

Durumda (checkpoint, koşu kaydı, iş kuyruğu) resim yalnızca ad yer tutucusudur (`[resim n]`); bayt istek belleğinde
`RunContext.images`'ta durur ve yalnızca kök koşunun ana model çağrısında, çağrılan model görüyorsa ara katmanla
(`services/image_layer.py`) iletiye eklenir. API resmi iletideki yerindedir (yer tutucusu `conversation()`'dan);
portal eki son sorudan önceki resim iletisinde adıyla listelenir (`images_message`)."""
from __future__ import annotations

from dataclasses import dataclass, field

from modules.harness.domain.image_input import placeholder

IMAGES_HEADER = "Kullanıcının bu sohbete eklediği resimler (gönderilenler bu iletide):"
NOT_SENT = "bu turda modele gönderilmedi, yalnızca adı"


@dataclass(frozen=True)
class RunImage:
    number: int                                    # yer tutucunun numarası (`[resim n]`)
    name: str | None = None                        # portal ekinin adı; API resminde yok (iletideki yerinde)
    data: bytes | None = field(default=None, repr=False)   # temizlenmiş WebP; None → model yalnızca adını görür


@dataclass(frozen=True)
class RunImages:
    items: tuple[RunImage, ...]
    image_tokens: int                              # resim başına bağlam tahmini (katalog `vision.image_tokens`)

    def sent(self) -> tuple[RunImage, ...]:
        return tuple(i for i in self.items if i.data is not None)

    def reserve(self) -> int:
        """Bağlam bütçesinde ara katmanın ekleyeceği resimlerin payı: `image_tokens × gönderilen sayı`."""
        return self.image_tokens * len(self.sent())


def images_message(images: RunImages) -> str | None:
    """Portal resim ekleri için son sorudan önceki ileti: her resim yer tutucusu ve adıyla; gönderilmeyen (sınırı aşan
    en eski, kurum kapalı, görmesiz model, okunamayan) resim notla. API resmi yoksa (adsız) ileti yok."""
    named = [i for i in images.items if i.name is not None]
    if not named:
        return None
    return "\n".join([IMAGES_HEADER, *(f"{placeholder(i.number)} {i.name}" + ("" if i.data is not None else
                                                                              f" ({NOT_SENT})") for i in named)])
