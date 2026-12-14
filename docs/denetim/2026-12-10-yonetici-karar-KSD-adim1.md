# KSD adım 1 — yönetici kararı (uygulama farkı, ADR-102 madde 2 (A))

Plan: `docs/planlar/KSD.md` sürüm 2 @ d92679e9 (UYGUN: `docs/denetim/2026-12-10-ksd-tasarim-3.md`).

Plan metni engel iletisi ekini `\((input|output)\)` olarak sabitliyor ve "bilinmeyen ek yok sayılır" diyor. Planın
ifadesiyle bilinmeyen ek (ör. `Content blocked: TCKN (both)`) tam eşleşmediği için iletinin tamamı uymayan ileti
sayılıyor ve etiket de düşüyordu (`rule=word`; kullanıcıya yanlış neden: "gizli ifade listesi").

Karar: `hisar_core/gateway_errors.py` ifadesi `Content blocked: ([A-Za-z0-9_]{1,24})(?: \(([^()]*)\))?` (fullmatch);
taraf yalnızca ekin içi `input` / `output` ise yazılır, değilse etiket korunur ve `side` ayrıntısı eklenmez. Ekten
sonra serbest metin varsa bugünkü uymayan ileti davranışı sürer. Etiket kuralı (24 karakter, `[A-Za-z0-9_]`) aynı;
biçime uymayan metin yanıta sızmaz. Davranış planın "bilinmeyen ek yok sayılır" niyetiyle aynı; fark yalnızca ifade.
Testler `backend/tests/core/test_gateway_errors.py`'de (`TCKN (both)`, `TCKN ()`, `TCKN (input) x`).
