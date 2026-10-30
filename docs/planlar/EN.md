# Plan: EN — Kodda Türkçe terim kalmasın

**Durum: tamamlandı (2026-10-30).** TL (2026-10-30): "anayasaya kodlama da türkçe terim olmamasını ekle, ismi türkçe olan her kod
parçasını da ingilizceye çevir." AM3'ten önce yapılır. Kural: anayasa §4.2.1.

**Türkçe kalır:** yorum, belge (`docs/`), arayüz metni ve çeviri anahtarları, modele giden talimat metni, kullanıcı
verisi (kurumun asistan adları, kurumun verdiği kısa adlar).

## Adımlar (adım başı commit)
1. **Çalışma zamanı adları ve kayıtlı veri.** Araçlar: `kod_calistir` → `run_code`, `dosya_yaz` → `write_file`,
   `dosya_oku` → `read_file`, `dosyalari_listele` → `list_files`, `hatirla` → `remember`, `hatirlananlar` → `recall`,
   `arac_ara` → `search_tools`, `skill_oku` → `read_skill`, `asistana_sor` → `ask_assistant`. Argümanlar: `kod` →
   `code`, `dil` → `language`, `yol` → `path`, `icerik` → `content`, `klasor` → `folder`, `sorgu` → `query`, `anahtar`
   → `key`, `not` → `note`, `ad` → `name`, `dosya` → `file`, `asistan` → `assistant`, `soru` → `question`. Sandbox:
   `girdi/` → `input/`, `cikti/` → `output/`, `onceki/` → `previous/`. Göç: kayıtlı asistan tanımları, sürümler, kurum
   skill'leri, değerlendirme senaryoları.
2. **Katalog.** Şablon ve skill kısa adları, betikler (`rapor.py`, `fortios_ozet.py`). Göç: asistanların
   `template_slug` ve skill başvuruları.
3. **Değerlendirme JSON'u ve küçükler.** Modelden beklenen JSON anahtarları (`karar`, `gerekce`, `pasaj`, `soru`,
   `cevap`, `ifadeler`), sihirbaz kimlikleri, betik değişkenleri, kabuk betikleri, e2e ve test dosyaları,
   `tl_onayi.py`, `.claude` skill ve rol adları.
4. **URL yolları.** Portal ve operatör rotaları İngilizce; eski adresler yeni adrese yönlenir (yer imleri, e-postadaki
   bağlantılar). **TL kararıyla değişti:** yönlendirme ve takma ad yok; eski adresler ve `assistant:dokuman-asistani` artık çalışmaz.
5. **Bekçi.** Yeni Türkçe adı yakalayan otomatik test (tanımlayıcıda Türkçe harf, bilinen Türkçe adlar).

## Bilinçli sınırlar
Biten koşuların kayıtlı adımları değişmez (`runs` değişmezliği, ADR-059): portal eski araç adlarını da etiketler.
Yayınlı sürümler de değişmez (`assistant_versions`, `tenant_skill_versions` tetikleyicisi): eski adı anan talimat
yeniden yayınlanınca düzelir, taslak "yayınlanmamış değişiklik" görünür.
Çeviri anahtarları Türkçe kalır (ADR-023). CSV içe aktarmadaki Türkçe sütun başlıkları kullanıcı girdisidir, kalır.

## Uygulama notları
- Yerleşik asistanlar dış API dahil `document-assistant`, `general-assistant`; takma ad yok (TL: "herşeyi çevir").
- Yayınlı sürümler değişmez: asistanlar güncellemeden sonra **yeniden yayınlanır**. O zamana kadar eski sürüm eski skill
  kısa adlarını ve türünü taşır; `tenant_skill_versions.kind` kısıtı `NOT VALID`.
- Bağlantı değerleri `on-prem` / `cloud`, skill kaynağı `org`. Göçler 0076, 0077, 0078.
- Güncelleme betiği `infra/host/update.sh` oldu. Çalışan betik kendini silmesin: bir kez önce elle `git pull`, sonra yeni
  betik.
- Bekçi: `backend/tests/test_english_code.py`.
