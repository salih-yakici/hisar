# TPD: Türkçe PDF yazı tipi ve boş skill dosyası

Sürüm 1, 2026-12-31. Tek aşama, tek PR.

## Sorun

1. Asistanın kod yazarak ürettiği PDF'te ğ, ş, ı, İ yer yer siyah kare çıkıyor (`TKF-20261231-012-1444.pdf`: düz metin doğru, tablo hücreleri bozuk). Neden: PDF kütüphanesinin (reportlab) varsayılan yazı tipi Helvetica bu harfleri basmıyor. Bugünkü önlem, araç açıklamasında modele yazılmış bir ipucu (`PDF_FONT_HINT`); model bir hücrede unutunca bozuluyor.
2. İçeriği boş ek dosyayla skill uyarısız kaydediliyor; asistan 0 baytlık dosyayı çalıştırıyor.

## Çözüm

1. Kod çalıştırma imajına Liberation Sans eklenir (serbest lisans OFL, Helvetica ile aynı ölçüde; sunum modülünde zaten kullanılıyor). reportlab'ın kendi uyarlama dosyası `reportlab_mods.py`, Helvetica'nın dört adını (normal, kalın, italik, kalın italik) bu yazı tipine bağlar. Modelin yazdığı kod değişmeden doğru basar.
2. Modele yazılan ipucu silinir: `PDF_FONT_HINT`, `finance-report` skill'i ve `finance-analyst` şablonundaki DejaVu cümleleri. Yerine yeni metin yazılmaz.
3. İçeriği boş (yalnız boşluk dahil) ek dosya kaydedilmez. Ekranda satırın altında, sunucuda da aynı kural: "Dosya boş, içeriğini ekle ya da kaldır". Önceden kaydedilmiş skill'ler çalışmaya devam eder; kural bir sonraki kayıtta uygulanır.

## Kabul ölçütü

- Yazı tipi hiç seçilmeden üretilen PDF'te düz hücre, kalın başlık, paragraf ve doğrudan çizilen metin "İş, duvarı, şube, ĞÜŞİÖÇ" harflerini doğru basar; siyah kare yoktur.
- `pdf-report` betiği eskisi gibi çalışır.
- Boş dosyayla kayıt ekranda ve sunucuda reddedilir; dolu dosya etkilenmez.

## Dosyalar ve sahipler

| Sahip | Dosya |
|---|---|
| devops | `infra/sandbox/Dockerfile`, yeni `infra/sandbox/reportlab_mods.py`, imaj sürümü `hisar-sandbox:4`: `compose.yml`, `Makefile`, `k8s/sandbox-service.yaml`, `k8s_escape_check.py` (PDF denetimi de burada), `security/scan.sh`, `security-nightly.yml`, docs/08 |
| agent-engineer | `sandbox_service/config.py`, `code_tools.py` ve testi, `catalog/skills/finance-report/SKILL.md` |
| platform-engineer | `studio/contract/skills.py` (`check_files`) ve testi, `catalog/finance-analyst.yaml`, docs/03 |
| frontend-engineer | `features/skills/schemas.ts`, testi, İngilizce metin |
| test-engineer | `test_images_pinned.py`, `test_pip_audit_ignore.py`, `fixtures/model_texts.txt` |
| yönetici | ANAYASA §8 sandbox satırına Liberation Sans, plan ve denetim kaydı |

## Hazır çözüm ve seçenekler

- **Seçilen:** reportlab'ın belgeli uyarlama noktası. 2026-12-31'de geçici bir kapsayıcıda denendi: aynı kod önce siyah kare, sonra bütün harfleri doğru bastı.
- Yazı tipini modele daha sık hatırlatmak: istem yaması, bırakıldı.
- LibreOffice ya da WeasyPrint: imaja yeni ve büyük bağımlılık, bu hata için gereksiz.

## Kapsam dışı

- PDF'in görünümü ve sütun genişliği modelin yazdığı koda bağlıdır.
- `pdf-report` betiğinin kendi DejaVu yazı tipi değişmez.
- Göç, yetki, dış API ve yeni kısıt yok.

## Geçiş

Bir kez `update.sh`; sandbox imajı yeniden kurulur. Geri dönüş: `SANDBOX_IMAGE=hisar-sandbox:3`.
