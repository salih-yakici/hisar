# HG — Tek akış (ADR-105) ve ajan hook'ları

**Durum:** sürüm 4 (2026-12-14). Planı yönetici yazdı (TL: "ana oturumu sen al planı sen yaz"). Harfiyen metinler
(ADR-105, anayasa, rol dosyaları, `settings.json`) `docs/planlar/HG-ekler.md`'de.

## Ne istiyoruz

Platformdaki her iş için **tek plan, tek tasarım kapısı, sonda tek kontrol**. Güvenlik ya da kalite kuralı gevşemiyor;
değişen tek şey aynı işe kaç kez bakıldığı. Standart denetimler hook'larla otomatik yapılıyor.

## Yeni akış

```
plan (1 sayfa) → TL onayı → tasarım kapısı (1 tur) → kod → tek kontrol (sonda) → TL push onayı → CI → birleştirme
```

1. **Plan bir sayfa.** Amaç, kabul ölçütleri, etki haritası, riskli alanlar (güvenlik / kiracı / veri / dış API),
   adım → sahip, en çok 3 soru. Uygulama ayrıntısı (iç ad, kod, test metni) yazılmaz.
2. **Önce dene.** Altyapı ya da dış bileşen işinde gerçek denetim veya derleme, plan onayından önce bir kez koşulur.
3. **Tasarım kapısı tek tur.** Denetmen ve gerekiyorsa security / public-api-engineer / ai-quality aynı turda bakar.
   - `UYGUN`: bulgular kayda not olarak girer, plan değişmez, kod başlar.
   - `YENİDEN`: yalnızca kabul ölçütü ya da kapsam değişiyorsa.
   - `UYGUN DEĞİL`: iş durur.
4. **Kod sırasında çıkanlar "keşif"tir, tur açmaz.** Ajan çözer, commit iletisine `Keşif:` satırı yazar; teslimde TL'ye
   tek tabloyla raporlanır. Yeni tur yalnızca şu üç durumda açılır, TL'ye tek soru gider:
   - kabul ölçütü değişir;
   - kapsam genişler (yeni iş, yeni teknoloji, yama);
   - güvenlik, kiracı, veri ya da dış API'ye planda olmayan bir dokunuş.
5. **Sonda tek kontrol.** Reviewer, denetmen ve gerekiyorsa security birlikte bakar. Kod / test bulgusu aynı kapıda
   düzeltilir ve doğrulanır; yeni tur yok. Commit başına ayrı onay ve iş ortasında ara inceleme yok.
6. **İş başına tek kayıt dosyası.** Kararlar sona eklenir, eski bölüm değişmez (değişirse CI kararı düşürür).

## Ne kalkıyor, ne kalıyor

| Kalkıyor ya da sadeleşiyor (bugün tekrar kontrole sokanlar) | Aynen kalıyor (güvence) |
|---|---|
| Tasarımda ŞARTLI UYGUN → yeni plan sürümü → yeni tur | Bir satır dahil kapısız kod yok |
| 12 kalemlik (C) listesi → 3 tetik | `TL onayı:` ve `Denetim:` satırları, CI |
| Plana harfiyen ayrıntı yazmak | Plan değişirse karar düşer |
| `yonetici-karar` / `tl-karar` dosyaları, `Yönetici kararı:` / `Tüketici:` satırları → `Keşif:` | §7 değişmezleri, kiracı izolasyonu, §8 yığın |
| Her karar için ayrı kayıt dosyası → iş başına tek dosya | security / ai-quality vetosu, public-api-engineer onayı |
| Commit başına veto onayı, ara inceleme → tasarımda ve sonda | Etki haritası, test zayıflatma yasağı |
| Teslimde şart → yeniden teslim turu → aynı kapıda kapanış | UYGUN DEĞİL'de iş durur, TL karar verir |
| İki tur hedefi, üçüncü tur sorusu | Acil durum yolu, düzenli denetim, anayasa incelemesi |

Kaldırılan kuralların metni ANAYASA §10 / §12 / §13'ten ve `.claude` rol dosyalarından aynı commit'te silinir. ADR-093,
ADR-101, ADR-102 metinleri tarihçe olduğu için silinmez; "ADR-105 ile değişti" notu alır. Tam liste ve harfiyen
metinler ekte (E0–E7).

## Kural ve ADR temizliği (TL: "Tüm ADR, anayasa, CLAUDE.md ve agentları bir kontrol edelim")

Denetmen üç kolda tam düzenli denetim yaptı (ayrıntı ve kanıt: ek E9). Özet:

| Alan | Bulunan | Yapılacak |
|---|---|---|
| ADR'ler (104) | 54 geçerli, 38 sonradan değişmiş ama çoğunda işaret yok, 1 atıl, 9 süreç | ADR dosyasının başına **durum dizini**; değişen her ADR'ye tek satır "Değişti → ADR-x" notu. Karar metni değişmez. |
| ANAYASA | 4 satır gerçekle tutmuyor, ~10 atıl ifade, 3 çelişki, §15'te 29 kapanmış madde, 2 geçiş kodu yazılmamış | düzeltme listesi E9.2; §15 ve §17 kısalır (~ −105 satır) |
| CLAUDE.md, `.claude` | guard modülü 4 yerde eksik (kopya kayması), kurulu olmayan skill atfı, 5 kopya kural öbeği, ADR-105 dışında kalmış 8 süreç satırı | kopyalar tek yere iner, atıf kalır (~ −150 satır); E9.3 |
| Kod | eski kalıntılar (ör. kullanılmayan tablo, eski hata kodu eşanlamlısı) | bu planda değil; sahiplerine ayrı plan (E9.4) |

Toplam yaklaşık 330 satır kısalır; hiçbir kural gevşemez.

## Hook'lar (TL: "Kritikleri engellesin")

Betik `.github/scripts/agent_hooks.py` (yalnızca standart kütüphane), ayar `.claude/settings.json` (projede paylaşılır).

| Ne zaman | Engeller | Yalnızca bildirir |
|---|---|---|
| Dosya okuma / düzenleme öncesi | `.env` ve `.env.*` (`*.example` hariç) | — |
| Bash öncesi | `.env` okuyan komut, `infra`'da özyinelemeli grep, `git push --force`, `git rebase`, trailer denetiminden (`tl_approval.py --pending`) geçmeyen `git commit` | — |
| Dosya düzenleme sonrası | — | ruff (py), prettier + eslint (ts/tsx); yalnızca o dosya, 2,5 sn altı |
| Alt ajan bitince | `tl_approval.py origin/main HEAD` sıfır dönmezse bir kez | — |

Hook erken uyarıdır; bağlayıcı denetim CI'da kalır. Biçim, adım 2'de Claude Code'un resmi hook belgesiyle doğrulanır.

## Adımlar

| # | Sahip | İş | Test |
|---|---|---|---|
| 1 | devops | `tl_approval.py`: tek kayıt dosyası (sona ekleme, bölüm okuma), `--pending` kipi | `test_tl_approval_check.py`, her kurala kırmızı + yeşil örnek; bugünkü geçmiş 0 döner |
| 2 | devops | `agent_hooks.py` | `test_agent_hooks.py`, her kural için kırmızı + yeşil örnek |
| 3 | yönetici | ADR-105, ANAYASA §10/§12/§13, `docs/denetim/README.md`, `.claude` süreç metinleri, `CLAUDE.md`, `settings.json`, `ci_parts.py` belge testi listesi (E0–E8) | `test_agent_docs.py`, `test_ci_parts.py`, `test_tl_approval_check.py` |
| 4 | yönetici | Temizlik (E9.1–E9.3): ADR durum dizini ve işaret notları, ANAYASA düzeltmeleri, CLAUDE.md ve `.claude` kopyalarının sadeleşmesi | `test_agent_docs.py`, `test_english_code.py`, `git grep` ile ölü atıf yok |
| 5 | yönetici | Deneme: her hook kuralı bir kez engellesin, bir kez geçirsin (ana kopya, çalışma kopyası, alt ajan) | sonuç iş kaydında |
| 6 | yönetici | GGI kapandıktan sonra eski kayıtların silinmesi (atıf alanlar kalır) | `tl_approval.py origin/main HEAD` 0, `test_agent_docs.py` |

Sonra tek kontrol (reviewer + denetmen; anayasa değişikliği olduğu için denetmen anayasa incelemesi de yapar), TL push
onayı. ADR-105 yürürlüğe girince bekleyen GGI yeni kurallarla kapatılır.

## Kabul ölçütleri

- ADR durum dizini 104 ADR'nin hepsini kapsıyor; değişen ADR'lerde işaret notu var; E9.2–E9.3 listesi kapandı.
- ADR-105 main'de; tablodaki "kalkıyor" kuralları anayasa ve rol dosyalarında yok, "kalıyor" kuralları değişmemiş.
- Dört hook kuralı denemede engelliyor / bildiriyor; CI değişmeden yeşil.
- Sonraki 3 işte: tasarım turu 1, iş başına kayıt dosyası 1, TL'ye giden soru iş başına en çok 3.

## Riskler

- Ara kontroller kalktığı için bir hata sona kadar görünmeyebilir → tek kontrol ve CI yakalar; push sonrası çıkan bir
  hata olursa ilgili kontrol ADR ekiyle geri gelir.
- Hook yanlışlıkla işi engellerse → kural TL onaylı `settings.json` commit'iyle kapatılır, CI kalır.

## Kararlar

- **Yönetici kararı:** `Keşif:` satırı commit iletisine yazılır; yönetici teslimde iş kaydına tek tabloyla toplar
  (iki ajan aynı dosyaya yazmaz).
- **TL kararı — eski 552 kayıt dosyası:** "GGI kapanınca silinsin". Adım 6; kod, belge ya da anayasa atfı alan 13
  dosya kalır.
