# Yönetici kararı — GGI 5d tar satırlarının statement'ı (2026-12-14)

Konu: Denetim teslim notu 3 (docs/denetim/2026-12-14-ggi-tasarim-5.md) npm satırlarının kapanışını
"imajdan npm kaldırılınca / Playwright MCP 0.0.87 tabanı (S2 planı)" diye yazdırıyor. Security (5d danışması): tar'ı
0.0.87 kapatmaz (0.0.87'nin npm 11.21.3'ü de tar 7.5.22 taşır; plan GGI.md:118-120, :167); ADR-079 ek 1 kural 2
"hangi sürümle kapanacak" doğru yazılmalı.

Karar (b): 22 tar satırının statement sonu security önerisiyle: "imajdan npm kaldırılınca (S2 planı) kapatır;
Playwright MCP 0.0.87'nin npm 11.21.3'ü de tar 7.5.22 taşır". undici ve brace-expansion satırları teslim notu 3
metniyle kalır.

Tür (A): davranışsız metin; teslim notu 3'ün amacı (kapanışı adıyla yazmak) daha doğru karşılanır, kural 2'ye
yakınlaşır. Teslim kapısında denetmene raporlanır.

Not (TL'ye raporlanır): tar satırlarını yalnızca npm'in imajdan kaldırılması kapatır; S2 planı 12-31'den önce
bitmezse uzatma TL kararıdır.
