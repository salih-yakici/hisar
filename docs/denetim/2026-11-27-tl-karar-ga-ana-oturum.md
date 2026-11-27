# TL kararı — GA: kod ana oturumda

Tarih: 2026-11-27

Bağlam: GA planı (`docs/planlar/GA.md`) sesli görüşme analitiğinin ön yüzünü (frontend-engineer) ve voice-agent'ın bekleme
ölçümünü (voice-engineer) değiştirir. Alt ajan izin istekleri TL'nin telefonuna düşmediği için KG / CK'deki gibi ana
oturum önerildi.

TL'ye soru: "Kodu kim yazsın?" (seçenekler: "Ana oturum (Önerilen)" — kodu yönetici yazar, denetmen ve reviewer alt ajan;
"Sahip ajanlar")

TL'nin sözü (aynen): "Ana oturum (Önerilen)"

Karar: GA'nın kod adımları (1 ve 2) ve teslim kapısına kadar olan süre (hedefli reviewer bulgusu düzeltmeleri dahil) ana
oturumda yönetici tarafından yazılır; sahipler frontend-engineer (`frontend/`, docs/10) ve voice-engineer
(`infra/voice-agent/`). Kod commit'leri `TL istisnası:` satırında bu kayda atıf yapar. Denetmen ve reviewer alt ajandır;
kayıtlar denetmen çıktısıyla aynen yazılır.
