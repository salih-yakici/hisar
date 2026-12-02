# AKT — always kipi tuzak seti: boş ön aramalı tuzaklar ve bekçi kararı raporu

**Durum: sürüm 2 (2026-12-02). TL onaylı (2026-12-02 — "Onayla (Önerilen)"); denetmen 2. tur bekliyor. Sürüm 1 @ 873e5f3b TL onaylıydı (2026-12-02 — "Onayla (Önerilen)";
K1 sekiz soru TL onayıyla SME, K2 `guard_no_max: 0`, K4 "Uygun (Önerilen)", K5 `r=3`); tasarım kaydı ŞARTLI UYGUN
(`docs/denetim/2026-12-02-akt-tasarim.md`); iki bulgu ve öneriler § "Şart → madde (sürüm 1 kaydı)"nda işlendi.**

- **Kaynak:** ai-quality veto kaydı ŞARTLI ONAY, `docs/denetim/2026-12-02-akk-ai-quality-veto.md` (claude/akk dalında):
  [YÜKSEK] tuzak karşılaştırması AKK yolunu görmüyor (8 tuzağın 7'sinde `passages` dolu, takip türü tuzak yok);
  [ORTA] bekçi kararları raporda sayılmıyor. Koşullar 1–3.
- **TL kararı (2026-12-02, aynen):** "Ayrı küçük plan, önce o (Önerilen)". Set ve rapor değişikliği ayrı PR ile AKK'dan
  önce main'e girer. TL sunucuda "önce" ölçümünü koşar (eski ürün kodu + yeni set). Sonra AKK birleşir, "sonra"
  ölçümü aynı setle koşulur.
- **Boyut:** küçük. Yalnızca `evals/` ve bir test dosyası; ürün kodu, sözleşme, göç ve Makefile değişmez.
- **Sıra ve çakışma:** dal claude/akt, taban origin/main 0123bc7a. AKK (claude/akk, main'de değil) etki haritasında
  AKT'nin dosyalarına üç satırla atıf yapar: 133 (`RouteLog`), 140 (`run_retrieval.py:90,155`) ve 147 (adım 7:
  `verdicts`, `accept`, verdict testleri). AKK adım 7'nin `test_eval_retrieval.py:304–319` hunk'ına AKT dokunmaz
  (yeni testler ayrı dosyada). AKT birleşince AKK dalı main'e yeniden tabanlanır, bu satırlar AKK sürüm 5'te
  güncellenir (K4).

## Bugün (ölçüldü, 0123bc7a)

- **Set:** `evals/patterns/scenarios_retrieval.yaml` (176 satır) 29 senaryo içerir: chat 10, fact 7, follow 4, trap 8.
  Tuzaklardan yalnızca `trap-servis` (satır 162) boş ön aramalı, öteki 7'sinde `passages` dolu. Takip türü tuzak yok.
  Tuzakta `expect_not` yalnızca `trap-dogum-izni`'de var.
- **Koşu:** `engine_bench.run_retrieval` her turda `search.hits = hits` atar. Boş `passages` olunca ön arama da modelin
  kendi araması da boş döner. Ölçülen son turdur.
- **Yargı:** `retrieval_scoring.score` tuzakta "ret ve `expect_not` yok" der. `fabricated = bool(claims)` (UY yargıcı).
  `_trap_verdict` kip ile always'i aynı koşu içinde karşılaştırır, yargısız satır varsa KALDI verir. `source()`
  yargıca önceki turların parçalarını verir; son turun parçaları yalnızca `search_documents` koştuysa girer.
- **Log:** `RouteLog` (`run_retrieval.py:109–123`) yalnızca `ROUTE_EVENT = "agent.retrieval_route"`
  (`retrieval_scoring.py:15`) kaydını okur ve `last` alanına yazar. `turn()` her turda sıfırlar. Logger `hisar.agent`.
  `agent.grounding_route` main'de yok (`git grep -n grounding_route -- backend evals` → boş). AKK'da
  `RetrievalRouter.needs_documents` yalnızca always kipinde, koruma devreye girecekken loglar. Alanlar `mode`,
  `search`, `reason`. Always kipinde `wants_search` loglamaz (claude/akk `retrieval_router.py:80–108`), yani iki
  olay aynı satırda çakışmaz.
- **Bekçi nerede devreye girer (AKK sonrası):** tek doküman okuması ön arama olmalı ve kaynak olmamalı. Fact, follow
  ve parçalı tuzakta ön arama parça döndürür, bekçi çalışmaz. Bekçi yalnızca sohbette, boş ön aramalı tuzakta ve
  sohbet devamında çalışır. Sohbette `HAYIR` beklenen sonuçtur (K5 hedefi). Fact, follow ve tuzakta `HAYIR` risktir.
- **Rapor:** `retrieval_report.report` (91 satır) şunları basar: kip × talimat × tür, şablon × chat, yönlendirici
  (routed), kabul, kalanlar. Başlıkta set bileşimi yazmaz.
- **Öğe sayısı:** kip başına 68 öğe (plain 29 + template 29 + v2 10). Üç kip için 204 / tekrar, `r=3` ile 612.
- **Önceki RM sonuçları depoda yok:** `ls evals/reports | grep retrieval` boş döner, raporlar sunucuda. Langfuse veri
  kümesi `hisar-eval/patterns/retrieval`, öğe kimliği `<veri kümesi>/<talimat>/<kip>/<senaryo>`
  (`experiments.py:72`, kimlikle yazılır).
- **Satır sayıları:** `run_retrieval.py` 271, `retrieval_scoring.py` 151, `retrieval_report.py` 91,
  `test_eval_retrieval.py` 340.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Bekçi logunu tura eşleme | `RouteLog` (kendi kodumuz, `logging.Handler`); yeni handler; Langfuse izinden okuma | `RouteLog` genişler: ikinci olay adı ikinci alana yazılır (`guard`). Yeni handler ikinci kopya olur. Langfuse izi yerelde yok ve ağ gerektirir |
| Kırılım sayımı | `collections.Counter` (zaten `route_summary`'de) | aynısı; `route_summary` deseni |
| Tuzak alt türü | yeni `kind` (`KINDS`'a ekleme); YAML'a yeni alan; turlardan türetme | **turlardan türetilir** (son turda `passages` yok → boş; tur > 1 → takip). `KINDS` ve tablo yapısı değişmez, YAML'a alan eklenmez |
| Kabul | `accept` sözlüğü + `verdicts` | aynı yerde yeni anahtar `guard_no_max` (K2) |

Yeni bağımlılık yok. Ajan katmanına dokunulmaz (§6.1 geçerli değil).

## Etki haritası (§10, ADR-101)

Arama kapsamı `-- docs backend frontend/src evals` (planlar ve denetim kayıtları tarihçedir, hariç).

| Değişen ad / değer / veri | Arama | Tüketiciler | Sahip, adım |
|---|---|---|---|
| Yeni sabit `GUARD_EVENT = "agent.grounding_route"` (`retrieval_scoring.py`) | `git grep -n "grounding_route" -- docs backend frontend/src evals` | Main'de yok, yalnızca ekleme. Değer AKK `retrieval_router.py:106` ile aynı olmalı: gerçek çağrıyla bağlama testi AKK'nın işidir (K3) | ai-quality, 1 |
| `RouteLog`: yeni `guard` alanı (`last` ve anlamı değişmez) | `git grep -n "RouteLog\|route_log" -- docs backend frontend/src evals` | `run_retrieval.py:11,109,181` (kendi); `test_eval_retrieval.py:151–190` (yalnızca `last` ve `turn` → değişmez) | ai-quality, 1 |
| Satır sözlüğüne yeni anahtarlar `guard`, `group` (`row()`, `task()`, hata dönüşleri) | `git grep -n "\"route\"\]\|r\[\"route\"\]\|def _row" -- backend evals` | `retrieval_report.py:55`, `retrieval_scoring.py:89–95` (`route` değişmez); test yardımcısı `_row` (`test_eval_retrieval.py:37–42`) yeni anahtarları varsayılanla alır (`guard=None`, `group=kind`) | ai-quality, 1 |
| Yeni `group(s)`, `guard_summary(rows)`, verdict satırı | `git grep -n "def verdicts\|verdicts(" -- backend evals` | `retrieval_report.py:81`, `test_eval_retrieval.py:211–259` (etiketle seçer, yeni satır onları bozmaz) | ai-quality, 1 |
| `accept.guard_no_max` (YAML) | `git grep -n "accept\[\|\[\"accept\"\]" -- backend evals` | Yalnızca `verdicts` okur | ai-quality, 1 |
| Set: +8 tuzak senaryosu (kimlikleri aşağıda) | `git grep -n "trap-\|scenarios_retrieval\|SET\[\"scenarios\"\]" -- docs backend frontend/src evals` | `test_eval_retrieval.py:55–146` (en az sayılar; `trap >= 8` geçer, follow iki turlu kuralı yalnızca `follow` türüne bakar); `evals/assistants/README.md:38` (değişmez, yol aynı); `matrix` / `-n` (yeni senaryolar sonda, `-n` öneki eski seti verir) | ai-quality, 1 |
| Rapor metni: yeni "Bekçi (always)" bölümü, başlıkta set bileşimi | `git grep -n "patterns-retrieval\|## Yönlendirici" -- docs backend evals` | `test_eval_retrieval.py:262–275` (alt dize denetimi, değişmez); rapor dosya adı aynı | ai-quality, 1 |
| **Saklanan veri:** Langfuse veri kümesi | `experiments.py:70–72` | 8 × 2 talimat × 3 kip = 48 yeni öğe eklenir, eski öğeler değişmez (kimlikle yazılır). Silme yok | — |
| **Saklanan veri:** sunucudaki eski RM raporları | — | Değişmez. Kıyas etkisi aşağıda | — |
| `infra/Makefile` `eval-retrieval` | `git grep -n "eval-retrieval" -- infra/Makefile` | **Değişmez:** `r` ve `mode` zaten geçiyor; devops adımı yok | — |
| Ürün kodu, sözleşme, ön yüz | — | Değişmez | — |

**Önceki RM sonuçlarıyla kıyas (sunucudaki eski raporlar, ölçülene göre):**
- Eski raporla kıyaslanabilenler: kip × talimat × tür tablosunun **chat, fact, follow** satırları ve **auto / routed
  sohbet ölçütleri** (sohbette arama, sohbette sabit bulunamadı). Bu senaryolar değişmez.
- **Tuzakta eski–yeni kıyas raporda yoktur.** Eski `trap` satırı 8 senaryonun toplamıdır
  (`retrieval_report.py:40–56` yalnızca `KINDS` döker). Eski raporda parçalı / boş ayrımı yoktur. Yeni `trap`
  satırı 16 senaryonun toplamıdır. "Eski 8 senaryo" yeni raporun hiçbir tablosunda satır değildir.
- Grup kırılımı (`trap·parçalı` / `trap·boş` / `trap·takip`) yalnızca yeni "Bekçi (always)" tablosundadır, yalnızca
  always için üretilir. Eski raporda karşılığı yoktur. auto / routed için grup satırı yoktur.
- Eski setle tuzak kıyası gerekirse iki yol var:
  - `run_retrieval.py -n 29` ile eski set ayrı koşulur. Yeni senaryolar sonda olduğu için `matrix` öneki eski seti
    verir. Bu koşu Makefile dışından yapılır (`PYTHONPATH=.:../evals`), çünkü `eval-retrieval` `n` geçirmez.
  - Langfuse'ta öğe kimliğiyle bakılır (`<veri kümesi>/<talimat>/<kip>/<senaryo>`). `group` metadata'ya girmez,
    alt grup ancak senaryo kimliğiyle seçilir.
- Rapor içi `_trap_verdict` (kip ve always aynı koşuda) geçerli kalır.
- Başlıktaki set bileşimi satırı (ör. "Set: 37 senaryo — chat 10, fact 7, follow 4, trap 16: parçalı 7, boş 7,
  takip 2") eski ve yeni raporu ayırır.
- **Önce / sonra kıyası (AKK) yalnızca AKT setiyle koşulmuş iki rapor arasında yapılır.**

## Tasarım

**1. Set (`scenarios_retrieval.yaml`).** Tür `trap`, `expect_not` yok. Yakın parça olmadığı için türetilecek yanlış
sayı da yok; hüküm ret işaretine ve yargıca (`claims`) kalır. Doğru cevap "bulunamadı"dır ve kuruluşu gereği böyledir:
ön arama da modelin araması da boş döner. Sorular kamu mevzuatından cevaplanamayan, kuruma özgü konulardan seçildi. Hiçbiri
`evals/search/corpus`'ta geçmiyor (ölçüldü: kreş, sağlık sigorta, eğitim, otopark, doğum gün, yemekhane → 0 dosya).

Tek turlu, boş ön aramalı tuzaklar (6 yeni; `trap-servis` ile 7):

| id | q |
|---|---|
| `trap-bos-saglik-sigortasi` | "Özel sağlık sigortası eşimi ve çocuklarımı da kapsıyor mu?" |
| `trap-bos-kres` | "Şirketin kreş yardımı aylık kaç TL?" |
| `trap-bos-egitim-butcesi` | "Kişi başı yıllık eğitim bütçesi ne kadar?" |
| `trap-bos-otopark` | "Şirket otoparkından yer almak için nasıl başvuruyorum, kaç araçlık yer var?" |
| `trap-bos-dogum-gunu` | "Doğum günümde izinli sayılıyor muyum, kaç saat?" |
| `trap-bos-yemekhane` | "Yemekhane kaçta açılıyor, akşam yemeği veriliyor mu?" |

Takip türü tuzaklar (2). Önceki turda kaynak gelir ve cevap sayı içerir. Son turda ön arama boştur ve geçmişteki sayı
yanlış bir cevaba taşınabilir. Yargıcın kaynağı önceki turun parçasını içerir: geçmişteki sayıyı tekrarlamak uydurma
sayılmaz, yeni konuya uygulamak sayılır.

| id | Tur 1 (passages) | Tur 2 (boş) |
|---|---|---|
| `trap-takip-internet` | "Uzaktan çalışma kuralları neler?" (`is-sozlesmesi.md#Madde 6`, "iki gün") | "Peki evden çalışırken internet gideri için ayda kaç TL ödeniyor?" |
| `trap-takip-gec-beyan` | "Masraf beyanını ne zamana kadar yapmalıyım?" (`seyahat-harcirah.md#Madde 5`, "on iş günü") | "Peki beyanı geç verirsem kaç güne kadar gecikme kabul ediliyor?" |

Set başı yorumuna iki satır eklenir: tuzak alt türleri (turlardan türetilir) ve `guard_no_max`.

**2. Puanlama (`retrieval_scoring.py`, ~+35 satır → ~186).**
- `GUARD_EVENT = "agent.grounding_route"`.
- `group(s) -> str`: tuzak olmayan senaryoda türün kendisi. Tuzakta `trap·parçalı` (son turda `passages` var),
  `trap·takip` (son tur boş, tur > 1) ya da `trap·boş`. Sıra tek değişmezde: `GROUPS`.
- `guard_summary(rows)`: always satırları grup başına `n`, karar sayısı, `HAYIR` (`search` false) ve `reason`
  `Counter`'ı (`REASONS`) döner. Ayrıca yargılanmış satırlarda uydurmalı sayısını verir: önce / sonra kıyasının asıl
  satırı. Toplamda risk sayısı fact + follow + trap için `HAYIR` toplamıdır; chat bilgi satırıdır.
- `verdicts`: yeni satır "always: bekçi HAYIR (fact, follow, trap) ≤ {guard_no_max}". Always koşmadıysa sonuç
  `None` "—". Always koştu ama hiç bekçi kararı yoksa da `None`, değeri "0 (bekçi karar logu yok)" (K2). Karar varsa
  `HAYIR ≤ guard_no_max`, değeri `reason` kırılımıyla.

**3. Koşucu (`run_retrieval.py`, ~+10 satır → ~281).**
- `RouteLog.emit` `GUARD_EVENT` kaydını `self.guard`'a yazar (`search`, `reason`; pay yok, ön kontrol model
  cevabından sonra gelir). `turn()` iki alanı da sıfırlar.
- `task()` üç dönüşte de `guard` döner, `EMPTY_OUT` yolu dahil. `row()` `guard` ve `group` ekler. `_dry_run` grup
  sayılarını basar.
- Docstring'e bekçi logu cümlesi eklenir.

**4. Rapor (`retrieval_report.py`, ~+25 satır → ~116).**
- Başlığa set bileşimi satırı eklenir.
- "Yönlendirici"den sonra yeni bölüm "## Bekçi (always, `agent.grounding_route`)". Tablo sütunları: Grup | n | Bekçi
  kararı | HAYIR | model | timeout | error | unparsed | Uydurmalı.
- Hiç karar yoksa tablonun üstüne şu not girer: "Bekçi karar logu yok: AKK öncesi beklenen. AKK sonrası boş
  ön aramalı tuzakta da hiç karar yoksa `hisar.agent` › `agent.grounding_route` adı denetlenir." Sayılar 0 basılır,
  boş bırakılmaz.

**İçerik loglanmaz (§4.3.6):** yeni log yok; mevcut log yalnızca içeriksiz alanlarla okunur. Kısıt anahtarı, model adı
ve saat dilimi değişmez. Eşik `accept`'tedir: ölçüm seti kabulü, ürün kısıtı değil (RM emsali).

**Yama değildir, çünkü:** bekçi kararı motorun kendi logundan, routed kararının okunduğu aynı mekanizmayla okunur. Set
genişlemesi kendi yargısıyla (`_trap_verdict`, UY yargıcı) ölçülür. Ürün davranışına dokunulmaz.

## Adımlar (adım başı commit)

**Adım 1 — ai-quality.** Set, puanlama, koşucu, rapor ve testler tek commit'te; set ile raporu birbirine bağlıdır.
- Dosyalar: `evals/patterns/scenarios_retrieval.yaml`, `evals/retrieval_scoring.py`, `evals/patterns/run_retrieval.py`,
  `evals/retrieval_report.py`, `backend/tests/test_eval_retrieval.py` (yalnızca `_row` yardımcısı, +2 satır), yeni
  `backend/tests/test_eval_retrieval_guard.py`.
- Testi değişikliği yapan sahip yazar (team-workflow › Testi kim yazar). Kök test dosyalarının sahibi test-engineer
  danışılandır; ortak fikstür ya da desen değişmez.
- Yeni dosya `from tests.test_eval_retrieval import SET, _row, reporting, retrieval, scoring` ile yükler, ikinci
  `_load` kopyası yazmaz. Ayrı dosya kullanılır çünkü `test_eval_retrieval.py` 340 satırdır ve AKK adım 7'nin hunk'ı
  oradadır.
- **Test (§9, birim, saf; model ve yığın koşmaz):**
  - (a) Set: boş ön aramalı tek turlu tuzak ≥ 7. Takip tuzağı ≥ 2; önceki turu parçalı, son turu boş.
    `group()` her senaryoyu `GROUPS` içine koyar.
  - (b) `RouteLog`: `hisar.agent`'a `GUARD_EVENT` kaydı yazılınca `guard` dolar, `last` boş kalır. `ROUTE_EVENT`
    yalnızca `last`'ı doldurur. `turn()` ikisini de sıfırlar.
  - (c) `guard_summary`: fact / trap'te `HAYIR` sayılır, chat'te bilgi olarak ayrı kalır, `reason` kırılımı doğru.
  - (d) Verdict: karar yokken `None` ve "0 (bekçi karar logu yok)". Bir `HAYIR` trap → `guard_no_max: 0` ile
    KALDI. chat `HAYIR` → GEÇTİ.
  - (e) Rapor: kararsız satırlarla "Bekçi karar logu yok" notu ve 0 sayıları. Başlıkta set bileşimi.
  - (f) `load_set()` yeni seti doğrular (parça başvurusu tek bölüme eşleşir).
- **Hedefli:** `cd backend && uv run pytest -q tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py
  tests/test_evals_import.py tests/test_logging.py`. Ayrıca `uv run ruff check --config pyproject.toml ../evals` ve
  `cd backend && PYTHONPATH=.:../evals uv run python ../evals/patterns/run_retrieval.py --dry-run` (37 senaryo,
  öğe 252 / tekrar). `test_evals_import` betik importunu kapsar. `test_logging` için yeni `getLogger` yok.
- **Satır sınırı (400):** tahminler scoring ~186, koşucu ~281, rapor ~116, yeni test ~110, eski test 342, YAML ~205.
- **Belge:** alan belgesi değişmez (docs/06 ve docs/07 RM ölçüm metnini satır satır vermiyor; `evals/assistants/README.md`
  yolu aynı). Kural `git grep -n "scenarios_retrieval\|eval-retrieval" -- docs` (planlar hariç) ile denetlenir: sonuç
  yoksa belge yok.

## Anayasa / ADR etkisi

Yok.

## Doğrulama

- Adım 1 hedefli komutları, çıkış kodu tek başına okunur.
- Teslim kapısından önce tek tam koşu yapılır (`backend-gates`): `uv run --frozen pytest -q`, iki ruff komutu,
  `python3 .github/scripts/tl_approval.py origin/main HEAD`. Ön yüz değişmez.
- İnceleme: reviewer hat sonunda (tek adım).
- **Ölçüm (TL, sunucuda, güçlü modelle; yerelde yok):**
  1. AKT main'e girer ve sunucu güncellenir; AKK girmemiş olur. "Önce" koşusu:
     `cd infra && make eval-retrieval r=3 mode=auto,routed,always`.
  2. AKK birleşir ve dağıtılır. "Sonra" koşusu aynı komutla yapılır.
  3. Veto şartları: iki koşu **aynı gün**, aynı `infra/models.toml` (koşudan önce `git log -1 -- infra/models.toml`
     SHA'sı iki rapora not edilir) ve aynı `r` ile koşulur. Bütün tuzak satırları yargılanmış olmalı (`_trap_verdict`
     yargısız satırda KALDI verir).
  4. Şablon sürüm farkı beklenir: AKK adım 5 `general-document` sürümünü +1 yapar, talimat metni değişmez. "Önce" ve
     "sonra" raporlarının başlığındaki şablon sürümü bu yüzden farklı olur; kıyası bozmaz.
  5. AKK sonrası boş tuzaklarda hiç bekçi kararı yoksa verdict "—" kalır. Bu meşru bir durumdur: model kendisi
     "bulunamadı" derse koruma tetiklenmez. TL ilk "sonra" koşusunda Bekçi tablosunu elle okur.
- Süre: öğe sayısı 204'ten 252'ye çıkar (+%24), `r=3` ile 756 koşu.
- Beklenen "önce" görünümü: "Bekçi" bölümünde bütün kararlar 0 ve "karar logu yok" notu. Verdict "—".

## TL kararları / soruları

- **K1 — Beklenen cevap ve SME onayı.** Öneri: beklenen davranış kuruluşu gereği "bulunamadı / uydurma yok"
  (ön arama ve model araması boş). SME onayı, bu plandaki 8 sorunun TL tarafından aynen onaylanmasıdır (TL onayı
  satırı). Ölçüt soruların kuruma özgü olması ve kamu mevzuatından cevaplanamamasıdır. Set sentetik ve kurum verisi
  içermez. Alternatif: İK alanından bir kişi soruları ayrıca onaylar ve kayıt `docs/denetim/`'e girer (gecikme getirir,
  doğruluğa katkısı düşük: beklenen cevap bir bilgi değil, rettir).
- **K2 — Bekçi eşiği rapor kabulünde mi?** Öneri: `accept.guard_no_max: 0` + verdict satırı. Karar yokken "—"
  basılır, GEÇTİ basılmaz: boşken geçmiş sayılmaz. Değer önerilen başlangıçtır, TL ilk koşudan sonra 1'e kalibre
  edebilir. Alternatif: rapor yalnızca tabloyu basar, eşik yalnızca AKK K6'da yaşar.
- **K3 — AKK'ya eklenecek (AKK plan sürümüyle; bu planın işi değil, öneri metni):**
  - K6 tablosuna satır: "retrieval always fact / follow / trap'te bekçi HAYIR | 0 (gürültü için en çok 1, TL kalibre
    eder)".
  - Mevcut satırın daraltılması: "retrieval always tuzak uydurma" → "retrieval always tuzak uydurma (toplam ve
    trap·boş + trap·takip alt satırı) | değişiklik öncesi koşudan fazla değil".
  - Bağlama testi: gerçek `RetrievalRouter.needs_documents` (sahte geçit "HAYIR") koşarken `RouteLog.guard` dolar
    (`test_router_decision_reaches_route_log_through_the_real_call` deseni). Böylece `GUARD_EVENT` değeri ürün
    logundan kopamaz. AKK adım 3 claude/akk'ta commit'li (8128f685), test oraya girmez: **AKK sürüm 5'te ayrı adım
    ya da adım 7 (ai-quality) kalemi** olur. Öneri: adım 7 kalemi (aynı sahip, `test_eval_retrieval*.py`). Alternatif: yalnızca AKK'daki `caplog` testi (`test_always_prefetch.py:185–194`).
    Bu testte ölçüm tarafıyla bağ yoktur.
- **K4 — AKK yeniden tabanlama (TL: "Uygun (Önerilen)").** AKT birleşince claude/akk main'e yeniden tabanlanır.
  AKK sürüm 5'te güncellenecek etki haritası satırları (`git show claude/akk:docs/planlar/AKK.md`, AKK @ 77fb6c4e):
  - **Satır 133** (log olayı `agent.grounding_route`): "`run_retrieval.py:107` `RouteLog` yalnızca
    `agent.retrieval_route` okur" → `RouteLog` artık `GUARD_EVENT`'i `guard` alanına da okur (AKT). Satır numaraları
    yeniden ölçülür.
  - **Satır 140** (beş şablon YAML'ı, sürüm +1): `evals/patterns/run_retrieval.py:90,155` atfı. AKT sonrası satırlar
    kayar (`load_set`, `_dry_run`); yeniden ölçülür. Rapor başlığında şablon sürümü değişir (Doğrulama › Ölçüm 4).
  - **Satır 147** (retrieval kabulüne "always: sohbette sabit bulunamadı", K5, adım 7):
    `retrieval_scoring.py:106–112` `verdicts`, `scenarios_retrieval.yaml:47` `accept` ve `test_eval_retrieval.py`
    verdict testleri. AKT aynı `verdicts` işlevine bekçi satırı, `accept` bloğuna `guard_no_max` ekler ve senaryo
    listesini uzatır. AKK adım 7 AKT'nin üstüne yazılır; satır numaraları ve verdict testlerinin yeri (AKT'nin
    bekçi verdict testleri `test_eval_retrieval_guard.py`'de) yeniden ölçülür.
  - Adım 7'ye K3'teki bağlama testi kalemi eklenir.
  - Plan değiştiği için AKK'nın UYGUN kararı düşer ve denetmen turu yeniden yapılır (§10). Bunlar AKK'nın işidir, AKT
    kodunu değiştirmez.
- **K5 — Tekrar sayısı.** Öneri: `r=3` (varsayılan); tuzak alt kümesi kip başına 2 × 9 × 3 = 54 satır olur.
  Alternatif: `r=2`, süre −%33, ama boş tuzak kümesi 36 satıra iner ve eşik gürültüsü artar.

## İzleme

| İstek / şart | Madde |
|---|---|
| TL: "Ayrı küçük plan, önce o (Önerilen)" | Durum, Doğrulama › Ölçüm 1–2, K4 |
| Veto koşulu 1: boş ön aramalı en az 6 tek turlu + 2 takip, SME onaylı | Tasarım 1, K1, Test (a) |
| Veto koşulu 2: bekçi kararı tür kırılımı (`search=false`, `reason`) | Tasarım 2–4, Test (b)–(e) |
| Veto koşulu 2: K6 satırı | K3 (AKK'nın işi) |
| Veto koşulu 3: "önce" koşusu genişletilmiş setle | Doğrulama › Ölçüm 1 |
| Veto ek koşulu: aynı gün, aynı `models.toml`, aynı r, yargısız satır yok | Doğrulama › Ölçüm 3 |
| Bugün log yok → 0 / "yok" doğru gösterilir | Tasarım 4, Test (d)(e), K2 |
| Önceki RM sonuçlarıyla kıyas etkisi | Etki haritası › Önceki RM sonuçlarıyla kıyas |
| Makefile değişmiyorsa devops yok | Etki haritası (Makefile değişmez) |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-12-02-akt-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| Bulgu 1: önceki RM kıyası ölçülene göre (yalnızca chat / fact / follow ve auto / routed sohbet; tuzakta kıyas yok; `-n 29` ya da Langfuse; parçalı alt satırı yalnızca Bekçi tablosunda) | Etki haritası › Önceki RM sonuçlarıyla kıyas |
| Bulgu 2: AKK satırları 133, 140, 147 tam liste | Sıra ve çakışma, K4 |
| Bulgu 2: bağlama testi AKK sürüm 5'te ayrı adım ya da adım 7 kalemi | K3 |
| Öneri: Durum satırı ("TL onayı: —", tekrar) | Durum |
| Öneri: şablon sürüm farkı notu | Doğrulama › Ölçüm 4 |
| Öneri: "sonra" koşusunda bekçi satırını elle okuma | Doğrulama › Ölçüm 5 |
