"""Ses kütüphanesinde kullanır kademesi (YT3 K1, K9): kural tek yerde, saf. Portal (Ses Stüdyosu, seçici, sesli
görüşme bileti) ve genel ses API'si (voice-service; sesli görüşmenin seslendirmesi dahil) aynı kuralı uygular.

- **Portal kişisi** (anahtar meta verisinde `user`; yalnızca master key yazar, etkileşimli trafikte kurum
  belirtecinden): ses grupsuzsa kullanır; gruplu seste etkin grupları kesişmeli ya da modül izni kapsar
  (`content.view_all` — kimliğin `manager` işareti — ya da `voice.library.manage`: modül izni bütün kaynakları kapsar,
  sesin düzenlemesi modül izninde olduğundan yönetme kullanmayı da kapsar; YT3 §2, `level` modül karşılığı). İki taraf
  aynı girdiyi verir: portal `voice_identity` kişinin izinlerini, voice-service kurum belirtecinin izinlerini
  (`ApiKeyIdentity.bound_to`) kimliğe koyar.
- **API anahtarı** (kişisiz): grupsuz seste bugünkü anahtar listesi (`allowed_keys`; boş = bütün anahtarlar). Gruplu
  ses API anahtarı kanalında kapalı (K1 a) — yalnızca anahtar adı listede açıkça yazılıysa (yöneticinin doğrudan
  verdiği izin) kullanılır.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol
from uuid import UUID

from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level, level
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract.values import VoiceUnfitReason

__all__ = ["VoiceAccess", "VoiceTablesFor", "may_use_voice"]


def may_use_voice(allowed_groups: tuple[str, ...], allowed_keys: tuple[str, ...], caller: ApiKeyIdentity) -> bool:
    if caller.metadata.get("user"):
        if not allowed_groups:
            return True
        return level(caller.user_groups, Grants(allowed_groups), _module_level(caller)) is not None
    name = (caller.alias or "").split("/", 1)[-1]       # portalda görünen ad: LiteLLM takma adı "<kurum>/<ad>"
    if allowed_groups:
        return name in allowed_keys
    return not allowed_keys or name in allowed_keys


def _module_level(caller: ApiKeyIdentity) -> Level | None:
    """Kişinin ses kütüphanesindeki modül izninin kademe karşılığı: `voice.library.manage` → EDIT (düzenleme modül
    izninde; kullanmayı kapsar), `content.view_all` → USE; hiçbiri değilse None."""
    if Perm.VOICE_LIBRARY_MANAGE.value in caller.permissions:
        return Level.EDIT
    return Level.USE if caller.metadata.get("manager") is True else None


class VoiceAccess(Protocol):
    """Aynı işlemde kurum seslerinin kullanır grupları (studio bağımlılık uyarısı, YT3 K9) ve görüşme sesinin
    soruları (GSS). Hazır ses bilgisi bileşimin bağladığı katalogdan (süreç açılışında bir kez); bağlanmamış kapsamda
    iki soru da hata verir (sessiz boş sonuç yok)."""

    async def groups(self) -> Mapping[str, tuple[str, ...]]:
        """Gruba kısıtlı sesler: ses kimliği (asistan tanımındaki değer) → gruplar. Grupsuz ses listede yok."""
        ...

    async def call_voice(self, voice_id: str) -> str:
        """Görüşmede konuşacak ses: örneksiz hazır ses (`DEFAULT_VOICE`) → `CALL_VOICE`; öteki kimlikler aynen. Kural
        adla değil örneksizlikle; erişim ve durum ayrıca (`Speech.usable`, seslendirme) denetlenir."""
        ...

    async def unfit_for_general(self, voice_id: str) -> VoiceUnfitReason | None:
        """Ses kurumun genel sohbetine uygun mu (çağırandan bağımsız, kurum düzeyi): uygunsa None. Uygun: örnekli
        hazır ses ya da bu kurumun onaylı, gruba kısıtsız sesi (`allowed_keys` bakılmaz) — ikisi de kurulum
        seslendirebiliyorsa. Kurulum seslendiremiyorsa her ses için önce `UNAVAILABLE` (sesten bağımsız; ses
        hakkında bilgi vermez). Neden iç koddur, yanıta girmez."""
        ...


# (açık transaction, kiracı) → VoiceTables (.access: VoiceAccess, .group_refs: grup silmede sayım / temizlik). SQL
# modülün adaptörlerinde; bileşimin kiracı işlemi kurar.
VoiceTablesFor = Callable[[Any, UUID], Any]
