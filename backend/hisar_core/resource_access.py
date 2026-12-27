"""Kaynak düzeyinde yetki (YT3, ADR-092): ürün başına dört kademe, özne yalnızca grup (ağaç).
Kurum kaynakları içindir; kişisel proje bu kuralın dışındadır (aşağıda, son madde).

Katalog istisnası (ANAYASA B6, YT3 K6 — TL onayı 2026-11-20): kademelerin adı, saf kural ve kaynak kayıt defteri
bütün süreçlerin ortak sözlüğüdür (izin kataloğu gibi); kaynağın kendisi, kademeyi isteyen uç ve kararın sonucu
sahibi modülde. Veritabanına dokunmaz.

- **Kademe** kapsayan sırayla: siler ⊃ düzenler ⊃ görür ⊃ kullanır (K1).
- **Kural** (`level`): modül izni bütün kaynakları kapsar (kaynak bağı ek yetki verir, hiçbir zaman eksiltmez);
  kullanır listesi boşsa kurumdaki herkes kullanır; görür / düzenler / siler grubunda olan kullanır da.
- **Etkin gruplar** (`effective_groups`, K4): grup adı yoldur (`departman/finans/muhasebe`); kişinin grupları üst
  yollarıyla açılır, üst gruba verilen kademe alt gruba iner. Açma girişte bir kez (oturum, harness anahtarı, gömme);
  kayıtlardaki `&&` karşılaştırması ve arama SQL'i bu yüzden değişmez.
- **Kayıt defteri** (`RESOURCES`, K6): hangi modülün hangi tablosunun hangi sütunu hangi kademe; grup silmede
  temizlik ve kullanım sayısı buradan (her tabloyu sahibi modül yazar, B1).
- **Kişisel proje** (ADR-110 Ek 1; ANAYASA §7.18 › Kişisel kayıt) kurum kaynağı değildir: `RESOURCES`'ta yoktur, öznesi
  kişi de olabilir, erişimini sahibi verir, modül izni kapsamaz. Yalnızca `GroupReferences` uygular
  (`kind = "project"`): grup silinince paylaşımı gider, `granted` boştur.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import IntEnum
from typing import Protocol

GROUP_SEPARATOR = "/"


class Level(IntEnum):
    USE = 1           # kullanır: vitrin + sohbet / görev / arama / araç / ses
    VIEW = 2          # görür: tanımı salt okunur (kullanmayı kapsar)
    EDIT = 3          # düzenler: taslak, test, yayın, arşiv (görmeyi kapsar)
    DELETE = 4        # siler: arşivdeki kaynağı kalıcı siler (düzenlemeyi kapsar)


@dataclass(frozen=True)
class Grants:
    """Bir kaynağın kademe grupları (kayıttaki dizi sütunları). Yalnızca kullanır taşıyan ürünlerde diğerleri boş."""

    allowed: tuple[str, ...] = ()       # kullanır; boş = kurumdaki herkes
    view: tuple[str, ...] = ()
    edit: tuple[str, ...] = ()
    delete: tuple[str, ...] = ()


def effective_groups(groups: Iterable[str]) -> tuple[str, ...]:
    """Her yolun bütün üst yolları (sıralı, tekil): `a/b/c` → `a`, `a/b`, `a/b/c`. Baştaki `/` (Keycloak tam yolu)
    atılır, boş değer düşer. Tekrar uygulanabilir: açılmış küme yeniden açılınca aynı kalır."""
    out: set[str] = set()
    for raw in groups:
        parts = [p for p in str(raw).strip().strip(GROUP_SEPARATOR).split(GROUP_SEPARATOR) if p]
        out.update(GROUP_SEPARATOR.join(parts[:i]) for i in range(1, len(parts) + 1))
    return tuple(sorted(out))


def level(groups: Iterable[str], grants: Grants, module: Level | None = None) -> Level | None:
    """Kişinin kaynaktaki kademesi; hiçbiri değilse None. `groups` etkin gruplar (açılmış); `module` kişinin modül
    izninin kademe karşılığı (ör. `content.view_all` → USE, `*.manage` → EDIT) — çağıran modül eşler."""
    have = set(groups)
    found: Level | None = None
    if have & set(grants.delete):
        found = Level.DELETE
    elif have & set(grants.edit):
        found = Level.EDIT
    elif have & set(grants.view):
        found = Level.VIEW
    elif not grants.allowed or have & set(grants.allowed):
        found = Level.USE
    if module is not None and (found is None or module > found):
        return module
    return found


def use_groups(grants: Grants) -> tuple[str, ...]:
    """Kullanabilen grupların birleşimi (parça süzgeci `chunks.acl_groups`); kullanır boşsa boş (herkes)."""
    if not grants.allowed:
        return ()
    return tuple(dict.fromkeys((*grants.allowed, *grants.view, *grants.edit, *grants.delete)))


# --- Kayıt defteri (K6) -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Resource:
    module: str                         # tablonun sahibi (ANAYASA §2); temizliği ve sayımı o modül yapar (B1)
    table: str
    columns: tuple[str, ...]            # kademe sırasıyla: kullanır, görür, düzenler, siler


_FOUR = ("allowed_groups", "view_groups", "edit_groups", "delete_groups")
RESOURCES: dict[str, Resource] = {
    "assistant": Resource("studio", "assistants", _FOUR),
    "collection": Resource("knowledge", "collections", _FOUR),
    "installation": Resource("marketplace", "installations", ("allowed_groups",)),
    "connection": Resource("connections", "mcp_connections", ("allowed_groups",)),
    "voice": Resource("voice", "voice_profiles", ("allowed_groups",)),
}


@dataclass(frozen=True)
class GrantedRecord:
    """Kişinin Erişim sekmesi › Kaynaklar (YT3 adım 8): bir kaydın adı ve kademe grupları. `id` kaydın adresi
    (kurulu ajanda kısa ad)."""

    kind: str                           # RESOURCES anahtarı
    id: str
    name: str
    grants: Grants


def granted_level(groups: Iterable[str], grants: Grants) -> tuple[Level, tuple[str, ...]] | None:
    """Kaydın kişiye **grup üzerinden** verdiği en yüksek kademe ve onu veren (etkin) gruplar; grubu hiçbir kademede
    geçmiyorsa None (kullanır listesi boş olan kaydın "herkes" erişimi grup bağı sayılmaz)."""
    have = set(groups)
    for found, column in ((Level.DELETE, grants.delete), (Level.EDIT, grants.edit), (Level.VIEW, grants.view),
                          (Level.USE, grants.allowed)):
        hit = have & set(column)
        if hit:
            return found, tuple(sorted(hit))
    return None


class GroupReferences(Protocol):
    """Bir kaynak türünün kayıtlarındaki grup yolları (K6, grup silme): sahibi modül kendi tablosunda uygular (B1),
    platform aynı işlemde çağırır. `path` silinen grup; alt yolları (`path/…`) da kapsar."""

    kind: str                           # RESOURCES anahtarı ya da "project" (kişisel proje, defterde değil)

    async def count(self, path: str) -> int:
        """Herhangi bir kademesinde ağaçtan bir grup geçen kayıt sayısı."""
        ...

    async def sole_use(self, path: str) -> int:
        """Kullanır listesi yalnızca bu ağacın gruplarından oluşan kayıt: temizlikte liste boşalır, boş liste
        kurumdaki herkes demektir (erişim genişler) — grup silinmeden önce kaydın erişimi değiştirilmeli."""
        ...

    async def remove(self, path: str) -> int:
        """Ağacın yollarını bütün kademelerden çıkarır; değişen kayıt sayısı."""
        ...

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        """Herhangi bir kademesinde `groups`'tan (kişinin etkin grupları) biri geçen kayıtlar (Kaynaklar)."""
        ...
