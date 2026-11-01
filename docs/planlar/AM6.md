# AM6 — Metin kalıbı yamalarının ölçülerek sadeleşmesi (kapandı 2026-11-01)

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

## Sonuç (2026-11-01)
`make eval-harness`, `hisar-qwen3.8-27b`, 270 koşu: `announced_action` 12 kez tetiklendi, sonrasında araç 0; hepsi meşru
cevap ("numaranızı paylaşın, kontrol edeyim", kart sonrası "onaylarsanız oluşturacağım"). `fabricated_approval` ve
`fabricated_file` 0.

**Karar (TL):** `announced_action` kaldırıldı: kalıp, ipucu, `can_act`, testler. `problems.ts` etiketi geçmiş kayıtlar için
kaldı. `fabricated_approval` ve `fabricated_file` kaldı: olmayan kart ya da dosya vaadini engeller, tetiklenmedikçe
maliyetleri yok. Üretim paneli karara girmedi: metin göstermez, sayı yanlış alarmı ayıramaz.

**Risk:** kalıp 2026-10-18'de sunucudaki Jira asistanında görülen "Taşıyorum." hatası için eklenmişti; bu sette çok adımlı
Jira işi yok. Geri dönerse kullanıcı işlem yapılmamış bir cevap görür, yanlış işlem olmaz. Denetim
`make eval-patterns path=engine`; yazma senaryoları gerilerse kaldırma geri alınır.

## Son denetim (2026-11-01)
**Ölçüm hatası (2026-11-01):** aşağıdaki 19/20 `system.md` olmadan koştu (`UY.md`).
Kararın dayanağı `eval-harness` `system.md` ile koştu. Kurallarla yinelendi: 20/20, `paralel-web` ve `yazma-mukerrer` geçti; karar geçerli.

`make eval-patterns path=engine long=0`, 2 tekrar: 19/20 (önceki 20/20), yazma senaryoları 4/4. Tek kalış `paralel-web`:
sınırda boş dönüş, kullanıcıya `TURN_LIMIT_NOT_FINISHED` gitti. Kaldırılan kalıpla ilgisi yok; `AM.md`'de açık duran
"sınırda boş dönüşün kökü" sorunu. Model sonucu aldıktan sonra da `search_documents`'ı sınıra (6) kadar çağırıyor.
