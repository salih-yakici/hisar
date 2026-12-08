# TL kararı — SAS: kart yüksekliği ölçütü ve kayıt sırası

Tarih: 2026-12-08 · Plan: docs/planlar/SAS.md @ 2e7a49a97ba913b58d0468234a076d959d77eac2 · Teslim kaydı: docs/denetim/2026-12-08-sas-teslim.md (ŞARTLI UYGUN)

Tür: ADR-102 madde 2 (B), TL'ye sorulan ölçüm ayrıntısı ve kayıt sırası.

1. **Şart 1 — kart yüksekliği.** Soru: sıradan kart 347 → 164 px (%47); uyarı satırı + grup kısıtı olan kartın ızgara
   satırında 200 px (%58); uyarı satırı yalnızca uyarı / şablon güncellemesi varsa çıkar. KARAR (TL, aynen):
   "%58'i kabul et (Önerilen)". Kod değişmez; ölçüt uyarısız kart için "yarısı ya da altı", uyarılı kart için %58.
2. **Şart 2 — kayıt sırası.** Soru: 6119e606, ace50148, 7b01eda2 iletilerinde `Yönetici kararı:` satırı yok; kayıt
   sonradan ce00fcfd'de. KARAR (TL, aynen): "Sırayı kabul ediyorum (Önerilen)". Geçmiş yeniden yazılmaz.
3. **Bulgu 3 — tasarım kaydının değiştirilerek yazılması** (2026-12-08-sas-tasarim.md) TL'ye raporlandı (aynı soruda);
   karar, SHA ve teslim notları korunmuş. Bundan sonra denetmen çıktısı aynen yazılır (teslim kaydı aynen yazıldı).
