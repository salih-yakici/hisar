# HG — Tek akış: tek plan, tek tasarım turu, tek kontrol (ADR-105) ve ajan hook'ları

**Durum: sürüm 2 (2026-12-14), TL geri bildirimiyle baştan yazıldı; TL onayı ve denetmen tasarım kapısı bekliyor.**
Harfiyen metinler `docs/planlar/HG-ekler.md`'de. Sürüm geçmişi sonda.

## Sayfa 1 — TL için

1. **TL isteği (aynen):** "Bu ADR son geliştirmeden bağımsız tüm platfromu kapsamalı hook tarafı okey . Aamcımız tek plan, tek kontrol ve hızlı geliştirme tabi gevşeme olmadan ama dürekli planla bulgu bul iptal et vs, bu plan buna uygun mu emin değilim, geöişteki maddelerden örneklendirmeni anlayamadım. Daha net olmalı ve geçmişte bizi tekrar tekrar kontrole sokan bu karar dosyaları varsa silmek lazım."
2. **Amaç:** Platformdaki her iş aynı akıştan geçer: tek sayfa plan → TL onayı → tasarım kapısı (tek tur) → kod → sonda tek kontrol → TL push onayı → CI. Hook'lar sürüm 1'deki gibi (onaylı).
3. **Neden:** 35 süreç kuralı tarandı. 22'si küçük bir bulguyu yeni plan sürümüne, yeni tura, ara incelemeye ya da yeni kayıt dosyasına çeviriyor. Bunların 7'si silinir, 15'i sadeleşir. Güvence veren 13 kural aynen kalır.
4. **Yeni tur yalnızca üç durumda açılır:** kabul ölçütü değişirse, kapsam genişlerse ya da güvenlik, kiracı, veri veya dış API'ye yeni bir dokunuş olursa. Bu durumlarda size tek soru gelir.
5. **Gerisi keşiftir:** yeni sürüm bulgusu, betik hatası, kayıt yeri gibi konuları ajan çözer, bir satır yazar, teslimde size tek tabloyla raporlanır. Plan iptal olmaz.
6. **Gevşeme yok:** değişmez kurallar, güvenlik vetosu, kiracı izolasyonu, yığın tablosu, CI ve "bir satır dahil kapı" olduğu gibi kalır. Değişen yalnızca aynı işe kaç kez bakıldığı.
7. **Kapsam dışı:** hafif / tam yol ayrımı (tek akışta gerekmiyor, kaldırıldı); sahipliğin hook'la zorlanması.
8. **K1 — Eski kayıt dosyaları (552 dosya) silinsin mi?** Öneri (a): yerinde kalsın, salt arşiv olarak dursun, kural doğurmasın. Alternatif (b): silinsin. İki durumda da CI bozulmaz; (b)'de kaybedilen yalnızca dosyaya doğrudan erişim olur, içerik git geçmişinde durur. Silme ancak sizin açık onayınızla yapılır.
9. **K2 — Keşif satırı nereye yazılsın?** Öneri: commit iletisine `Keşif:` satırı; yönetici bunları teslimde iş kaydına tek tabloyla toplar. Böylece iki ajan aynı dosyaya yazmaz. Alternatif: her ajan iş kaydına satırı doğrudan ekler.
10. **Kabul ölçütü:** ADR-105 yürürlüğe girer. SİLİNİR / DEĞİŞİR kuralların metni anayasadan ve rol dosyalarından kalkar. Altı hook kuralının her biri bir engel, bir geçiş örneği verir. Sonraki üç işte tasarım turu 1 ve iş başına kayıt dosyası 1 olur.
11. **Adım → sahip:** 1 kapı betiği (tek kayıt) → devops · 2 hook betiği → devops · 3a ADR, anayasa ve rol dosyaları → yönetici (TL commit'i) · 3b CI belge testi listesi → devops · 4 hook denemesi → yönetici · 5 eski kayıtları silme (yalnızca K1 = b ise) → yönetici.
12. **Risk:** Ara kontroller kalktığı için bir hata teslime kadar görünmeyebilir. Bunu tek kontrol ve CI yakalar. Hata push'tan sonra çıkarsa ilgili kontrol ADR ekiyle geri gelir.

## Teknik ek

### Bugün (ölçüldü, `3e66e69b`)

- `docs/denetim/`: 552 dosya, 4,1 MB. Bunların 215'i tasarım, 86'sı teslim, 60'ı `tl-karar`, 53'ü `yonetici-karar`
  kaydı. ADR-102'den sonraki 18 işin 9'u iki tasarım turunu aştı. Son 8 işte iş başına medyan 19 kayıt dosyası ve
  1,0 kayıt+plan / kod commit oranı var.
- `tl_approval.py` (`.github/scripts/`, 144 satır):
  - `main(base, head)` yalnızca `base..head` aralığını denetler. CI'da bu aralık PR tabanı..uç ya da `event.before..sha`
    (`ci.yml:30–33`).
  - Kaydı `git show <commit>:<yol>` ile o commit'in kendi ağacından okur. `git log <commit> -- <yol>` ile o commit'e
    kadar değişip değişmediğine bakar (`:84–88`).
  - Bu yüzden eski kayıtları sonradan silmek, geçmiş commit'lerin denetimini bozmaz.
  - Bozulacak olan, silmeden sonra silinmiş kayda atıf veren yeni kod commit'idir. Bugün açık olan dal `claude/ggi`,
    main'den 45 commit ileride ve kayıtları kendi ağacında taşıyor.
- Canlı atıflar (tarihçe dışı, `git grep -n "docs/denetim/20"`):
  - `.claude`'da 4 atıf: `auditor.md:167`, `planner.md:78,100`, `team-workflow:163`. `test_agent_docs.py::test_paths_exist`
    bunları denetler; E5, E6 ve E4 bu atıfları kaldırır.
  - ANAYASA §15'te 3 atıf (`:1123,1133,1134`: iki yama izni, bir TL kararı).
  - `docs/03` (2), `docs/10` (1) ve 6 kod yorumunda atıf var: `chat_service.py:66`, `pyproject.toml:74`, iki db testi,
    `models.toml:229`, `test_chat_service.py:189`.
  - `docs/adr/README.md`'de 65 satır atıf var.
- "Harfiyen plan" ve "teslimden önce sunucu doğrulaması" için yazılı kural yok
  (`git grep -n "harfiyen\|teslimden önce\|sunucuda doğrula" -- docs/ANAYASA.md .claude`). İkisi de uygulamada (C)
  listesinden ("planın sabitlediği ad ve yol") ve geç koşulan doğrulamadan doğuyor.
- Hook süreleri (sürüm 1 ölçümü): ruff tek dosya 0,02–0,13 sn, prettier 0,7 sn, eslint 1,6–2,4 sn, `tl_approval.py`
  0,07–2,15 sn. `tsc -b` 16 sn sürdüğü için hook'a girmez.

### Yeni akış (ADR-105, metin E0)

| Adım | Kim | Ne |
|---|---|---|
| Plan | planner | Tek sayfa: amaç, kabul ölçütleri, etki haritası, riskli alanlar, adım → sahip, ≤ 3 soru. Altyapı ya da dış bileşen işinde ön doğrulama çıktısı. Uygulama ayrıntısı yok. |
| TL onayı | TL | `TL onayı:` satırlı plan commit'i |
| Tasarım kapısı | denetmen; riskli alanda security, dış API'de public-api-engineer, veto alanında ai-quality (aynı tur) | Tek tur. `UYGUN`: bulgular `TESLİM NOTLARI` olarak kayda girer, plan dosyası değişmez. `YENİDEN`: yalnızca kabul ölçütü ya da kapsam değişirse. `UYGUN DEĞİL`: iş durur. |
| Kod | sahip ajan | Keşif `Keşif:` satırıyla yazılır, tur açmaz. Üç tetikte durulur, TL'ye tek soru gider. |
| Tek kontrol | reviewer + denetmen + (security / ai-quality / public-api-engineer) | Hepsi birlikte bakar. Kod ya da test bulgusu aynı kapıda kapanır (`ŞARTLI UYGUN` → kapanış `UYGUN`). |
| Push | TL → CI → birleştirme | yalnızca `UYGUN` tek kontrolle |

**Tasarımda bulguların "plana işlenmesi":** bulgular plan dosyasına değil kayda not olarak yazılır. Plan dosyası
değişseydi plan SHA'sı da değişir, CI kararı düşürür ve yeni tur doğardı. Plan ve notlar birlikte işin tanımıdır.

### Yürürlükten kalkan ve değişen kurallar

Yerler `3e66e69b` içindir. `AN` = `docs/ANAYASA.md`, `ADR` = `docs/adr/README.md`, `TW` = `team-workflow/SKILL.md`,
`AU` / `PL` = `auditor.md` / `planner.md`. Yeni metinler `HG-ekler.md`'dedir.

| # | Kural | Yer | Ne yapıyor | Yeni akışta |
|---|---|---|---|---|
| 1 | İki tur hedefi; üçüncü turda "böl / daralt / devam" | AN:721–722; ADR:5323–5325; TW:85 | Turları sayar, ek TL sorusu doğurur | **SİLİNİR**: tasarım tek tur |
| 2 | Tasarımda ŞARTLI UYGUN: şart → yeni sürüm → TL → yeniden denetim | AN:731–733, 866; AU:163–164; PL:135–136; frontend-engineer:27; CLAUDE.md:32 | Her şart yeni sürüm ve yeni tur doğurur | **DEĞİŞİR**: UYGUN (notlu) / YENİDEN (kabul ya da kapsam) / UYGUN DEĞİL (E2, E5) |
| 3 | Teslim notunun "tek yol bırakır" ölçütü | AN:734–735; ADR:5311; AU:159–162 | Çok yollu küçük bulguyu ŞARTLI'ya iter | **SİLİNİR**: kabul ölçütünü ya da kapsamı değiştirmeyen her bulgu not olur |
| 4 | (C) listesi: 12 kalem yeni sürüm ve kapı açar | AN:739–745; ADR:5294–5305; TW:118–126 | Plana değen hemen her konu yeni tur açar | **DEĞİŞİR**: üç tetik (E2 `:739–746`) |
| 5 | "Planın sabitlediği ad ve yol" (C) | ADR:5305; TW:126 | Plan ayrıntı yazdıkça tur sayısı artar | **SİLİNİR**: plan ayrıntı yazmaz |
| 6 | Ayrıntılı plan: sınırsız sayfa 1, sözleşme taslağı, dosya listesi | AN:684–687; ADR:5270–5273; PL:53–72 | Uygulamadaki her fark plan değişikliği olur | **DEĞİŞİR**: tek sayfa; harfiyen metin yalnızca ek dosyada (E6) |
| 7 | (A) yönetici kararı: ayrı dosya ve `Yönetici kararı:` satırı | AN:704–713; ADR:4998–5015, 5282–5288; TW:104–115, 193–195; denetim/README:23–26 | Her uygulama seçimi için bir dosya açılır | **SİLİNİR**: yerine `Keşif:` |
| 8 | (B) TL'ye tek soru ve `tl-karar` dosyası | ADR:5289–5293; TW:116–117; denetim/README:21–22 | Küçük bir konu TL sorusu ve dosya doğurur | **SİLİNİR**: tetik değilse keşif olur; TL kararı iş kaydında bölümdür |
| 9 | `Tüketici:` satırı | ADR:5283; TW:111, 195; review-format:98; AU:100, 139 | Ayrı bir satır türü | **DEĞİŞİR**: yerine `Keşif:` |
| 10 | Listede olmayan tüketici plan dışıdır, iş durur | AN:763–764; ADR:5200; TW:98–99 | Eksik tüketici yeni tur açar | **DEĞİŞİR**: keşif olur; riskli alana değiyorsa tetiktir |
| 11 | Kayıt eklendikten sonra değişmez; ŞARTLI sonrası yeni dosya açılır | AN:784–785; denetim/README:10–11; `tl_approval.py:87–88` | Her karar yeni dosya demek | **DEĞİŞİR**: tek dosya, yalnızca sona ekleme (adım 1) |
| 12 | Kararlar ayrı dosyalarda, ad `<aşama>-<tasarim\|teslim>[-n]` | AN:793–796; denetim/README:6 | Dosya sayısı tur sayısıyla büyür | **DEĞİŞİR**: iş başına tek dosya (E3) |
| 13 | Teslim ŞARTLI ise yeni adımlar, yeniden teslim ve yeni kayıt dosyası | AN:727–728 | İkinci teslim turu açar | **DEĞİŞİR**: bulgu aynı kapıda kapanır |
| 14 | Sahipler arası zincirde ara inceleme | ADR:5017–5021; TW:90–91 | İş ortasında ek inceleme turu açar | **SİLİNİR** |
| 15 | Veto ve dış sözleşme onayı commit başına | ADR:5022–5023, 5286; TW:91–92, 114; PL:93–94 | Her commit için ayrı çağrı gerekir | **DEĞİŞİR**: tasarımda ve teslimde birlikte bakılır; veto hakkı aynı kalır |
| 16 | Durum satırında sürüm zinciri, sürüm başına şart tablosu | PL:75–80, 126, 135–136 | Plan bir sürüm defterine döner | **SİLİNİR** |
| 17 | Her (C) değişikliğinde sürüm geçmişi | PL:72 | — | **DEĞİŞİR**: yalnızca YENİDEN ve tetikte |
| 18 | Denetmenin kendi hatası yeni kayıt dosyası açar | AN:887–889 | — | **DEĞİŞİR**: aynı kayıtta yeni bölüm |
| 19 | Bitti tanımında (B) kayıtları ve `Tüketici:` | AN:895–899 | — | **DEĞİŞİR** (E2) |
| 20 | Teslimde (A) / (B) kaydı ve `Yönetici kararı:` denetimi | AU:99–100, 128–130 | — | **DEĞİŞİR**: keşfin tetik dışında olup olmadığına bakılır |
| 21 | TL istisnası için ayrı `tl-karar` dosyası | ADR:5031–5037; TW:190–192 | — | **DEĞİŞİR**: iş kaydında bölüm; `TL istisnası:` satırı kalır |
| 22 | Geç doğrulama (yazılı kural yok) | AN:805–807 | Teslimde ya da sunucuda çıkan bulgu yeni tur açar | **DEĞİŞİR**: altyapı ve dış bileşen işinde doğrulama plan onayından önce yapılır (E2) |
| 23 | Bir satır dahil kapı; `TL onayı:` ve `Denetim:` satırları; CI | AN:678–680, 716–717, 776–783 | Temel güvence | **KALIR** |
| 24 | Plan değişirse karar düşer | AN:718–719; `tl_approval.py:105–106` | Makine güvencesi | **KALIR**: plan yalnızca tetikte değişir |
| 25 | UYGUN DEĞİL olursa iş durur, TL karar verir | AN:737–738 | Durdurma yetkisi | **KALIR** |
| 26 | Aynı anda tek aşama kodu | AN:725–726 | Tur doğurmaz | **KALIR** |
| 27 | Etki haritası, eşiği ve HEAD'de yeniden ölçüm | AN:747–762 | Kırığı planda görünür kılar | **KALIR** |
| 28 | Test zayıflatma ve kabul gevşetme yasağı | ADR:5306–5308 | Gevşemeyi önler | **KALIR**: keşif kuralına taşınır |
| 29 | TL isteğini aşan öneri ayrı soru olur | AN:745–746 | Kapsam kaymasını önler | **KALIR** |
| 30 | Anayasa ve rol dosyası değişikliği incelemesi | AN:790–792, 868 | Kural değişikliğine bakar | **KALIR** |
| 31 | Düzenli denetim | AN:869 | İşe tur açmaz | **KALIR** |
| 32 | Ölçüm sonda, sunucuda, TL koşar | ai-quality:38; PL:46–47 | Kabul ölçümüdür | **KALIR**: sonucu keşif ya da tetiktir |
| 33 | Rol genişleten satırda `Güvenlik danışması:` | ADR:5024–5030 | Yetki sınırını korur | **KALIR** |
| 34 | Acil durum yolu | AN:769–775 | Üretim kesintisi içindir | **KALIR** |
| 35 | security / ai-quality vetosu, public-api-engineer onayı | AN:827, 834, 836 | Hak | **KALIR** (zamanı satır 15'te) |

### Eski kayıtlar (K1)

| | (a) Arşiv (öneri) | (b) Silme |
|---|---|---|
| CI ve `tl_approval.py` | Etkilenmez | Geçmiş commit'ler etkilenmez (her commit kendi ağacından okunur). Silme, `claude/ggi` main'e girdikten ya da kapandıktan sonra yapılır; yoksa o dalın sonraki kod commit'i "kayıt bu commit'te yok" hatası verir. |
| Testler | Etkilenmez | `test_paths_exist` yalnızca `.claude`'u tarar; oradaki 4 atıf adım 3a'da kalkar. |
| Kaybedilen | Yok | Ağaçta arama ve doğrudan okuma kaybolur (`git show <sha>^:<yol>` ile okunur). ADR'deki 65 atıf satırının çoğu geçmişe işaret eder. ANAYASA §15, kod yorumları ve alan belgelerinin (`docs/03`, `docs/10`, `docs/20`) atıf verdiği 13 dosya tutulur; böylece başka sahibin dosyasına dokunulmaz. |
| Adım | E3'teki arşiv maddesi | Adım 5: yalnızca `docs/denetim/` silinir (TL commit'i, `Denetim:` gerekmez); E3'teki (b) cümlesi girer. |

### Hook'lar (sürüm 1'den, onaylı; kısaltılmış)

Betik `.github/scripts/agent_hooks.py` yalnızca standart kütüphaneyle yazılır. Girdi stdin JSON'dur. Engellemede çıkış
kodu 2 olur ve neden stderr'e yazılır. Depo kökü girdideki `cwd`'den bulunur; çalışma kopyası kendi dosyasını denetler.
`.claude/settings.json` metni E8'dedir.

| Kip | Olay | Ne yapar |
|---|---|---|
| `pre-file` | PreToolUse `Read\|Grep\|Glob\|Edit\|Write` | `.env` / `.env.*` yolunu engeller (`*.example` hariç) |
| `pre-bash` | PreToolUse `Bash` | Engeller: `.env` okuyan komut, `infra` üzerinde özyinelemeli grep (`git grep` önerir), `git push --force` ve türevleri, `git rebase`, `-F`'siz `git commit`. `-F` varsa `tl_approval.py --pending <ileti> <yollar>` koşar, sorun varsa engeller. |
| `post-edit` | PostToolUse `Edit\|Write\|MultiEdit` | Düzenlenen dosyada CI'daki komutun tek dosya biçimi çalışır: ruff (backend, evals / infra, voice-agent, watermark), prettier ve eslint (frontend). Ortam yoksa atlar, kurulum yapmaz, dosyaya yazmaz. |
| `subagent-stop` | SubagentStop | `tl_approval.py origin/main HEAD` sıfır dönmezse durmayı bir kez engeller (`stop_hook_active` doğruysa engellemez) |

`tl_approval.py` değişiklikleri (adım 1):
- Kayıt `^## ` bölümlerine ayrılır. Karar, PLAN SÜRÜMÜ ilk SHA'sı atıftakiyle aynı olan son "Tasarım kapısı"
  bölümünden okunur. Bölümsüz eski dosya tek bölümdür.
- Kayıt yalnızca sona eklenebilir (her sonraki sürüm bir öncekinin önekidir); önceki içerik değişirse karar düşer.
- Yeni `--pending <ileti> [yol …]` kipi var olan `problem()` fonksiyonunu çağırır. `YENİDEN` kararı reddedilir;
  bugünkü `DECISION` düzenli ifadesi bunu zaten eşleştirmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Ajan araç çağrısında otomatik denetim | Claude Code hooks; git `commit-msg` kancası; pre-commit çerçevesi | Claude Code hooks: ekibin aracı (ADR-098), yeni teknoloji değil. Git kancası ADR-093'te reddedildi. pre-commit yığında yok (§8). Hook biçimi bu oturumda birincil belgeyle doğrulanamadı; devops adım 2'de belgeyle karşılaştırır, biçim farkı keşiftir. |
| Commit öncesi trailer denetimi | `tl_approval.py::problem`; hook içinde yeni ayrıştırıcı | Kendi kodumuz (§6 madde 0): `--pending` kipi eklenir, ikinci kopya yazılmaz. |
| Tek kayıt dosyası | Dosya başına karar; tek dosya ve yalnızca sona ekleme | Tek dosya (TL: "Evet, tek dosya"). Önceki bölüm değişirse karar düşer, yani denetim gücü aynı kalır. |

### Etki haritası (§10)

| Ad | Değişiklik | Tüketiciler (`git grep -n "<ad>" -- ':!docs/denetim' ':!docs/planlar'`) | Güncelleyen |
|---|---|---|---|
| `tl_approval.py::_one_record` | Davranış: yalnızca sona ekleme, bölüm okuma | `ci.yml:30` (çağrı biçimi aynı, değişmez), `test_tl_approval_check.py`, `test_agent_docs.py:57` (araç adı aynı), `.claude` / ANAYASA / denetim README metni | test: devops adım 1; metin: yönetici adım 3a |
| `tl_approval.py` CLI `--pending` | Ekleme | yok (yalnızca ekleme) | — |
| `ci_parts.py::DOCS_TESTS` | Ekleme: `test_agent_hooks.py` | `test_ci_parts.py` (ADR-103 metniyle eşitlik) | ADR-103 ek 2 (3a) ardından `DOCS_TESTS` (3b) |
| Kayıt adı ve türleri | Davranış: tek dosya, `yonetici-karar` / `tl-karar` kalkar | `RECORD_PATH` adı zorlamaz, değişmez; E3–E7'deki metinler | yönetici adım 3a |
| `.claude` içindeki 4 kayıt atfı | Silinir | `test_agent_docs.py::test_paths_exist` | 3a (E4–E6) |

### Adımlar (adım başı commit)

| Adım | Sahip | Dosyalar | Test (§9) |
|---|---|---|---|
| 1 | devops | `.github/scripts/tl_approval.py` | `backend/tests/test_tl_approval_check.py`: her kurala bir kırmızı, bir yeşil örnek; `tl_approval.py origin/main HEAD` bugünkü geçmişte 0 döner |
| 2 | devops | `.github/scripts/agent_hooks.py` (yeni) | `backend/tests/test_agent_hooks.py` (yeni): her kip için kırmızı ve yeşil örnek; `settings.json` fikstürde |
| 3a | yönetici (TL commit'i; anayasa incelemesi denetmende) | ADR-105 ve işaretler, ADR-103 ek 2 (E0, E1); ANAYASA (E2); `docs/denetim/README.md` (E3); `.claude` ve `CLAUDE.md` (E4–E7); `.claude/settings.json` (E8) | `uv run pytest -q tests/test_agent_docs.py tests/test_tl_approval_check.py tests/test_english_code.py` (`test_ci_parts.py` 3b'de yeşile döner) |
| 3b | devops | `.github/scripts/ci_parts.py` › `DOCS_TESTS`; `test_agent_hooks.py` gerçek `settings.json`'u okur | `tests/test_ci_parts.py`, `tests/test_agent_hooks.py` |
| 4 | yönetici | Deneme oturumu (commit yok): altı kural, ana kopya ve çalışma kopyası, alt ajan | sonuç iş kaydında |
| 5 | yönetici (yalnızca K1 = b) | `docs/denetim/` eski dosyaları (tutulacaklar hariç), `claude/ggi` kapandıktan sonra | `tl_approval.py origin/main HEAD` 0, `test_agent_docs.py` |

Sıra: `settings.json` adım 2'den önce girmez. 3a ile 3b arasındaki tek yerel commit'te `test_ci_parts.py` kırmızıdır;
push ikisini birlikte taşır. Tek kayıt dosyası adım 1'den sonra kullanılır; HG'nin kendi kaydı da bu dosyada açılır.

### Anayasa / ADR etkisi

ADR-105 yeni. ANAYASA'da §10, §12 ve §13 değişir. ADR-093, ADR-098 ek 5, ADR-101 ve ADR-102'ye işaret notları eklenir;
ADR metinleri tarihçe olduğu için silinmez. ADR-103'e ek 2 gelir. `.claude` ve `CLAUDE.md` anayasa değişikliği gibi
işlem görür. §7, §8 ve §11 (roller, veto) değişmez.

### Doğrulama

Adım 1–3: `backend-gates`'teki ruff ve hedefli pytest koşulur; ardından `python3 .github/scripts/tl_approval.py
origin/main HEAD` tek başına koşulur ve çıkış kodu okunur. Adım 4'te altı kuralın her biri bir kırmızı, bir yeşil
örnek verir. Ardından tek kontrol yapılır (reviewer + denetmen). E2E yok.

### İzleme

| TL isteği | Madde |
|---|---|
| "tüm platfromu kapsamalı" | ADR-105 madde 1, 9 (E0); yeni akış tablosu |
| "tek plan, tek kontrol ve hızlı geliştirme" | ADR-105 madde 2, 4, 6; E2 sıra bloğu |
| "gevşeme olmadan" | ADR-105 madde 5 (yasaklar), 9; kural tablosu satır 23–35 |
| "dürekli planla bulgu bul iptal et" | ADR-105 madde 4, 5 (keşif, üç tetik); tablo satır 1–5, 13 |
| "örneklendirmeni anlayamadım" / "Daha net" | ADR gerekçesinde iş adı yok; sayfa 1 ≤ 15 satır; harfiyen metin ekte |
| "karar dosyaları varsa silmek lazım" | Kural tablosu (7 SİLİNİR, 15 DEĞİŞİR), ADR-105 madde 10, adım 3a; eski kayıtlar K1, adım 5 |
| "hook tarafı okey" | Hook bölümü, E8, adım 2, 4 |
| "Evet, tek dosya" / "Kritikleri engellesin" | ADR-105 madde 7, 8; adım 1, 2 |

### Sürüm geçmişi

- Sürüm 1 (2026-12-14, `47dff7ad`): risk kademesi, niyet planı, tek kayıt, hook'lar.
- Sürüm 2 (2026-12-14): TL geri bildirimiyle baştan yazıldı. Tek akış, kural taraması, eski kayıtlar sorusu.
  Kademe kaldırıldı. Harfiyen metinler `HG-ekler.md`'ye taşındı.
