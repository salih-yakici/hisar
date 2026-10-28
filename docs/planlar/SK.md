# Plan: SK — Şablon kataloğu: operatörden bütün kurumlara dağıtım

**Durum: onaylandı (TL, 2026-10-28: "onaylıyorum başla").** Kaynak: TL (2026-10-28): "Tüm kurumlar için sonradan oluşturacağımız şablonları
distribute edebilmeliyiz … ayrı bir rol … ve mekanizma". Kararlar (TL, 2026-10-28): operatör konsolundan yayım;
operatör + "katalog editörü" rolü; hedef herkes ya da seçili kurumlar; yeni sürümde bildirim + farkla uygula.

## Bugün
- Şablonlar `catalog/*.yaml` (studio `catalog_files`): her kurumda görünür, ama yeni şablon = commit + `guncelle.sh`.
- Asistan `template_slug` + `template_version` taşır; şablon değişince kuruma haber yok.
- Operatör: `hisar-ops` realm'i, `platform-operator` rolü, operatör konsolu (ADR-029). Pazaryeri (ADR-062) mühürlü /
  kurulan ajan modeli; şablon (açık, kopyalanıp düzenlenen) için kullanılmaz.

## Tasarım
**Veri (studio, kiracısız katalog — pazaryeri kataloğuyla aynı desen):**
- `catalog_templates` (slug, durum: taslak / yayında / geri çekildi, hedef: herkes / seçili, oluşturan, zamanlar),
  `catalog_template_versions` (şablon, sürüm, tanım + vitrin alanları; değişmez), `catalog_template_audience`
  (şablon, kurum). Yazan yalnızca `hisar_ops` (ops-api), okuyan `hisar_app` (portal); RLS yok (kiracısız), kurumun
  görmesi gerekeni portal servisi hedefe göre süzer.
- Dosya şablonları "yerleşik" olarak kalır; kısa adlar iki kaynakta tekil (çakışan yayım reddedilir).
- Doğrulama tek yerden: bugünkü yükleyici kuralları (`Definition.validated`, katalog skill'leri, araç sınırı,
  `verified` için ≥ 40 senaryoluk değerlendirme) dosya ve veritabanı şablonuna aynı.

**Roller (hisar-ops realm'i):** `platform-operator` her şeyi yapar; yeni `catalog-editor` yalnızca şablon kataloğunu
(liste, taslak, yayım, hedef, geri çekme). Konsol girişi iki rolle de açılır (parola + OTP aynı); uçlar rolle korunur,
katalog editörü kurum onayı / askıya alma / kısıt / fiyat göremez. `make kc-operator email=… rol=catalog-editor`.
ADR-029 eki.

**Operatör konsolu › Şablonlar:** liste (durum, son sürüm, kaç kurumda kullanılıyor — yalnızca sayı); yeni şablon:
YAML yükle (SD'nin dışa aktardığı dosya dahil) ya da formla; önizleme (katalog kartı görünümü); "Yayımla" → yeni
sürüm (değişmez), hedef herkes / seçili kurumlar; "Geri çek" (yeni kurulum kapanır, var olan asistanlar çalışır).
Denetim: operatör işlemleri ops denetim kaydına (kim, şablon, sürüm, hedef; içerik yok).

**Portal:**
- Katalog: yerleşik + hedefi tutan yayındaki şablonlar (aynı kart, "yeni" rozeti ilk 14 gün).
- Asistan bir şablondan kurulmuşsa ve şablonun daha yeni sürümü varsa asistan sayfasında "Şablonun yeni sürümü var
  (v1 → v2)": fark (bugünkü sürüm farkı görünümü: talimat, araçlar, skill'ler, ayarlar), **Taslağa uygula** — yalnızca
  şablondan gelen alanlar değişir; kurumun koleksiyonları, bağlantıları, grupları, alt asistanları korunur; sonra
  kurumun yayın kuralıyla yayım (değerlendirme şartı dahil). "Şimdilik değil" o sürüm için bildirimi kapatır.
- Bildirim portal içinde (Asistanlar listesinde rozet, asistan sayfasında şerit); e-posta bu planda yok.

## Adımlar (adım başı commit)
1. **ADR-080 + göç:** tablolar, izinler (`hisar_ops` yazar, `hisar_app` okur, `hisar_ro` yok), studio sözleşmesi
   `TemplateCatalog` (dosya + veritabanı birleşik), doğrulamanın ortak işlevi, portal Katalog uçları yeni kaynaktan.
2. **Rol:** `catalog-editor` (realm dosyası + `make kc-operator`), giriş politikası iki rol, ops uçlarında rol denetimi.
3. **ops-api uçları:** şablon listesi / taslak / YAML yükleme / yayım / hedef / geri çekme; ops denetim kaydı.
4. **Operatör konsolu ekranı** (portal-ekrani akışı; dört durum, iki boyut).
5. **Portal güncelleme bildirimi:** "yeni sürüm var", fark, "taslağa uygula", "şimdilik değil" (göç: kurumun kapattığı
   sürüm — `assistant_template_dismissals` ya da asistan satırında alan).
6. **Belge:** docs/02, 03, 10, 08 (rol açma), catalog/README (konsoldan yayım), ADR-029 eki.

## Kapsam dışı
Skill'lerin konsoldan yayımı (skill'ler git'te kalır; şablon yalnızca katalogdaki skill'leri kullanır); şablon için
e-posta bildirimi; değerlendirme setinin konsoldan yüklenmesi (`verified` yine dosya yoluyla); pazaryeri açılışı.

## Doğrulama
DB testleri (izinler: `hisar_app` yazamaz, `hisar_ops` kurum tablosu göremez; hedef süzgeci), servis testleri
(yayım değişmezliği, kısa ad çakışması, hedef, geri çekme, taslağa uygulamanın kurum alanlarını koruması), API
testleri (katalog editörünün yetki sınırı), ön yüz (vitest, tsc, eslint, prettier, ekran görüntüleri iki boyut),
e2e yalnızca TL isterse.

## Uygulama notları (2026-10-28)
- Adım 1–5 commit'lendi; adım 6 belge + katalogdaki "Yeni" rozeti (planın Portal maddesi, adım 1'de yalnızca alan
  eklenmişti).
- Plandan farklar (anayasa ya da kural gereği): hedef tablosu `catalog_template_audience` kurum kimliği taşıdığı için
  RLS + FORCE (plan "RLS yok" diyordu; kiracı süzgeci değişmezi). Kiracısız operatör işlemlerinin denetimi kurumun
  `audit_log`'una değil, studio'nun yalnızca eklenen `catalog_template_events` tablosuna (göç 0072) yazılır; kullanım
  sayısı `catalog_template_usage()` ile. Kurum kısa adı ↔ kimlik platform dizininden, bağlamada (studio dizin tablosunu
  okumaz). Taslak ucu form için `{document}` da alır; kural nedeni `details.reason` ile konsolda gösterilir.
- Kapatılan sürüm asistan satırında (`assistants.template_dismissed_version`, göç 0073).
