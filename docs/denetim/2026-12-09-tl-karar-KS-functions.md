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
