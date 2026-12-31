# TPD: Türkçe PDF yazı tipi, boş skill dosyası, asistanda taslağı kaydetme

Sürüm 2, 2026-12-31. Tek aşama, tek PR. Sürüm 1'e eklenen: Times ve Courier adları, üst şeritte "Taslağı kaydet", taslak kaydetme hatası.

## Sorun

1. Asistanın kod yazarak ürettiği PDF'te ğ, ş, ı, İ yer yer siyah kare çıkıyor. PDF kütüphanesinin (reportlab) yerleşik yazı tipleri bu harfleri basmıyor. Bugünkü önlem modele yazılmış bir ipucu (`PDF_FONT_HINT`); model bir hücrede unutunca bozuluyor.
2. İçeriği boş ek dosyayla skill uyarısız kaydediliyor; asistan 0 baytlık dosyayı çalıştırıyor.
3. Asistan düzenlerken kaydetmek için sayfanın altına inmek gerekiyor; Yayınla ise üstte.
4. Davranış adımında (talimat, yaratıcılık, araç turu …) kaydedince değişiklik sunucuya yazılıyor ama form "Kaydedilmemiş değişiklik var"da kalıyor, Yayınla açılmıyor. Neden: boş model ayarı kutuları formda `null`, kayıttan dönen başlangıç değerinde ise yok; form ikisini farklı sayıyor (`wizard-values.ts` `fromAssistant`, `sampling`). Testle yeniden üretildi.

## Çözüm

1. Kod çalıştırma imajına Liberation yazı tipleri eklenir (OFL; Helvetica, Times ve Courier ile aynı ölçüde). reportlab'ın kendi uyarlama dosyası `reportlab_mods.py`, bu üç ailenin on iki adını onlara bağlar. Derleme, adların bağlı olduğunu denetler; değilse durur.
2. Modele yazılan ipucu silinir: `PDF_FONT_HINT`, `finance-report` skill'i ve `finance-analyst` şablonundaki DejaVu cümleleri. Yerine metin yazılmaz.
3. İçeriği boş (yalnız boşluk dahil) ek dosya kaydedilmez: "Dosya boş, içeriğini ekle ya da kaldır". Kural ekranda ve yalnız kurum skill'inin kaydında (`clean_content`); kurulu pazaryeri ajanları, eski sürümler ve kayıtlı skill'ler çalışmaya devam eder.
4. Üst şeritte "Taslağı kaydet", Teste yayınla ve Yayınla'nın yanında; şerit kaydırınca üstte kalır. Alttaki "Taslağı şimdi kaydet" ve son adımdaki "Taslağı kaydet" kalkar. Yeni asistanda alttaki "Taslak olarak oluştur" aynı kalır. Düzenleyebilen ama yayınlayamayan kişi yalnız kaydet düğmesini görür. Maket: `taslak-kaydet.html` (TL onayı 2026-12-31).
5. `fromAssistant`, bilinen bütün model ayarı adlarını boş (`null`) başlatır; kayıtlı değer üstüne yazılır. Sunucuya giden gövde değişmez.

## Kabul ölçütü

- Yazı tipi hiç seçilmeden ya da Helvetica, Times, Courier seçilerek üretilen PDF'te düz hücre, kalın başlık, paragraf ve doğrudan çizilen metin "İş, duvarı, şube, ĞÜŞİÖÇ" harflerini doğru basar.
- `pdf-report` betiği eskisi gibi çalışır.
- Boş dosyayla kayıt ekranda ve sunucuda reddedilir; boş dosyalı kurulu paket açılır, eski sürüme dönülebilir.
- Kayıtlı bir asistanda Davranış adımında talimat değişir, şeritten kaydedilir, form temizlenir ve Yayınla açılır. Yazıp geri alınca da form temizdir. Test, model ayarları dolu bir model listesiyle koşar.
- Şerit masaüstünde ve telefonda kaydırınca görünür kalır; klavyeyle ulaşılır; hata olan adıma götürme sürer.

## Dosyalar ve sahipler

| Sahip | Dosya |
|---|---|
| devops | `infra/sandbox/Dockerfile`, yeni `infra/sandbox/reportlab_mods.py`, `hisar-sandbox:4` (`compose.yml`, `Makefile`, `k8s/sandbox-service.yaml`, `k8s_escape_check.py` ve PDF denetimi, `security/scan.sh`, `security-nightly.yml`), docs/08 |
| agent-engineer | `sandbox_service/config.py`, `code_tools.py` ve testi, `catalog/skills/finance-report/SKILL.md` |
| platform-engineer | `studio/domain/skill.py` (`clean_content`) ve testleri, `catalog/finance-analyst.yaml` (ai-quality danışılan), docs/03 |
| frontend-engineer | `features/skills/schemas.ts`; `wizard-values.ts`, `assistant-wizard.tsx`, `lifecycle-strip.tsx`; testleri, İngilizce metinler, docs/10 |
| test-engineer | `test_images_pinned.py`, `test_pip_audit_ignore.py`, `fixtures/model_texts.txt` |
| yönetici | ANAYASA §8 satırı, ADR-042 eki, plan ve denetim kaydı |

## Hazır çözüm

- reportlab'ın belgeli uyarlama noktası; 2026-12-31'de geçici bir kapsayıcıda denendi. Ön yüzde yeni bağımlılık yok; sabit şerit CSS `sticky`.
- Bırakılan: ipucunu artırmak (istem yaması); LibreOffice, WeasyPrint (büyük bağımlılık).

## Kapsam dışı

- PDF'in görünümü modelin yazdığı koda bağlıdır. `pdf-report` kendi DejaVu yazı tipiyle kalır.
- Göç, yetki, dış API ve yeni kısıt yok.

## Geçiş

Bir kez `update.sh`; sandbox imajı yeniden kurulur. Geri dönüş: değişikliği geri alan commit ve normal güncelleme.

## Ek: anayasa ve ADR metinleri

> **§8 (Kütüphane), yeni satır:** | | Sandbox PDF yazı tipi | Liberation Sans, Serif ve Mono 2.1.5 (SIL OFL 1.1; Debian `fonts-liberation`, sabit anlık görüntüden), yalnızca sandbox imajında; reportlab'ın Helvetica, Times ve Courier adları `reportlab_mods.py` ile bunlara bağlanır | yürürlükte (TPD, ADR-042 eki) | `reportlab_mods.py` eşlemesi |

> **ADR-042 eki (TPD, 2026-12-31).** **Karar:** sandbox imajına Liberation yazı tipleri eklenir; reportlab'ın Helvetica, Times ve Courier adları kütüphanenin kendi uyarlama modülüyle bunlara bağlanır. **Gerekçe:** yerleşik yazı tipleri ğ, ş, ı, İ basmıyor; modele yazılan ipucu sonucu garanti etmiyordu (§6.1 Ç8). **Reddedilen:** ipucunu artırmak (istem yaması); LibreOffice, WeasyPrint (büyük bağımlılık). **Geri dönüş koşulu:** yazı tipi PDF üretimini bozarsa imaj değişikliği geri alınır.
