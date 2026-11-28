# SA2 — SA sonrası İleride listesi ve küçük bakım işleri

**Durum: sürüm 1 (2026-11-28). TL onaylı (2026-11-28 — "Onayla (Önerilen)"; K1, K2 öneriyle).**** TL isteği (SA birleştirildikten sonra, PR #12, cbb8e11c):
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

- **1a (bu sürüm):** kusuru üreten test (önce kırmızı): sahte model + sahte bağlı sistem, `always`, boş arama,
  bağlantı aracıyla cevaplanabilen soru; beklenen: model bağlantı aracını çağırır ve cevap sabit "bulunamadı" değildir.
  Test kırmızıysa kök neden raporlanır. **Düzeltme bu sürümde yok:** kök nedene göre plan sürüm 2 (tasarım + TL onayı +
  denetmen) — davranış kararı (`always`'ın anlamı, RM TL kararı) TL'nin.
- Test kırmızı değilse (kusur sahte ölçüm ortamına özgüyse) bulgu kapanır, rapor İleride'den düşer.

### 2. Set tutarlılık testinin iki eksiği ve okunabilirlik (test-engineer)

`backend/tests/test_eval_patterns.py::test_delegate_set_is_consistent` (`-sa-inceleme-son.md` DÜŞÜK 1–3):
`before` çiftlerinde `__answer__` gözcüsü (`patterns.ANSWER`) araç sayılmaz; `check.args` anahtarları araç adı
denetimine girer; `import re` modül başına; set dizini `run_eval.HERE`'den (ikinci kopya yok). Kırmızı: geçerli
`__answer__` çifti bugün yanlış kırılır, bilinmeyen `args` anahtarı yeşil kalır — ikisi de bellekte bozmayla gösterilir.

### 3. Test sırası bağımlılığı (test-engineer)

`tests/modules/harness/conftest.py` autouse `_no_time_note` (run_graph.HisarMiddleware'i `now=None` ile sarar),
dosyalar komut satırında farklı dizinlerden karışık sırayla verilince bazı testlere bağlanmıyor (tanı:
test-engineer, SA). Hedef: hedefli koşu sırası ne olursa olsun `tests/modules/harness` testleri aynı sonucu verir.
Yol test-engineer'ın: kök nedeni doğrula (pytest davranışı mı, conftest kapsamı mı); çözüm saat notunu kapatmayı
testin açıkça istediği bir fikstüre / yardımcıya taşımak ya da kapsamı düzeltmek olabilir — ürün kodu değişmez. Kabul:
`pytest -q tests/modules/harness/test_delegate_chain.py tests/test_evals_import.py
tests/modules/harness/test_agent_runner.py` (bugün 11 kırık) ve doğal sıra ikisi de yeşil.

### 4. `run_eval.py` 400 satır sınırına (ai-quality)

`evals/patterns/run_eval.py` 465 satır (SA öncesi 466; §4 sınırı 400). Bölme: yol seçimi ve çağrı `run_eval.py`'de
kalır; ortak yardımcılar (ör. `Score`, `score`, `respond`, `Meter`, rapor yazımı) kök dizinde kütüphane dosyasına
(`evals/patterns_core.py` gibi; kökte `main` gerekmez, `print` yok — SA sürüm 6 emsali). Davranış aynen; `run_eval.py`
< 400, yeni dosya < 400. Aynı commit'te `evals/team_bench.py` `_chief_root`'un kullanılmayan `collections`
parametresi (teslim önerisi): `ROOTS` imzası iki köke uygun biçimde sadeleşir.

### 5. Alt asistana giden sorunun ölçümde tam okunması (ai-quality)

`DelegateTool` adıma soruyu `question[:200]` ile yazar (`harness_tools.py:108`; izde gösterim için — ürün davranışı
değişmez). Ölçümün `questions` kuralı adım argümanından okuduğu için 200 karakterden sonraki varlık yanlışlıkla
"yok" sayılabilir. Çözüm ölçüm tarafında: `team_eval` sayaç taşıyıcısı (`Inflight`) alt koşunun model isteğinden
kullanıcı iletisini (soru) tam okur; `delegations` önce onu, yoksa adım argümanını kullanır. Ürün kodu değişmez.

### 6. Makefile yardım satırı (devops)

`infra/Makefile` `eval-patterns` yardımı `[path=engine|orchestrator|single|delegate]`. Hedef davranışı değişmez.

## Hazır çözüm notu (§6)

Yeni kütüphane yok. Testlerde mevcut sahte model / bağlı sistem desenleri (`test_agent_runner`, `test_mcp_write`);
ölçümde httpx transport (mevcut `Inflight`).

## Anayasa / ADR etkisi

Yok. İş 1'in düzeltmesi RM (arama kipi) TL kararına dokunursa sürüm 2'de TL'ye sorulur.

## Adımlar ve sahipler

| Adım | İş | Dosyalar | Sahip |
|---|---|---|---|
| 1a | `always` + boş ön arama kusur testi (kırmızı → tanı raporu; düzeltme yok) | `backend/tests/modules/harness/test_retrieval_router.py` ya da yeni `test_always_prefetch.py` | agent-engineer |
| 2 | Set testi eksikleri | `backend/tests/test_eval_patterns.py` | test-engineer |
| 3 | Test sırası bağımlılığı | `backend/tests/modules/harness/conftest.py` ve gerekirse saat notunu kapatan testler (`tests/modules/harness/*`) | test-engineer |
| 4 | `run_eval.py` bölme, `_chief_root` | `evals/patterns/run_eval.py`, yeni `evals/<ad>.py` (kök kütüphane), `evals/team_bench.py` | ai-quality |
| 5 | Sorunun tam okunması | `evals/team_eval.py`, `evals/team_bench.py` | ai-quality |
| 6 | Makefile yardımı | `infra/Makefile` | devops |

Kodu sahip ajan yazar; yönetici commit'ler. Sıra: 1a, 2, 3, 6 bağımsız (paralel); 4 → 5 aynı dosyalar (zincir, 4
commit'i 5'ten önce). Her adım ayrı commit, hedefli test; hat sonunda reviewer, backend tam koşusu, teslim kapısı,
PR (TL isteyince). Göç, kısıt, dağıtım etkisi yok.

## Testler

- 1a: yeni test (kırmızı beklenir); kırmızıysa `pytest.mark.xfail(strict=True, reason=…)` ile commit'lenir, sürüm 2
  düzeltmesi xfail'i kaldırır.
- 2: bozma ile iki durum (gözcü, `args`) bellekte gösterilir; mevcut set yeşil.
- 3: karışık sıra ve doğal sıra yeşil; `tests/modules/harness` tam yeşil.
- 4–5: `tests/test_evals_import.py`, `tests/test_eval_patterns.py`, `tests/test_eval_retrieval.py`, `tests/test_logging.py`;
  sahte model doğrulaması (SA'daki `scratchpad/fake_sa.py` deseni) — 200 karakteri aşan soruda beklenen varlık bulunur.
- 6: `make help | grep eval-patterns`.

## TL kararları / soruları (öneriyle)

- **K1 — iş 1'in kapsamı:** bu sürümde yalnızca kusur testi ve tanı; düzeltme kök nedenle sürüm 2 (öneri).
- **K2 — iş 5:** ölçüm tarafında düzeltme, ürün kodundaki 200 karakter gösterim sınırı değişmez (öneri).

## Sürüm notu

Sürüm 1: ilk plan.
