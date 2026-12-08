# TL kararı — MH: kayıt sırası

Tarih: 2026-12-08 · Plan: docs/planlar/MH.md @ 68aafbbb39eb188da9482898817aaa83ed7b1af0 · Teslim kaydı: docs/denetim/2026-12-08-mh-teslim.md (ŞARTLI UYGUN, şart 1)

Tür: ADR-102 madde 2 (B), kayıt sırası.

Soru: 997da9a9, 3d70dee1, 21144b52, ea869c7d iletilerinde `Yönetici kararı:` satırı yok; karar kaydı sonradan yazıldı (22ad3c38, fe657439, 884b1368). Sapmalar davranışsız (dosya yeri, test yolu, değişken adı, adım sırası). SAS'taki sapmanın tekrarı; bundan sonra kayıt commit'ten önce yazılıyor (4566d331'de öyle yapıldı).
KARAR (TL, aynen): "Sırayı kabul ediyorum (Önerilen)". Geçmiş yeniden yazılmaz.

Süreç bulgusu (TL'ye raporlandı): aynı sapma iki işte üst üste. Önlem: plan metninden sapan her uygulama kararında kayıt maddesi commit'ten önce yazılır ve iletiye `Yönetici kararı:` satırı girer; görev özetinde sahip ajana bu açıkça söylenir.
