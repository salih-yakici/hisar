# TL kararı — GS: kod ana oturumda

Tarih: 2026-11-27

Bağlam: GS planı (`docs/planlar/GS.md`) studio (platform-engineer), voice (voice-engineer), harness webhook
(agent-engineer), dış API (public-api-engineer), portal (frontend-engineer) ve katalog (platform-engineer) dosyalarına
dokunur. Alt ajan izin istekleri TL'nin telefonuna düşmediği için ana oturum önerildi.

TL'ye soru: "Kodu kim yazsın?" (seçenekler: "Ana oturum (Önerilen)" — kodu yönetici yazar, denetmen ve reviewer alt ajan;
"Sahip ajanlar")

TL'nin sözü (aynen): "Ana oturum (Önerilen)"

Karar: GS'nin kod adımları (1–6, iki faz) ve her fazın teslim kapısına kadar olan süre (hedefli reviewer bulgusu
düzeltmeleri dahil) ana oturumda yönetici tarafından yazılır; sahipler plandaki dosya tablosundaki gibi. Dış API
sözleşmesi değişikliği (adım 4) için public-api-engineer onayı (§11) ve analiz kalitesi ölçümü için ai-quality alt ajan
olarak çağrılır; kod yazmazlar. Kod commit'leri `TL istisnası:` satırında bu kayda atıf yapar; kayıtlar denetmen
çıktısıyla aynen yazılır.
