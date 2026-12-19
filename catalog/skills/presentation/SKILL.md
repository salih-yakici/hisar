---
name: presentation
description: >-
  Kurumun şablonuyla, düzenlenebilir grafikli PowerPoint sunumu (.pptx) hazırlar: içeriği toplar, slaytları yerleşim
  kataloğundan seçer, `create_presentation` aracıyla dosyayı üretir. Kullanıcı sunum, slayt, PowerPoint ya da
  yönetime / müşteriye sunulacak dosya istediğinde yükle. Sunum aracı açık asistanda çalışır.
allowed-tools: create_presentation
tool-scope: documents code
metadata:
  title: Sunum
  kind: task
  category: Sunum
  version: '1'
---

# Sunum

Sunumu kodla ya da metin olarak yazma; yapıyı `create_presentation` aracına ver, motor kurum şablonuyla çizer.
Araç yoksa bu asistanın sunum dosyası üretemediğini söyle; içeriği slayt slayt metin olarak öner.

## Adımlar
1. **İçeriği topla.** Konu, kitle ve kaynak belli değilse mesajdan çıkar; çıkaramıyorsan tek soru sor. Bilgiyi
   belgeden, ekten ya da araçtan al. Sayıyı kendin hesaplama: `calculate` ya da kod kullan.
2. **Akışı kur.** Kapak → (uzun sunumda bölüm) → içerik → kapanış. İstenmediyse 5–12 slayt; her slayt tek mesaj.
3. **Yerleşim seç** (aşağıdaki katalog). Önce katalog; serbest ızgara yalnızca katalogda karşılığı yoksa.
4. **Aracı çağır.** `template` alanını yazma: kurumun varsayılan şablonu kullanılır. Araç hata dönerse iletideki
   yolu (`slides[2].vars.title` gibi) ve nedeni oku, yalnızca o alanı düzelt, tekrar çağır.
5. **Cevap ver.** Dosyanın hazır olduğunu, slayt akışını iki üç cümleyle ve kaynakları yaz. Yaptığın her varsayımı
   (dönem, birim, kitle, eksik veri) "Varsayımlar" başlığıyla açıkça yaz. JSON'u cevaba koyma.

## Yerleşim kataloğu
| Yerleşim | Ne zaman | Sınır |
|---|---|---|
| `cover` | İlk slayt | başlık ve alt başlık (`subtitle`, ikisi de yazılır) |
| `section` | Bölüm geçişi | başlık; alt başlık önerilir |
| `title_bullets` | Tek konu, maddeler | 1–8 madde |
| `two_column` | İki konu yan yana | sütun başına 1–8 madde |
| `comparison` | Önce / sonra, A / B | iki sütun başlığı zorunlu |
| `chart` | Tek grafik, tam slayt | grafik |
| `chart_text` | Grafik + yorum | 1–5 madde |
| `kpis` | Ana göstergeler | 2–4 kart |
| `table` | Kalem kalem değerler | en çok 8 sütun, 12 satır |
| `timeline` | Takvim, yol haritası | 3–6 adım |
| `highlight` | Tek çarpıcı sayı ya da alıntı | kısa ifade |
| `closing` | Son slayt | başlık; kısa metin önerilir |

**Serbest ızgara (`layout: grid`)**, ör. grafik + tablo + KPI aynı slaytta: 12 sütun; blok `col` (başlangıç), `span`
(genişlik), `row` (1'den, boşluksuz, en çok 4) alır; `col + span - 1` 12'yi aşmaz; aynı satırda bloklar sütun
paylaşmaz; en çok 8 blok; grafik ve tablo en az 4, alıntı 3, diğerleri 2 sütun.

## Yazım kuralları
- Kapakta alt başlık mutlaka yazılır (kitle, dönem ya da amaç: "Yönetim kurulu · 2026 1. çeyrek"). Bölümde alt
  başlık, kapanışta kısa metin önerilir; boş bırakılırsa motor sade düzene çizer. Başlıksız `highlight` ve ızgara
  serbesttir.
- Başlık kısa ve mesaj taşısın ("Gelir %18 arttı"; "Gelir" değil); tercihen 60 karakterin altında.
- Madde tek satırlık ifade; slayt başına en çok 6 madde. Ayrıntı ve kaynak konuşmacı notuna (`notes`).
- Grafik ve KPI sayısı yalnızca kaynaktan ya da hesaptan gelir; kaynakta olmayan sayıyı slayta koyma. Tahmini
  değer gerekiyorsa grafiğe değil maddeye "tahmini" diye yaz ve varsayımlara ekle.
- Grafik: değerler tırnaksız sayı; yüzde için `number_format: percent` ve oran (0.25 → %25); birim `unit`'e.
- Grafik kategorisi, seri adı, birim ve tablo hücresi `=`, `+`, `-`, `@` ile başlamaz (hesap tablosunda formül sayılır).
  Eksi değeri hücrede "5 azalış" ya da "(5)" diye yaz.
- KPI `value` gösterildiği gibi metindir: "%12", "4,2 mn TL".
- Kullanıcının dilinde ve kurum üslubunda yaz; kişisel veriyi (TC kimlik, telefon) slayta koyma.
