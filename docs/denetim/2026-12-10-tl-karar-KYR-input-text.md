# TL kararı — KYR adım 9 `input_text` taşıma + davranış (2026-12-10)

Kaynak: teslim kapısı kaydı `docs/denetim/2026-12-10-kyr-teslim.md` (1. tur, ŞARTLI UYGUN) şart 1.

Soru (TL'ye aynen soruldu): 9. adımın commit'inde (`7dbe567e`) `input_text` hem `domain/messages.py`'ye taşındı hem davranışı değişti (§4.2.12: taşıma ve davranış ayrı commit). Değişiklik güvenlik danışmasının "sistem iletisi hiçbir yolda yargıca gitmez" DÜŞÜK bulgusunun düzeltmesi; planlanmış ve testli. Dal denetimli, geçmiş yeniden yazılmaz.

TL kararı 2026-12-10: "Kayıtla kabul (Önerilen)" — kod değişmez; düzeltme kaydı (`2026-12-10-yonetici-karar-KYR-input-text-duzeltme.md`) yazılır; denetmen teslim kapısına yeniden bakar.

Yönetici notu: hata yöneticinin; güvenlik düzeltmesi taşıma commit'iyle aynı commit'e yönlendirildi ve önceki kayıt "davranış aynı" yazdı. Ders: davranışsız taşıma commit'ine sonradan düzeltme eklenecekse ayrı commit istenir.
