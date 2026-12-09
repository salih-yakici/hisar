# Yönetici kararı — KS adım 6: ai-quality şartları ve yargıca giden metnin kırpılması

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ b4c97318f58f560dff1a2b9695294c5bfb4c5e75 · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-3.md (UYGUN)

Tür: ADR-102 madde 2 (A); commit'ten önce.

1. **ai-quality ŞARTLI ONAY (2026-12-09), şartlar 1–6 adım 6'da uygulanır:** ayraç (`<<<`/`>>>`) etkisizleştirme +
   test; kurum konusu karar kuralı; kendine zarar tanımının daraltılması (politika / eğitim soruları ve yardım hattına
   yönlendiren cevap hariç); hakaret tanımı asistan / sistem hedefli ve hedefsiz ağır küfürü kapsar; tehdit mala ve
   kuruma zararı kapsar; nefret / ayrımcılıkta İK korunan özellikleri açık liste. Öneri: metin bloğundan sonra kısa
   kapanış hatırlatması da eklenir.
2. **Kırpma ile atlatma (ai-quality doğrulanamayan riski):** plan yargıca metnin ilk `JUDGE_MAX_CHARS` (6000)
   karakterini gönderiyor; zararsız dolgu + sonda saldırı anlam katmanından kaçar. Karar: sınırı aşan metinde yargıca
   baştan yarım ve sondan yarım pay gider (toplam aynı, ek çağrı yok, arada `…` işareti). Kural katmanı zaten bütün
   metne bakar. Davranış daha güvenli yönde; plan sabiti değişmez. `checks.py` (adım 5 dosyası) ve testi.
3. **job_token `_RESERVED`'e `nbf`, `sub`, `jti`** (security DÜŞÜK önerisi) adım 5'te.
4. **Ölçüm notu (sonraki iş, T1):** evals/guardrails setinin yeni anlama göre revizyonu (alıntı vakaları, 8 → 7 kategori
   eşlemesi, `sexual` vakası eksik, document tarafı) ölçüm planına; bu işte set değişmez.
