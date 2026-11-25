# Yönetici kararı — SON V4: docs/03 portal satırları V4 commit'ine (2026-11-25)

- Plan: `docs/planlar/SON.md` v4 @ 5b70276a; yetki: ADR-098 ek 5 madde 1, TL kaydı `2026-11-25-tl-karar-son-kapanis.md`.
- Bulgu (public-api-engineer, V4 dış sözleşme onayı sırasında): `docs/03-api-sozlesmesi.md` portal bölümündeki üç satır
  eski değerleri anlatıyor ve hiçbir adıma atanmamış — ses tasarlama `gender (kadin | erkek)`, analitik
  `weekly [{week, olumlu, notr, olumsuz}]`, `check_result: uydu · uymadi · gecersiz`. V4'ten sonra yanlış olurlar.
- Karar: üç satır, değişen kodun sahibi voice-engineer tarafından V4 commit'inde yeni değerlere güncellenir (§13: alan
  belgesi kodla aynı commit'te). Dış `/v1/audio/*` satırları X1'de kalır (public-api-engineer).
- Neden yetki içinde: davranış, sözleşme, yetki ya da anayasa değişmiyor; belge koda hizalanıyor; dosya sahibinin
  danışması alındı (public-api-engineer önerisi). Teslimde TL'ye raporlanır.
- Ek not (aynı adım): `catalog/voices/duru.yaml` açıklama düzeltmesi (reviewer V3 ORTA) V4'te; iletide Sapmalar satırı.
