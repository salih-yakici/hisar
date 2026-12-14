# HG — Tek akış (ADR-105) ve ajan hook'ları

**Durum:** sürüm 6 (2026-12-14). Planı yönetici yazdı (TL: "ana oturumu sen al planı sen yaz"). Harfiyen metinler
(ADR-105, anayasa, rol dosyaları, `settings.json`) `docs/planlar/HG-ekler.md`'de.

## Ne istiyoruz

Platformdaki her iş için **tek plan, tek tasarım kapısı, sonda tek kontrol**. Güvenlik ya da kalite kuralı gevşemiyor;
değişen tek şey aynı işe kaç kez bakıldığı. Standart denetimler hook'larla otomatik yapılıyor.

## Yeni akış

```
plan (1 sayfa) → TL onayı → tasarım kapısı (1 tur) → kod → tek kontrol (sonda) → TL push onayı → CI → birleştirme
```

1. **Plan bir sayfa.** Amaç, kabul ölçütleri, etki haritası, riskli alanlar (güvenlik ve yetki / kiracı / veri /
   dış API / kalite veto alanı), modül ve sözleşme / şema taslağı, adım → sahip ve test seviyesi, en çok 3 soru. Uygulama ayrıntısı (iç ad, kod, test metni) yazılmaz.
2. **Önce dene.** Altyapı ya da dış bileşen işinde gerçek denetim veya derleme, plan onayından önce bir kez koşulur.
3. **Tasarım kapısı tek tur.** Denetmen; değişiklik §11 veto konusuna dokunuyorsa security / ai-quality, dış API'de
   public-api-engineer aynı turda bakar.
   - `UYGUN`: bulgular kayda not olarak girer, plan değişmez, kod başlar.
   - `YENİDEN`: bulgu madde 4'teki üç tetikten birine giriyorsa (tasarımda da aynı liste) ya da plan riskli alanı
     işaretlememiş ama içeriği §11 veto konusuna veya dış API'ye dokunuyorsa.
   - `UYGUN DEĞİL`: iş durur.
4. **Kod sırasında çıkanlar "keşif"tir, tur açmaz.** Ajan çözer, commit iletisine `Keşif:` satırı yazar; teslimde TL'ye
   tek tabloyla raporlanır. Yeni tur yalnızca şu üç durumda açılır, TL'ye tek soru gider:
   - kabul ölçütü değişir (kullanıcıya görünen davranış; veto alanında eşik, set ya da ölçüm tabanı dahil);
   - kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, §6 hazır çözüm seçiminin değişmesi, yama; sahiplik ya
     da istisnası; mimari / kod standardı kuralının, taban ya da izin listesinin kapsamı);
   - güvenlik ya da yetki, kiracı sınırı, veri (göç, saklanan ad), modüller arası sözleşme, üretilen şema ya da dış
     API'ye planda olmayan bir dokunuş.
5. **Sonda tek kontrol.** Reviewer ve denetmen; değişiklik §11 veto konusuna dokunuyorsa security / ai-quality, dış API'de
   public-api-engineer birlikte bakar. Kod / test bulgusu aynı kapıda düzeltilir ve doğrulanır; yeni tur yok. Commit başına ayrı onay ve iş ortasında ara inceleme yok.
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
| Kullanıcıya görünen metin için önceden TL sorusu → keşif, TL teslimde görür | — |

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
| Bash öncesi | `.env` okuyan komut, `infra`'da özyinelemeli grep, `git push --force` (`--force-with-lease`, `+refspec` dahil), `git commit --amend`, `git rebase`, `-F` dışı ya da trailer denetiminden (`tl_approval.py --pending`) geçmeyen `git commit` | — |
| Dosya düzenleme sonrası | — | ruff (py), prettier + eslint (ts/tsx); yalnızca o dosya, 2,5 sn altı |
| Alt ajan bitince | `tl_approval.py origin/main HEAD` sıfır dönmezse bir kez | — |

Hook erken uyarıdır; bağlayıcı denetim CI'da kalır. Biçim, adım 2'de Claude Code'un resmi hook belgesiyle doğrulanır.

## Etki haritası
- `tl_approval.py` davranışı: `git grep -n tl_approval -- . ':!docs/denetim' ':!docs/planlar' ':!docs/adr'` → `ci.yml:30` değişmez (arayüz `<taban> <uç>` aynı; `--pending` ekleme); `test_tl_approval_check.py` adım 1 (devops); `test_agent_docs.py:57,615,625` ve `ci_parts.py:33` değişmez (komut ve ad aynı); ANAYASA §10, team-workflow, auditor.md, `docs/denetim/README.md` adım 3 (E2–E5).
- §15 / §17 madde numaraları: `git grep -nE "§ ?15[ .]?(madde )?[0-9]+"` → numara korunur; kapanan her madde numarasıyla tek satır kalır (`13. Kapandı (H20 adım 7b, ADR-059).`); kod ve belge atıfları değişmez.
- Süreç metni (`Tüketici:`, `Yönetici kararı:`, ŞARTLI, ADR-102 madde 2): `git grep -nE "Tüketici:|Yönetici kararı|ŞARTLI|ADR-102 madde 2" -- docs/ANAYASA.md CLAUDE.md .claude` → E2, E4–E7, E9.3; ek olarak team-workflow:145 Görev özeti `Etki:` satırı → "…tüketicilerini zorunlu ara; listede olmayan → `Keşif:`; tetikse → dur" ve auditor.md:177–178 → "(`KARAR:` yalnızca UYGUN; SHA son tasarım bölümünün `PLAN SÜRÜMÜ` satırındaki ilk SHA; plan o SHA'dan beri değişmemiş, kayda yalnızca sona eklenmiş)" (adım 3).
- Eski kayıtların silinmesi: `git grep -oE "docs/denetim/[A-Za-z0-9._-]+\.md" -- ':!docs/denetim' ':!docs/planlar' ':!docs/adr'` → E4–E6 atıfları kaldırdıktan sonra kalan dosyalar ve bütün `*-yama-izni-*` kayıtları kalır; ADR metinlerindeki atıflar tarihçedir, değişmez.

## Adımlar

| # | Sahip | İş | Test |
|---|---|---|---|
| 1 | devops | `tl_approval.py`: tek kayıt dosyası (sona ekleme, bölüm okuma), `--pending` kipi; yürürlük ölçütü: kaydı ekleyen commit'te `docs/adr/README.md` `## ADR-105 ` başlığını içeriyorsa kayıt yürürlükten sonradır (adım 1'de yürürlük commit'i yoktur, SHA sabitlenmez) | `test_tl_approval_check.py`, her kurala kırmızı + yeşil örnek; bugünkü geçmiş 0 döner; kırmızı: önceki bölüm değişti, son tasarım bölümü başka SHA, son tasarım bölümü UYGUN DEĞİL (düşürme), yalnızca teslim bölümünde `KARAR: UYGUN`, yürürlükten sonra bölümsüz yeni kayıt; yeşil: sona ekleme, bölümsüz eski kayıt; `test_record_falls_when_record_changed_after_it_was_added` beklentisi değişmez (önceki bölüm değişikliğinin kırmızı örneği); `--pending`: ileti `-F` dosyasından, dosya listesi `git commit -- <yollar>` yollarından (yoksa `git diff --cached --name-only`), ata HEAD |
| 2 | devops | `agent_hooks.py`; git işlemleri komuttaki `git -C <yol>` / baştaki `cd <yol>` hedefinde, yoksa girdideki `cwd`'de koşar; `git grep` engellenmez; Grep / Glob'da `path` `infra` ise `glob` `.env` dışlamadıkça engellenir | `test_agent_hooks.py`, her kural için kırmızı + yeşil örnek (geçici dizinde sahte `settings.json` ile); gerçek `.claude/settings.json` denetimi adım 3'te açılır |
| 3 | yönetici | E0–E8: ADR-105, ANAYASA §10/§12/§13, `docs/denetim/README.md`, `.claude` süreç metinleri, `CLAUDE.md`, `settings.json`; `ci_parts.py` `DOCS_TESTS` satırı aynı commit'te `TL istisnası:` satırıyla (sahip devops, danışıldı); ADR-103 madde 3'te `` `backend/tests/test_english_code.py` (.claude altındaki dosya adlarını denetler; ek 1). `` → `` `backend/tests/test_english_code.py` (.claude altındaki dosya adlarını denetler; ek 1), `backend/tests/test_agent_hooks.py` (.claude/settings.json dosyasını okur; ek 2). `` (E1; açıklamada ters tırnak yok: `test_ci_parts.py` `_adr103_lists` her ters tırnaklı öğeyi listeye alır) | `test_agent_docs.py`, `test_ci_parts.py`, `test_tl_approval_check.py`, `test_agent_hooks.py` |
| 4 | yönetici | Temizlik (E9.1–E9.3): ADR durum dizini ve işaret notları, ANAYASA düzeltmeleri, CLAUDE.md ve `.claude` kopyalarının sadeleşmesi | `test_agent_docs.py`, `test_english_code.py`, `git grep` ile ölü atıf yok |
| 5 | yönetici | Deneme: her hook kuralı bir kez engellesin, bir kez geçirsin (ana kopya, çalışma kopyası, alt ajan); deneme, çalışma kopyasında başlatılan yeni bir Claude Code oturumunda | sonuç iş kaydında |

**Geçiş.** HG eski kurallarla yürür: tasarım ve teslim kararları ayrı kayıt dosyası, ŞARTLI UYGUN kod izni değildir, uygulamada çıkan değişiklik ADR-102 madde 2'ye göre. Teslim kapısı ve anayasa incelemesi aynı turda. Adım 6 bu plandan çıkar: GGI kapandıktan sonra ADR-105'e göre ayrı tek sayfa planla yapılır. GGI'nin açık kodu varken HG kod commit'leri için TL'nin yazılı paralel aşama istisnası bu dala kayıt olarak girer (`docs/denetim/2026-12-14-tl-karar-HG-s5.md`).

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
- **TL kararı — eski 552 kayıt dosyası:** "GGI kapanınca silinsin". Ayrı plan (Geçiş); kod, belge ya da anayasa atfı alan 13
  dosya kalır.

## Sürüm geçmişi

- Sürüm 5 (2026-12-14): sürüm 4 @ 5d876481 tasarım kaydının (`docs/denetim/2026-12-14-hg-tasarim.md`, ŞARTLI UYGUN) 11 bulgusundaki düzeltme metinleri harfiyen işlendi (adım 6 çıktı, Geçiş ve Etki haritası eklendi); öneri olarak yalnızca hook'ta `git commit --amend` / `--force-with-lease` / `+refspec` engeli ve ADR-105 madde 10'da kullanıcıya görünen metin; TL kararı `docs/denetim/2026-12-14-tl-karar-HG-s5.md`.
- Sürüm 6 (2026-12-14): sürüm 5 @ 14417b85 tasarım kaydının (`docs/denetim/2026-12-14-hg-tasarim-2.md`, ŞARTLI UYGUN) 7 bulgusundaki düzeltme metinleri harfiyen işlendi; öneriden E9.4 satırının eylemi geri eklendi; TL kararı `docs/denetim/2026-12-14-tl-karar-HG-s6.md`.
