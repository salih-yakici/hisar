"""marketplace sözleşmesi (ANAYASA §2, B2; MP): ajan paketi kataloğu ve kurumun kurulumları.

Paketin üç parçası: **kart** (ad, açıklama, kategori, sürüm notu — kuruma görünür), **mühürlü içerik** (talimat,
skill'ler, araç gereksinimleri, alt ajanlar — yalnızca harness açar; platformun açık anahtarıyla şifreli, MP MK2) ve
**yapılandırma şeması** (kurumun dolduracağı alanlar; harness sözleşmesinin `ConfigSchema`'sı). Kurulum içeriği
kopyalamaz: kurumun değerleri kurulumda, içerik pakette kalır. Katalog ve kurulum uçları MP adım 3'te.
"""
from __future__ import annotations

VISIBILITIES = ("public", "private", "internal")   # internal: yalnızca platform (şablon paket, testler)
PACKAGE_KINDS = ("open", "sealed")                  # open: kurum kendi asistanına çatallayabilir (açılışta, §15)
PUBLISHER_KINDS = ("hisar", "partner")
