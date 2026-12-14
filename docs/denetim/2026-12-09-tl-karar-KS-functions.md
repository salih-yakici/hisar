# TL kararı — KS: `functions` / `function_call` geçişsiz reddi (ADR-099 istisnası)

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · İnceleme kararı:
docs/denetim/2026-12-09-yonetici-karar-KS-inceleme.md madde 15

Tür: ADR-102 madde 2 (B), TL'ye tek soru.

Soru: düz model API'sinde eski OpenAI `functions` / `function_call` alanları üzerinden araç argümanı maskesi
atlatılabiliyordu (security Y1); bu alanlar artık 422 `validation_error`. ADR-099 eski alanı bir sürüm eşanlamlı tutmayı
ister; geçiş açığı açık bırakır. Geçiş süresi olmadan reddedilsin mi?

KARAR (TL, aynen): "Şu an aktif kullanan yok geçiş süresi vermene gerek yok ama burada bilgi maskeleme filanı mcp web
servisi bunlarda bloklamamak lazım sanki yoksa nasıl bilgi getirecek  iç sistemlerden bunun ayrımını yapıyor musun"

- Geçişsiz red: onaylı. docs/03 › Dış sözleşme değişiklikleri satırı "geçiş: yok — güvenlik".
- Cevabın ikinci kısmı (iç sistemlere giden araç çağrılarında maske / engel) ayrı soru olarak TL'ye gider (aşağıda
  sonuç eklenir).

## İkinci soru: araç argümanı ayrımı (2026-12-09)

Soru: asistanın araçlara gönderdiği argümanlarda maske / engel nasıl ayrımsın (bugün: çıktı taraması açıksa bütün
araçlara, iç MCP / REST dahil; kapalıysa hiçbirine)? Seçenekler: iç bağlantılar muaf (öneri) / bugünkü gibi / araç
argümanı hiç maskelenmesin. KARAR (TL, aynen): "Araç argümanı hiç maskelenmesin".

Yönetici yorumu: araç çağrısı argümanı hiçbir yolda maskelenmez (asistan yolu, düz model geçişi, geçit); argümana
yalnızca ENGEL kuralları uygulanır. Bu, kayıt madde 14'teki "maskele, akış sürsün" kararının araç argümanı kısmının
yerine geçer → ADR-102 madde 2 (C): plan sürüm 7 ve denetmen. Sonuç olarak adım 13b'deki YAMA'nın (maske için akış
tamponu) gerekçesi düşer; planlayıcı kaldırılmasını ve izin kaydının kapanışını önerir.

## Plan sürüm 7 ve S2 (2026-12-09)

Soru: sürüm 7 (düz model yaması, asistan yolundaki ayrı araç argümanı katmanı ve `/internal/rules` zinciri silinir;
ENGEL yalnızca geçitte) ve tek sınırlama — düz model API'sinde akışlı + araçlı kullanımda ENGEL'e takılan araç
argümanı müşterinin kendi istemcisine ulaşır, akış sonra kesilir. KARAR (TL, aynen): "Onaylı, sınırlama kabul
(Önerilen)".

## Varsayılan profil kipi ve bulut (2026-12-09)

TL sorusu (aynen, teslim kapısı sırasında): "Bir de buluta çıkarken ke de yine maskeleme aktif edilebilemli. ( müşteri
isterse aktif etmesin ona kalmış, defaultta maskeleme açık olmalı) Bu şekilde yaptık değil mi ?" Yönetici cevabı: yeni
kurumun varsayılan profili izle kipinde açılıyor (T2), maske sayılıyor ama uygulanmıyor; bulut (dış model) yolu bu işte
yok, eklendiğinde ayrı plan (§7.13, ADR-104 notu). Soru: varsayılan profil uygula kipinde mi açılsın? KARAR (TL,
aynen): "kednisi açabiliyorsa kurum gerek yok, kendisi açınca çalışıyorsa problem yok." — Değişiklik yok: kurum Koruma
sayfasında varsayılan profili tek tıkla "Uygula" kipine alır (adım 15 ekranı, testli). Bulut yolu planında maske
varsayılan açık olur (İleride).
