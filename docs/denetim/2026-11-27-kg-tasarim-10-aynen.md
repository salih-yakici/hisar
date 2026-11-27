PLAN SÜRÜMÜ: `9483f8ee` — `docs/planlar/KG.md` (sürüm 12)
KARAR: UYGUN
ÖZET: Ş14 ve Ş15 karşılandı; plan sürüm 12 için kod izni var. Sürüm 12 yalnızca bu iki şartı, docs/10 satır numarası düzeltmesini ve "magenta sahne" değerlendirmesini ekliyor. Adım 0–8 değişmedi; adım 9'un ilk iki kalemi aynı kaldı.
BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-27-kg-tasarim-9.md`, ŞARTLI UYGUN, plan `e8e48892`):
- **Ş14 → karşılandı.**
  - Ek 5'e girecek cümle Ek 4'ün iki reddini ele alıyor:
    - "tek renk katman (levhalar birbirine karışıyor)" reddi TL kararıyla tersine çevrildi; ayrışmayı tonun yerine öğeler (yonga, model kutuları, bilgi dalgaları, agent'lar) ve etiketler sağlıyor. Cümle adım 8'in 1440 ve 375 tarayıcı görüntüsüne atıf yapıyor.
    - Harita reddinin gerekçesi ("katman tonlarına mavi → magenta daha uygun") katman tonu kalktığı için düşüyor.
  - ADR cümlesi ayrı bir belge commit'iyle, kod commit'inden önce girecek. Yazan yönetici, commit TL onaylı.
  - Anayasa değişikliği incelemesi ek teslim kapısında yapılacak.
  - TL'nin sözü reddin tersine çevrilmesini açıkça kapsıyor. Commit iletisi: `TL onayı: 2026-11-27 — "Onayla (Önerilen)" (plan sürüm 12; Ek 4 reddinin TL kararıyla tersine çevrilmesi dahil)`.
- **Ş15 → karşılandı.**
  - `turkiye-map.tsx:6` ("mavi → magenta" → "turkuaz → açık turkuaz (KG)") ve `brand-theme.css:32` ("lime yalnızca küçük işarette" → "küçük işarette ve karşılamadaki Başla dolgusunda") adım 9'un metnine ve dosya tablosuna girdi.
  - İki dosyanın sahibi de frontend-engineer. Kodu yönetici yazıyor; adım 8 istisna kaydının kapsamında ("hedefli reviewer bulgusu düzeltmeleri dahil").
- **Önerilerin durumu:**
  - docs/10'daki satır numarası :118 olarak düzeltildi.
  - "turkuaz → magenta sahne" ifadesinin olduğu gibi kalmasının gerekçesi kodla tutarlı. Kökteki sahne ışıkları hâlâ turkuaz → magenta: `brand-theme.css`'te `--iris-1: #08d1d1`, `--iris-2: #c91268`. Bölüm ışıkları ve küre de bu tonları kullanıyor.

Doğrulananlar:
- `python3 .github/scripts/tl_approval.py main 9483f8ee` → "26 commit denetlendi, 0 sorunlu", çıkış 0.
- `git diff 9483f8ee -- docs/planlar/KG.md` boş.
- 9. tur kaydı aynı commit'te; ilk iki satırı kaynak metinle aynı.

ÖNERİLER (karar etkilemez):
- Ek teslim kapısının girdisinde üç şey bulunsun:
  - Ek 5'in iki yeni maddesinin (a75a0ddb ve Ş14 cümlesi) commit SHA'ları; anayasa değişikliği incelemesi bunlar üzerinden yapılacak.
  - Adım 8'in önce / sonra görüntülerinin yolu.
  - İleti düzeltmesi kaydının yolu.
- Ek teslim kapısında `frontend-gates` › Kapı komutlarının tamamını kendim koşacağım. Adım 9 için planda yazan hedefli kontroller yeterli.

Koşulan testler: `python3 .github/scripts/tl_approval.py main 9483f8ee` → çıkış 0. Ön yüz testleri koşulmadı; bu bir tasarım kapısı.
Doğrulanamayan risk: Adım 8'in tarayıcı görüntülerini kendim görmedim. ADR cümlesindeki "levhalar öğeleriyle ayrışır" iddiası o görüntülere dayanıyor.
