# SA2 — SA sonrası İleride listesi ve küçük bakım işleri

**Durum: sürüm 3 (2026-11-28). TL onaylı (2026-11-28 — "pytest ≥ 9.2.0'a yükselt (Önerilen)"; kayıt `docs/denetim/2026-11-28-tl-karar-sa2-pytest.md`).** Sürüm 3 adım 3'ün kök nedenini işler: test sırası sorunu kodumuzda değil, kilitli pytest 9.1.1'deki gerilemede; adım 3 pytest yükseltmesi olur (platform-engineer). Adım 1a, 2, 4, 6 uygulandı (63af593d, ffeeea7f, 1522b6a9, 506679f1). Sürüm 2 TL onaylı (2026-11-28 — "Onayla (Önerilen)"); 2. tur UYGUN (`docs/denetim/2026-11-28-sa2-tasarim-2.md`). Sürüm 2 tasarım kapısı şartlarını işler (`docs/denetim/2026-11-28-sa2-tasarim.md`, ŞARTLI UYGUN: bulgu 1–4). Sürüm 1 TL onaylı (2026-11-28 — "Onayla (Önerilen)"). TL isteği (SA birleştirildikten sonra, PR #12, cbb8e11c):
"Birleştir , ardından ilerde listesi ve küçük bakım işlerini de yapalım". Kaynak: `docs/planlar/SA.md` › İleride,
teslim kapısı önerileri (`docs/denetim/2026-11-28-sa-teslim-2.md`) ve son inceleme (`-sa-inceleme-son.md`).

Kapsam dışı (ölçüme bağlı; TL sunucu koşusundan sonra ayrı plan): alt asistan cevabının tipli olması, koşu ağacı
boyunca tek yuva, sesli kanalda alt asistan gecikmesi.

## İşler

### 1. `always` kipi + boş ön arama (ürün bulgusu; agent-engineer)

SA adım 4 dumanında (ai-quality): `retrieval_mode=always`, doküman koleksiyonu **ve** bağlı sistem araçları olan
asistan, ön arama boş dönünce bağlantı sorusunda sabit "Dokümanlarda bu soruya cevap bulamadım" (`NOT_FOUND_ANSWER`,
`run_result.finish_answer` → `domain/grounding.ungrounded`) ile bitiyor; bağlantı araçlarına geçmiyor. Kod okumasında
model çağrılıyor görünüyor (`engine.run`: prefetch → graph → invoke); `ungrounded` başarılı `mcp:` adımını dayanak
sayıyor. Kök neden belirsiz: model ön aramanın boş sonucunu görüp hiç araç çağırmıyor olabilir (talimat / ön arama
iletisi) ya da akıştaki koruma (`undecided` / `RunState`) metni tutuyor olabilir.

- **1a (bu sürüm):** akıştaki korumayı sınayan test: sahte model + sahte bağlı sistem, `always`, boş ön arama,
  bağlantı aracıyla cevaplanabilen soru. Beklentiler: (a) boş ön aramadan sonra model **çağrılır** ve modele giden araç
  listesinde bağlantı aracı vardır; (b) model bağlantı aracını çağırırsa cevap sabit "bulunamadı" (`NOT_FOUND_ANSWER`)
  değildir. Kırmızıysa `xfail(strict=True)` ile commit'lenir, kök neden raporlanır; **düzeltme bu sürümde yok** — kök
  nedene göre ayrı plan sürümü (tasarım + TL + denetmen; `always`'ın anlamı RM TL kararı).
- **Yeşil kalırsa bulgu kapanmaz:** bulgu gerçek modelle (Qwen 14B) çıktı; senaryolu sahte model aracı yazıldığı için
  çağırır, yani test yalnızca akışı ölçer. Rapor: "akış dışlandı, kalan olasılık model davranışı (boş ön aramayı görüp
  araç çağırmama: talimat / ön arama iletisi)"; ölçüm ya da talimat kararı TL'ye. Yeşil test regresyon testi olarak
  commit'lenir (akış korumasını sabitler).

### 2. Set tutarlılık testinin iki eksiği ve okunabilirlik (test-engineer)

`backend/tests/test_eval_patterns.py::test_delegate_set_is_consistent` (`-sa-inceleme-son.md` DÜŞÜK 1–3):
`before` çiftlerinde `__answer__` gözcüsü (`patterns.ANSWER`) araç sayılmaz; `check.args` anahtarları araç adı
denetimine girer; `import re` modül başına; set dizini `run_eval.HERE`'den (ikinci kopya yok). Kırmızı: geçerli
`__answer__` çifti bugün yanlış kırılır, bilinmeyen `args` anahtarı yeşil kalır — ikisi de bellekte bozmayla gösterilir.

### 3. Test sırası bağımlılığı → pytest yükseltmesi (platform-engineer)

Kök neden (agent-engineer, adım 3 tanısı): pytest 9.1.0 (#14004) conftest fikstürlerini ilk toplanan Directory düğümüne
bağlıyor; dosyalar komut satırında aynı dizine ikinci kez dönünce pytest ikinci bir `Package` düğümü kuruyor ve o
düğümün altındaki testler conftest fikstürlerini görmüyor (yalnızca harness değil, karışık sırada yeniden ziyaret
edilen her dizin). Kanıt: aynı karışık sıra `--with pytest==X` ile — 9.0.3 ve 9.2.0 geçer, 9.1.0 ve 9.1.1 (kilitli)
11 kırık. pytest 9.2.0 changelog #14635 bu hatayı düzeltir. Tam takım ve CI etkilenmez (tek ağaç toplar).

Çözüm: `backend/pyproject.toml` test bağımlılığında pytest alt sınırı `>=9.2.0` (bugün `>=8`), `uv lock
--upgrade-package pytest` ile `backend/uv.lock`. Harness test dosyaları değişmez. Kabul: karışık sıra
(`tests/modules/harness/test_delegate_chain.py tests/test_evals_import.py tests/modules/harness/test_agent_runner.py`)
ve doğal sıra yeşil; backend tam takım (9.2.0'ın başka davranış değişikliklerini yakalar); pip-audit (CI güvenlik
taraması) yeşil.

### 4. `run_eval.py` 400 satır sınırına (ai-quality)

`evals/patterns/run_eval.py` 465 satır (SA öncesi 466; §4 sınırı 400). **Kural: yalnızca `run_eval.py` dışında
tüketicisi olmayan adlar taşınır; yeniden ihraç (geriye dönük import) yok (§1.1).** Dış tüketicisi olan adlar
`run_eval.py`'de kalır: `score`, `respond`, `Meter`, `Bench`, `leaked_hint`, `diagnosis`, `ANSWER`, `TOOLS`
(`backend/tests/test_eval_patterns.py`), `EvalSettings`, `LIMITS`, `REPORTS`, `TOOLS`, `INPUT_CAP`, `OUTPUT_CAP`
(`evals/patterns/run_{memory,skills,tool_design,fabrication,retrieval}.py`), `fold`
(`evals/retrieval_scoring.py`), `HERE` (adım 2), modül adı (`backend/tests/test_eval_retrieval.py:49`). Taşınabilecekler
yalnızca `run_eval.py` içinde kullanılan yardımcılar (rapor yazımı, uzun görev / uzun sohbet koşucuları gibi) — kök
dizinde kütüphane dosyasına (`evals/<ad>.py`; `main` ve `print` yok, SA sürüm 6 emsali; bileşen katmanı import kuralı
`tests/test_architecture.py`). ai-quality kod yazmadan önce taşınacak adların listesini ve her birinin `git grep`
tüketici sonucunu yöneticiye verir; bu kuralla 400'ün altına inilemiyorsa durur, plan sürümü gelir. Davranış aynen;
`run_eval.py` < 400, yeni dosya < 400. Tüketici dosyalar değişmez (adım 4 `test_eval_patterns.py`'ye dokunmaz). Aynı commit'te `evals/team_bench.py` `_chief_root`'un kullanılmayan `collections`
parametresi (teslim önerisi): `ROOTS` imzası iki köke uygun biçimde sadeleşir.

### 5. Alt asistana giden sorunun ölçümde tam okunması (ai-quality)

`DelegateTool` adıma soruyu `question[:200]` ile yazar (`harness_tools.py:108`; izde gösterim için — ürün davranışı
değişmez). Ölçümün `questions` kuralı adım argümanından okuduğu için 200 karakterden sonraki varlık yanlışlıkla
"yok" sayılabilir. Çözüm ölçüm tarafında: `team_eval` sayaç taşıyıcısı (`Inflight`) alt koşunun model isteğinden
kullanıcı iletisini (soru) tam okur ve isteği sistem iletisindeki talimat başından **uzman adına** eşler
(`team_marks` bugün yalnızca derinliğe eşliyor; slug eşlemesi eklenir); `delegations` önce bu tam soruyu, yoksa adım
argümanını kullanır. Gerekirse `run_eval.py` (`team_scenario` çağrısı) dosya listesine girer. Ürün kodu değişmez.

**Kalıcı test (5b, test-engineer):** yeni kök test `backend/tests/test_team_eval.py` (modelsiz): 200 karakteri aşan
soruda beklenen varlık bulunur; alt koşu isteği yoksa adım argümanına geri dönülür; talimat başı doğru uzmana eşlenir.

### 6. Makefile yardım satırı (devops)

`infra/Makefile` `eval-patterns` yardımı `[path=engine|orchestrator|single|delegate]`. Hedef davranışı değişmez.

## Hazır çözüm notu (§6)

Yeni kütüphane yok. Testlerde mevcut sahte model / bağlı sistem desenleri (`test_agent_runner`, `test_mcp_write`);
ölçümde httpx transport (mevcut `Inflight`).

## Anayasa / ADR etkisi

Yok. İş 1'in düzeltmesi RM (arama kipi) TL kararına dokunursa ayrı plan sürümünde TL'ye sorulur. Bağımlılık: pytest yalnızca sürüm yükseltmesi (§8 tablosundaki test aracı, yeni teknoloji değil).

## Adımlar ve sahipler

| Adım | İş | Dosyalar | Sahip |
|---|---|---|---|
| 1a | `always` + boş ön arama akış testi (kırmızı → xfail + tanı; yeşil → regresyon testi + "model davranışı" raporu; düzeltme yok) | `backend/tests/modules/harness/test_always_prefetch.py` (yeni) | agent-engineer |
| 2 | Set testi eksikleri | `backend/tests/test_eval_patterns.py` | test-engineer |
| 3 | pytest ≥ 9.2.0 (test sırası gerilemesi) | `backend/pyproject.toml`, `backend/uv.lock` | platform-engineer (tanı agent-engineer) |
| 4 | `run_eval.py` bölme (yalnızca dış tüketicisi olmayan adlar), `_chief_root` | `evals/patterns/run_eval.py`, yeni `evals/<ad>.py` (kök kütüphane), `evals/team_bench.py` | ai-quality |
| 5 | Sorunun tam okunması | `evals/team_eval.py`, `evals/team_bench.py`, gerekirse `evals/patterns/run_eval.py` | ai-quality |
| 5b | Kalıcı test | `backend/tests/test_team_eval.py` (yeni) | test-engineer |
| 6 | Makefile yardımı | `infra/Makefile` | devops |

Kodu sahip ajan yazar; yönetici commit'ler. Sıra: 1a, 2, 6 bağımsız (paralel); 3, 1a'dan sonra (aynı dizin; ileti
sırası beklentisi uyumlu); 4 → 5 → 5b (aynı dosyalar / tüketici). Adım 2 ile 4 aynı dosyaya dokunmaz. Her adım ayrı commit, hedefli test; hat sonunda reviewer, backend tam koşusu, teslim kapısı,
PR (TL isteyince). Göç, kısıt, dağıtım etkisi yok.

## Testler

- 1a: yeni test (kırmızı beklenir); kırmızıysa `pytest.mark.xfail(strict=True, reason=…)` ile commit'lenir, ayrı plan sürümünün
  düzeltmesi xfail'i kaldırır.
- 2: bozma ile iki durum (gözcü, `args`) bellekte gösterilir; mevcut set yeşil.
- 3: karışık sıra ve doğal sıra yeşil (pytest 9.2+); backend tam takım; pip-audit.
- 4–5: `tests/test_evals_import.py`, `tests/test_eval_patterns.py`, `tests/test_eval_retrieval.py`, `tests/test_logging.py`
  (tüketiciler değişmeden yeşil).
- 5b: `tests/test_team_eval.py` (kalıcı, modelsiz).
- 6: `make help | grep eval-patterns`.

## TL kararları / soruları (öneriyle)

- **K1 — iş 1'in kapsamı:** bu sürümde yalnızca kusur testi ve tanı; düzeltme kök nedenle ayrı plan sürümü (öneri).
- **K2 — iş 5:** ölçüm tarafında düzeltme, ürün kodundaki 200 karakter gösterim sınırı değişmez (öneri).

## Sürüm notu

Sürüm 3: adım 3 pytest ≥ 9.2.0 yükseltmesi (kök neden pytest 9.1 gerilemesi), sahibi platform-engineer; eskimiş sürüm atıfları düzeltildi. Sürüm 1: ilk plan. Sürüm 2: tasarım kapısı bulgu 1 (adım 3 agent-engineer), 2 (1a beklentileri, yeşilde kapanmaz), 3 (adım 4 tüketici kuralı, yeniden ihraç yok), 4 (5b kalıcı test).
