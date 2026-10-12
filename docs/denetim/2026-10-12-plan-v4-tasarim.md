PLAN SÜRÜMÜ: 7721efd — docs/20-donusum-plani.md (sürüm 4)
- TL onay satırı iletide var: `TL onayı: 2026-10-12 — "Uygundur"`.
- Ölçüt: docs/ANAYASA.md @ 80b6ffd.
- Bu kapı yol haritası düzeyinde; kod izni vermez. Her aşamanın kendi planı ve kapısı gerekir (§10).

KARAR: ŞARTLI UYGUN

ÖZET: v3'ün 7 bulgusu karşılandı. Bulgu 1 (Presidio'nun zorunlu bağlanması), K13 park kararıyla konudan çıktı. DBOS patching ve süreç başına uygulama adı iddialarını dbos 3.2.0 kaynağında ve resmî belgede doğruladım; doğrular. Park kararı §7.13'ü zayıflatmıyor; tersine, ret mekanizması kapıyı sıkılaştırıyor. Asıl sorun başka: K13'ten sonra H18'in kapsamı daraltılmamış. Dış model hiç tanımlanamayacağı hâlde, yalnızca dış modeller için var olan tablo, onay akışı, iş akışı, olay ve portal dalı yazılacak.

v3 BULGULARININ DURUMU:
1. Karşılandı. Park edildi, gerekçe doğru: LiteLLM'de model düzeyi koruyucu Enterprise lisansı istiyor (v3'te doğrulandı).
2. Karşılandı. Kaynak doğrulaması:
   - `enable_patching` → `GlobalParams.app_version = "PATCHING_ENABLED"` (`_dbos.py:508–509`).
   - `patch_async` / `deprecate_patch` / `deprecate_patch_async` var (`_dbos.py:3700–3810`); işaret `operation_outputs` tablosuna yazılıyor (`_sys_db.py:6203–6245`).
   - Kurtarma uygulama adına göre süzülüyor (`_sys_db.py:2675–2691`, yorum: "executor_id defaults to 'local', so it collides across applications").
   - Kuyruk alma da uygulama adı ve o adın en son sürümüne göre süzülüyor (`_sys_db.py:4849–4895`).
   - `EnqueueOptions.application_name` her çağrıda verilebiliyor (`_enqueue_options.py:64`); `DBOSClient(application_name=...)` var (`_client.py:142`, `:259–261`).
   - Sonuç: tek istemciyle birden çok hedef uygulamaya iş koymak mümkün; plan iddiası doğru.
3. Karşılandı: modül başına `workflows/<modül>/` dizini, `PROCESS_MODULES` dizin düzeyinde, §2 süreç listesi güncelleniyor.
4. Karşılandı: K7 (b) araç kataloğu gömmesini kapsıyor; K7 (c) "M2'de kalkar" kaydını §15'e ekliyor. P0.md (4d32108) satır 26 bununla tutarlı.
5. Karşılandı: H18'in anayasa satırına §7.13 şartı eklendi.
6. Karşılandı: K10'da `fastmcp` doğrudan bağımlılık olarak, lisansı ve geçişli ayak iziyle yazılı.
7. Karşılandı: H17'nin anayasa satırında §2/§7.9 iki göçü de kapsıyor.

BULGULAR (önem sırasıyla):

1. [§4.2 m7 (YAGNI), §4.2 m8 (ölü kod), §16 kural 1–2, amaç sapması] docs/20 H18 "b. Kurum bazında açma", "Dış modeller kapalı, mekanizmayla" ve "Portal" maddeleri, ayrıca §2'ye `tenant_model_access` eklenmesi.
   - Sorun: K13'ten sonra bu kodun canlı kullanıcısı yok.
   - Kanıt:
     - Plan "`tenant_model_access` yalnızca dış modellerin izin listesidir" ve "yerel modeller varsayılan açık" diyor. Aynı bölüm "`type = external` sağlayıcı tanımı şimdilik tamamen reddedilir" diyor.
     - Bu durumda şunlar ancak testte, reddin dışından çalıştırılabilir; üretimde hiç çalışmaz: tablo hep boş, onay akışı, LiteLLM takım güncelleme iş akışı ve telafisi, `model_access.revoked` olayı ve studio tüketicisi.
     - Portalın "dış sağlayıcı tanımlı değilse dış modeller hiç görünmez" dalı da her zaman aynı sonucu veren ölü bir dal.
     - Plan bunu açıkça kabul ediyor: "(a, b, c) tasarım olarak hazır ve testli; yalnızca dış tür kapalı".
     - §16, büyümeyi tetikleyici gelince genişleme noktasından yapmayı öngörüyor. Tetikleyiciden önce L boyutlu bir özellik inşa etmek spekülatif genellik.
   - Ayrıntı: a, c ve g'nin büyük kısmı yerel modeller için de canlı; bunlar kalmalı:
     - a: üreticinin arka uç `if/else`'i yerine sağlayıcı kayıt defteri (§5 O);
     - c: `ModelCatalog` sözleşmesi;
     - g: `STORE_MODEL_IN_DB` uzlaştırıcısı.

     a'nın dışa özgü alanları (sağlayıcı maliyeti, para birimi, anahtar başvurusu), b ve portalın dış model dalı ise canlı değil. e, dış tür tamamen reddedilince ona dahil olur ve fazladan bir şey korumaz.
   - Düzeltme: H18 yalnızca canlı olanı kapatsın. Kapanacaklar:
     - a (yerel arka uçlar için kayıt defteri),
     - c, g ve dış tür reddi,
     - e (reddin bir parçası olarak ya da kaldırılarak).

     b (ve onunla `tenant_model_access`, onay ve iş akışı, olay, portal dalı) ile a'nın dışa özgü alanları d ve f ile birlikte §16'nın "Dış (frontier) modeller" satırına taşınsın. §15 eşlemesi buna göre düzeltilsin. H18'in başlığı ve boyutu yeniden değerlendirilsin. Plan, b'yi şimdi yapmanın canlı bir gerekçesini gösterecekse ayrıca yazsın; bugünkü metinde böyle bir gerekçe yok.

2. [§8 Durum sözlüğü ("kapalı — mimari hazır …"), §8 frontier satırı, §16 tablosu, §15] docs/20 H18 anayasa satırı ve "Plan bittiğinde" bölümü.
   - Sorun: park kararının anayasaya işlenmesi eksik.
   - Kanıt:
     - ANAYASA@80b6ffd:358 "Dış (frontier) modeller | … | kapalı; ön koşullar §15.10". §15.10 boşalınca bu başvuru boşa düşer; H18'in anayasa listesinde §8 satırının güncellenmesi yok.
     - §16:676 "Bugün: yok; ön koşullar §15 madde 10 (a–g)" ve tetikleyici "kurum talebi". Plan, tetikleyiciyi "kurum talebi + TL kararı" olarak anıyor ama §16 satırının metnini (d, f ve 1. bulguya göre b) güncellemeyi listelemiyor.
     - "kapalı" durumu "mimari hazır" demek. d'nin bağlama yolu ve lisansı ile f'nin vekili seçilmemişken bu ifade, park edilmiş bir şeyi hazırmış gibi gösteriyor.
     - docs/20:15 "§15 boşalır. İstisna §15.10 d ve f'dir … §16'ya taşınır": d ve f §16'ya taşınınca §15'te kalan bir istisna yok; cümle kendisiyle çelişiyor.
   - Düzeltme: H18'in anayasa satırına iki güncelleme eklensin:
     - §8 frontier satırı: "kapalı; açma koşulları §7.13, açık mekanizmalar (d, f) §16".
     - §16 satırı: Bugün sütunu açık kalemleri (d, f, varsa b) sayar; tetikleyici "kurum talebi + TL kararı".

     "Plan bittiğinde" cümlesi "§15 tamamen boşalır; d ve f §16'dadır" olarak düzeltilsin. Aynı sözlük sorunu P0'daki K14 satırında da var (bkz. öneriler).

3. [§6 hazır çözümün eksiksiz kullanımı, §1.1 m2] docs/20:44 (K11), H17 hazır çözüm notu.
   - Sorun: patching yaşam döngüsü eksik ve kısmen yanlış adla yazılmış.
   - Kanıt:
     - `deprecate_patch`, olay döngüsü çalışırken `RuntimeError` veriyor (`check_async`, `_dbos.py:198–207`, `:3775`). Bizim iş akışlarımız async; doğru çağrı `deprecate_patch_async` (`_dbos.py:3792`).
     - Resmî belge (docs.dbos.dev/python/tutorials/upgrading-workflows) üç adım yazıyor: patch → deprecate → (deprecate dönemindeki işler bitince) tamamen kaldır. Erken kaldırma `DBOSUnexpectedStepError` verir. Plan iki adımı birleştiriyor, üçüncüyü yazmıyor.
     - Yapılandırmadaki `application_version`, `PATCHING_ENABLED`'ı geçersiz kılıyor (`_dbos.py:508–513`). Plan bunu yasaklamıyor.
     - H17 hazır çözüm notu hâlâ "aynı executor kimliği ve sürümle kurtarma" diyor; patching bu listede yok.
   - Düzeltme: K11'e üç adımlı yaşam döngüsü, async adlar (`patch_async`, `deprecate_patch_async`) ve "`application_version` / `DBOS__APPVERSION` verilmez" kuralı yazılsın. H17 hazır çözüm notuna patching eklensin.

ÖNERİLER (karar etkilemez):
- `_name_filter`, uygulama adı boş (NULL) satırları her uygulamaya eşleştiriyor (`_sys_db.py:896–904`). `Jobs` adaptörü `EnqueueOptions.application_name`'i zorunlu kılsın; kuyruk adları uygulama başına benzersiz olsun; bunun için bir test yazılsın.
- `DBOS__VMID` uygulamalar arasında çakışsa da kurtarma güvenli, çünkü süzme ad düzeyinde yapılıyor. Yine de kimlik düzeni (ör. `ingest-1`) ADR-056'da yazılsın.
- K10 "`from_openapi` çıkışının hangi vekilden geçeceği M3'te security görüşüne bağlanır" diyor; M3 satırı ise "`mcp-egress`'ten geçer" diye önceden karar veriyor. İkisi tek ifadeye indirilsin.
- docs/20:3 hâlâ "Durum: taslak — TL onayı bekliyor"; onaylı commit'le çelişiyor (v3'te de yazılmıştı).
- P0 kapısı için not (bu kapının konusu değil): P0.md@4d32108:30, Presidio'yu §8'de "kapalı" yazıyor. Sözlükteki "kapalı" "mimari hazır" demek; Presidio için mimari yok, doğru durum "yok". Aynı satırın 3. satırı yol haritasını hâlâ "sürüm 3, 85fa2ad" olarak anıyor.
- LiteLLM `custom_code` koruyucusu kurumsal etiket taşımıyor ve kısıtlı ortamda çalışıyor (docs.litellm.ai/docs/proxy/guardrails/custom_code_guardrail). K14'ün kurum koruyucularını "yürürlükte" tutması lisans açısından sorunsuz.
- Sıra ve bağımlılık: yeni bir döngü ya da eksik bağımlılık görmedim; M3 → H20 eklenmiş. 1. bulgu uygulanırsa H18 küçülür, HS'ye dayanması yeterli kalır.

Kaynaklar: dbos 3.2.0 wheel (`_dbos.py`, `_sys_db.py`, `_client.py`, `_enqueue_options.py`); https://docs.dbos.dev/python/tutorials/upgrading-workflows ; https://docs.litellm.ai/docs/proxy/guardrails/custom_code_guardrail ; depo: backend/tests/test_modules.py; `git show 80b6ffd:docs/ANAYASA.md` (§4.2, §7.13, §8, §15, §16); `git show 4d32108:docs/planlar/P0.md`; docs/denetim/2026-10-12-plan-v3-tasarim.md.
