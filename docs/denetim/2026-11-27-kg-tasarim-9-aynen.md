PLAN SÜRÜMÜ: `e8e4889250e4137192b95cea379fddd133b16edb` — `docs/planlar/KG.md` (sürüm 11)
KARAR: ŞARTLI UYGUN
ÖZET: Adım 9'un iki kalemi doğru, dar kapsamlı ve istisna kaydının kapsamında. Ancak adım 8'den kalan eskimiş metin, reviewer'ın bulduğu iki yerden fazla. Kodda iki yorum daha eskimiş. Ek 5 de Ek 4'ün tersine çevrilen bir reddini yazmıyor. Bunlar plana alınmazsa ek teslim kapısında aynı bulgular yeniden çıkar. Tam koşunun yeniden yapılmaması kabul edilebilir (aşağıda). ŞARTLI UYGUN kod izni değildir.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 ADR kalemleri; anayasa değişikliği incelemesi madde 2 (ADR'nin kendi içinde çelişkisi)] `docs/adr/README.md:3916-3918` (ADR-090 Ek 4 › Reddedilenler) ve `:3940-3942` (Ek 5 › "Hero tek ton ve Başla").
   - Sorun: Ek 4, "tek renk katman (levhalar birbirine karışıyor)" seçeneğini reddetmişti. Adım 8 tam olarak bunu yaptı: dört levha tek ton turkuaz oldu.
   - Ek 5'teki yeni madde, aynı ekteki üç ifadenin yerine geçtiğini yazıyor. Ama Ek 4'ün bu reddinin TL kararıyla tersine çevrildiğini ve "levhalar karışıyor" gerekçesinin nasıl karşılandığını yazmıyor.
   - Sonuç: ADR okuyucusu reddedilmiş bir seçeneğin yürürlükte olduğunu görür. Bu, ek teslim kapısındaki anayasa değişikliği incelemesinde bulgu olur.
   - Düzeltme: adım 9'a bir ADR belge commit'i eklensin (yönetici yazar, TL onaylı). Ek 5'in "Hero tek ton ve Başla" maddesine şu cümle girsin: "Ek 4'ün reddettiği 'tek renk katman' TL kararıyla seçildi; levhalar tonla değil öğeleriyle ve etiketleriyle ayrışır". Gerekçe ölçümle desteklenecekse, adım 8'in önce / sonra görüntüsüne atıf yapılsın.

2. [ANAYASA §4.2 (yanıltıcı ve ölü yorum); §13 belge güncel; adım 9'un kendi amacı] `KG.md` › Adım 8 kapanış düzeltmesi, dosya tablosu.
   - Sorun: adım 8'den sonra eskiyen ama listede olmayan iki yorum var:
     - `frontend/src/features/landing/components/hero/turkiye-map.tsx:6`: "batıdan doğuya mavi → magenta". Harita artık turkuaz → açık turkuaz (`landing.css` `.hx-map`, 760fb6c3).
     - `frontend/src/brand-theme.css:32`: "lime yalnızca küçük işarette (ADR-090 Ek 5)". Bu, Ek 5'in yeni hâliyle çelişiyor; reviewer'ın docs/10 bulgusuyla aynı türden.
   - Düzeltme: iki yorum adım 9'un dosya listesine eklensin. Sahibi frontend-engineer, kodu yönetici yazar, istisna kapsamında.
     - `turkiye-map.tsx:6` → "turkuaz → açık turkuaz (KG)".
     - `brand-theme.css:32` → "lime küçük işarette ve karşılamadaki Başla dolgusunda".

Şartlar:
- Ş14: Bulgu 1. Ek 5'e, Ek 4'ün "tek renk katman" reddinin TL kararıyla tersine çevrildiğini yazan cümle eklenir; adım 9'da ayrı bir ADR belge commit'i. Anayasa değişikliği incelemesi ek teslim kapısında yapılır.
- Ş15: Bulgu 2. `turkiye-map.tsx:6` ve `brand-theme.css:32` yorumları adım 9'un dosya listesine girer.

Doğrulananlar (kanıt):
- Reviewer'ın bulguları kodda doğru:
  - docs/10'daki tema satırında "lime `#C6FF3A` yalnızca küçük işaret" ifadesi var. Gerçek satır numarası 118; plan "116–117" yazıyor. Satır numarası planda düzeltilmeli; tek başına şart değil.
  - `hero.tsx:11`'de "(katman başına ton)" var.
  - Önerilen metinler Ek 5 ve design-dna'nın `iris` satırıyla aynı söyleyişte.
- Yürütme: `docs/denetim/2026-11-27-tl-karar-kg-adim8-ana-oturum.md`, "adım 8'i ve onun ek teslim kapısına kadar olan süreyi (hedefli reviewer bulgusu düzeltmeleri dahil)" kapsıyor. Adım 9 bu kapsamda; yeni istisna kaydı gerekmiyor.
- Sürüm 11 diff'i yalnızca adım 9 bölümünü, 9. adım satırını, uygulama sırasını ve sürüm notunu ekliyor. Adım 0–8 aynı.
- `python3 .github/scripts/tl_approval.py main e8e48892` → "25 commit denetlendi, 0 sorunlu", çıkış 0. İleti satırı doğru biçimde: `TL onayı: 2026-11-27 — "KG sürüm 11 ile düzelt (Önerilen)"`.
- `git diff e8e48892 -- docs/planlar/KG.md` boş.
- Hedefli kontroller ve tam koşu: kabul.
  - Adım 9 yalnızca yorum ve belge değiştiriyor; Ş14 ve Ş15 eklendikten sonra da öyle kalıyor (TSX ve CSS yorumu, ADR, docs/10).
  - Bu değişiklik derlenmiş çıktıyı ve davranışı etkilemez. Tam koşu adım 8'den hemen sonra yapıldı (162 / 660).
  - Planda prettier, eslint, tsc -b ve `vitest features/landing` hedefli olarak koşuluyor; TL'nin "tam koşu yalnızca sonda" düzeniyle de uyumlu.
  - Bu, teslim kapısını değiştirmez. Ek teslim kapısında `frontend-gates` › Kapı komutlarının tamamını (vitest, tsc -b, eslint, prettier src e2e, audit; rota değişmediği için build isteğe bağlı) kendim koşacağım.

ÖNERİLER (karar etkilemez):
- docs/10:118 aynı satırda "turkuaz `#08D1D1` → magenta sahne" diyor. Hero artık tek ton turkuaz; sahne ışıkları için bu ifade hâlâ doğru mu, adım 9'da birlikte bakılsın.
- Ek teslim kapısı girdisine, ileti düzeltmesi kaydının yolu ve adım 8 ile adım 9'un ölçümleri (Başla dolgu / yazı rengi, levha ve nokta rengi) yazılsın.

Koşulan testler: `python3 .github/scripts/tl_approval.py main e8e4889250e4137192b95cea379fddd133b16edb` → çıkış 0. `git grep` ile eskimiş ifade taraması yapıldı (yukarıdaki iki ek yorum ve ADR satırları bu taramada çıktı). Ön yüz testleri koşulmadı: tasarım kapısı.
Doğrulanamayan risk: Ek 4'teki "levhalar birbirine karışıyor" gerekçesinin tek ton turkuazda görsel olarak doğrulanıp doğrulanmadığını bilmiyorum. Adım 8'in önce / sonra görüntüsünü görmedim.
