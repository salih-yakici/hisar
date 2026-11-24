PLAN SÜRÜMÜ: `9f901cfb846dccfe9e243018a226fb3794579761` — `docs/planlar/EN2.md` (sürüm 3); incelenen anayasa commit'leri `6b2b84e1415fbba1629a27e91b23f28603a508e3` (EN2 adım 7a) ve `50f9b01fdd9edefb8a3938e3f81d733616d551a3` (7a düzeltmesi, 1. tur şartları)
KARAR: UYGUN
ÖZET: 1. turun iki şartı (`docs/denetim/2026-11-24-en2-7a-anayasa-incelemesi.md`) `50f9b01f` ile karşılandı. Düzeltme yalnızca istenen satırlara dokunuyor ve yeni bir çelişki, muafiyet ya da kapı daralması getirmiyor. ADR-094 ek 8, ANAYASA §4.1, §4.2 ve §15.32 artık plan ve anayasa ile tutarlı. Adım 5 başlayabilir (plan adım 7a "Yürürlük", tasarım kaydı "Uygulamada dikkat" 1).

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-24-en2-7a-anayasa-incelemesi.md`):
- Ş1 → karşılandı.
  - `docs/ANAYASA.md:269-270` artık dört dosyayı sayıyor: "`architecture.test.ts`, `i18n-keys.test.ts`, `code-standard.test.ts` ve `enum-maps.test.ts` (S18)".
  - Ek 8'e "Karar 6 ile ilişki" maddesi eklendi (`docs/adr/README.md`, ek 8). Madde ADR-094 karar 6'yı "S1–S18, denetleyenler `code-standard.test.ts` + `enum-maps.test.ts`" diye okutuyor. Bu, ek 2'deki "… okunur" emsaline uyuyor.
- Ş2 → karşılandı.
  - (a) "Test dosyasındaki bekleyen satır" maddesi: S18b test dosyalarındaki bekleyen satırı raporlamaz. Değer kaldıran plan bu satırı kaldırma denemesinin iş listesine yazar (EN2 › Sıra kuralları, adım 3) ve teslim kapısı o listeyi denetler. Bu, planın test dosyaları cümlesiyle aynı.
  - (b) Gerekçe paragrafı ADR-098 ek 2 düzeltme 2'nin geri dönüş koşulunu aynen alıntılıyor. Bağlantıyı doğru kuruyor: S18a ölçüm, S18b görünürlük.
  - (c) Reddedilenlere K1'in iki seçeneği (tip düzeyli `enumMap<E,V>`, elle değer listeleri) ve K7'nin "yalnızca teslimde koşan betik" seçeneği eklendi. Gerekçeler plandaki K1 / K7 satırlarıyla aynı.
- 1. tur bulgu 3 (planner taslak dosyası atlandı) ve bulgu 4 (7a, 1 ve 2'den önce commit'lendi): karar etkilemiyordu. Yönetici bunları TL'ye bildireceğini ve teslim raporuna yazdıracağını söyledi. Teslim kapısında bakılacak.
- Plan değişmedi: `git diff 9f901cfb HEAD -- docs/planlar/EN2.md` boş. Tasarım kaydı geçerli.

ÖNERİLER (karar etkilemez):
1. Ek 8'deki "teslim kapısı o listeyi denetler" cümlesi, plandaki "satır iş listesine yazılır" ifadesinden biraz daha sıkı. K4 ile tutarlı ve kapıyı genişletiyor, daraltmıyor. 7b'de `.claude/agents/auditor.md` teslim maddesine "S18b bekleyen 0 ya da planda yazılı" ile birlikte "test dosyasındaki bekleyen satırlar kaldırma iş listesinde" de yazılsın; denetmen rol dosyası ADR ile aynı olsun.
2. 1. tur kaydı düzeltmeyle aynı commit'e girdi (`50f9b01f`). Bu kurala aykırı değil (kayıt ve anayasa yolları `Denetim:` istemez). Yine de ileride kayıt commit'ini ayrı tutmak geçmişi okumayı kolaylaştırır.

Koşulan ölçümler:
- `git show HEAD`: `docs/ANAYASA.md` +2 / −2, `docs/adr/README.md` +13 / −2, ayrıca 1. tur kaydı (42 satır; ilk iki satır benim verdiğim metinle aynı).
- `git diff 9f901cfb HEAD -- docs/planlar/EN2.md` → boş.
- `cd backend && uv run pytest tests/test_agent_docs.py -q` → 19 passed.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → çıkış 0, "10 commit denetlendi, 0 sorunlu".
- Depoya ve git durumuna dokunulmadı.

Doğrulanamayan risk: S18a'nın bugünkü ağaçtaki ihlal sayısı ve süresi (ek 8'deki "≈13 sn") adım 5 / 6'da ölçülecek; yeniden koşmadım.
