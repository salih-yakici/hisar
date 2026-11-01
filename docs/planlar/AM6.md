# AM6 — Metin kalıbı yamalarının ölçülerek sadeleşmesi (plan, TL onayı bekliyor)

Kaynak: `docs/planlar/AM.md` §1.1, §3.8, §5. Kural: ölçmeden kaldırılmaz. Kanıt: harness ölçümü gerilemez.

## Kapsam (`backend/modules/harness/services/harness.py`)
| Sorun | Tür | Ne yapar | Plan |
|---|---|---|---|
| `empty`, `empty_final`, `invalid_args` | yapısal, kalıp yok | yeniden ister | kapsam dışı, kalır |
| `announced_action` | Türkçe kalıp | işi ilan edip araç çağırmayanı yeniden ister | ölçülür; kaldırma adayı |
| `fabricated_approval` | Türkçe kalıp | çağrısız onay isteğini yeniden ister, sonra metni değiştirir | ölçülür; kullanıcıyı korur |
| `fabricated_file` | Türkçe kalıp | sahte dosya bağlantısını yeniden ister, sonra metni değiştirir | ölçülür; kullanıcıyı korur |

## Adımlar
1. **Ölçüm; ürün davranışı değişmez.** `make eval-harness` raporu üç kalıbı ayrı sayar: kaç turda tetiklendi, yeniden
   denemeden sonra araç çağrıldı mı, hangi cevapta tetiklendi (sentetik set). Ölçümdeki eski adlar güncellenir (`kod`,
   `cikti/`). TL sunucuda koşar.
2. **Üretim verisi.** Analitik panelindeki güvenilirlik sayıları (asistan başına, neden başına; içeriksiz). TL okur.
3. **Karar, TL ile.** Ölçüt:
   - **Kaldır:** ölçümde ve üretimde tetiklenmedi ya da tetiklendiğinde yanlış alarmdı.
   - **Koru:** tetiklendi ve yeniden deneme sonucu düzeltti.
   - `fabricated_approval` ve `fabricated_file` sıfır çıksa bile kaldırılmaları ayrıca sorulur: sahte onay ve sahte
     dosya kullanıcıyı yanıltır, yanlış alarmın bedeli tek model çağrısıdır.
4. **Kaldırma (kararla).** Kalıp, ipucu, test ve `frontend/src/lib/problems.ts` etiketi birlikte gider; geçmiş kayıtlarda
   görünen neden için etiket gerekiyorsa kalır. `make eval-harness` ve `make eval-patterns path=engine` gerilemez.
5. **Belge.** `docs/07`, `docs/19`, `AM.md`.

## Sınır
`eval-harness` ürünün `system.md`'si ve kısa bir görev metniyle, gerçek çerçeveyle koşar; tam motor, skill ve gerçek
bağlı sistem yoktur. Bu yüzden üretim verisi de karara girer. Üretim sayıları azsa sıfır "gereksiz" demek değildir.
Ölçümde sahte yazma aracı çağrıldıysa onay istemek sahte sayılmaz (üründe `proposed`).
