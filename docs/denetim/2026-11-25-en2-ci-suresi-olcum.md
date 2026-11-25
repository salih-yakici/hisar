# EN2 `enum-maps.test.ts` CI süresi ölçümü (2026-11-25)

TL kararı: `docs/denetim/2026-11-25-tl-karar-en2-ci-suresi.md` ("Push sonrası ölç (Önerilen)").

İlk CI koşusu: run 45558579158 (push 4a13a6f3..f4de51e6, HEAD f4de51e6), sonuç success (altı işin altısı).

| Ölçüm | Yerel | CI (ubuntu, "Ön yüz denetimleri") |
|---|---|---|
| `src/enum-maps.test.ts` (5 test) | 13,9 sn | 41,6 sn |
| S18a ekleme denemesi | 13,1 sn | 41,3 sn |

`TRIAL_TIMEOUT_MS = 120_000`; kararın 60 sn eşiğinin altında, düzeltme gerekmez. Pay ≈ 2,9×; süre 60 sn'ye
yaklaşırsa (enumMap çağrısı arttıkça) ayar ayrı küçük işte ele alınır.
