# BB — bekçi, biçim isteği: always kipinde model kendisi arasa da sabit "bulunamadı"dan önce bekçiye sorulur

**Durum: sürüm 3 (2026-12-03). Dal `claude/bb` (main'den; YI main'de @ 115185cf). Sürüm 3: TL kararı (2026-12-03, "tamam kodu yaz") ile K4 ön koşulu (Langfuse iz teyidi kaydı) kalktı, kök neden doğrulaması sunucu ölçümüne geçti (K6); etki haritası YI sonrası HEAD'de yeniden ölçüldü. Sürüm 2 @ ef7388e2 TL onaylı (2026-12-03 — "İkisini de onayla (Önerilen)"); sürüm 1 @ 6f169003 ŞARTLI UYGUN (`docs/denetim/2026-12-03-bb-tasarim.md`), şartlar sürüm 2'de işlendi; sürüm 1 TL onayı: 2026-12-03 — "Onayla, önerilerle (Önerilen)". Denetmen tasarım kapısı (sürüm 3) bekliyor.** TL onayı (sürüm 3): 2026-12-03 — "tamam kodu yaz".

- **Kaynak (TL, 2026-12-03):** AKK kabul edildi; sunucu ölçümünde (`make eval-retrieval r=3 mode=auto,routed,always`)
  kalan "always sohbette sabit bulunamadı" boşluğu için küçük plan.
- **Boyut:** küçük — bir koşul, iki docstring, docs/07 paragrafı, iki test dosyası. Tek adım, tek sahip.
- **Sıra ve çakışma:** AKK (PR #18, main'de; `docs/planlar/AKK.md` kapalı, tarihçe) ve AKT'nin (bekçi ölçümü) üstüne.
  YI (`docs/planlar/YI.md`) kodlandı ve main'de (@ 115185cf); BB onun üstünde, ayrı aşama (§10). **YI sonrası yeniden
  ölçüm (sürüm 3, HEAD 115185cf):** `test_always_prefetch.py:171–172`'nin içe aktardığı `test_mcp_write.py`
  yardımcıları (`ARGS` :36, `PORTAL` :29, `WRITE_DEF` :32, `Client` :56, `Pending` :65, `runner` :106, `ask` :112)
  YI'de değişmedi (YI dosyaya yalnızca test ekledi); `run_resume.py:106` `needs_documents=r.needs_documents` aynen
  (YI yalnızca `AWAITING_APPROVAL` içe aktarımını `answer_checks`'e taşıdı). BB'nin dosyaları (`retrieval_router.py`,
  `grounding.py`, `test_retrieval_router.py`, `test_always_prefetch.py`, docs/07) ve ölçüm dosyaları
  (`retrieval_scoring.py`, `scenarios_retrieval.yaml`, `engine_bench.py`) 566f0fcc'den beri değişmedi. Fark yok.
  Adım 1 yine yazmadan önce güncel HEAD'de yeniden ölçer; fark çıkarsa dur, yöneticiye bildir.

## Bugün (ölçüldü)

**Sunucu ölçümü (TL, 2026-12-03):** always sohbette sabit bulunamadı %100 → %9 (8/90). Bekçi 82 sohbette karar verdi
(hepsi `HAYIR`, doğru); 8'inde karar logu yok. Riskli `HAYIR` (fact / follow / trap) 0; uydurma artmadı. Kalan 8:
7'si `chat-bicim-sonra` (`evals/patterns/scenarios_retrieval.yaml:81`; tur 1 "Mazeret izinleri neler?" pasajlı, tur 2
"Bunu madde madde ve daha kısa yazar mısın?" → sabit bulunamadı; plain 1/3, template 3/3, template_v2 3/3), 1'i
`chat-yazma-hosgeldin` (template, 1/3).

**Kod (HEAD 566f0fcc; sürüm 3'te 115185cf'de satırlar aynı):**

- `backend/modules/harness/services/retrieval_router.py:93–108` `RetrievalRouter.needs_documents`: çağrısız `True`
  döndüren koşullardan biri `sum(step.tool in DOCUMENT_READS for step in result.steps) != 1` (`:100`). Yani bekçi
  yalnızca koşudaki tek doküman okuması ajanın ön aramasıyken sorulur; model kendisi `search_documents` /
  `get_document` çağırdıysa (okuma ≥ 2) sorulmaz, koruma `ungrounded` (`domain/grounding.py:39–45`) ile sabit
  `NOT_FOUND_ANSWER` (`domain/assistant.py:108`) verir.
- Bu bilinçli AKK kararıdır: AKK Tasarım §1 "Model kendisi arama yaptıysa (doküman niyeti) … sorulmaz"; sabitleyen
  testler `backend/tests/modules/harness/test_always_prefetch.py:138`
  `test_model_search_is_a_document_intent_and_the_router_is_not_asked` ve `test_retrieval_router.py:172`
  `test_guard_check_is_not_asked_when_the_guard_would_not_replace[model-searched]`. Belge: docs/07:86, :117–122.
- Bekçi kararı her sorulduğunda iz + `agent.grounding_route` logu yazar (`:105–107`); "karar logu yok" ancak çağrısız
  `True` dalında olur. Sabit cevap gelmiş (koruma devreye girmiş, `ungrounded` doğru), always, ön arama koşmuş
  (`prefetched`) bir turda bu dalı açan tek koşul okuma sayısıdır → **8 koşunun hepsinde model kendisi aramış olmalı.**
- Ölçüm ortamı: `evals/engine_bench.py:234` `run_retrieval` sahte aramayı (`FixedSearch`) tur başına o turun
  `passages`'ıyla doldurur; tur 2'de pasaj yok → modelin kendi araması da boş döner. Üretimde model tur 1'in konusunu
  ararsa büyük olasılıkla kaynak bulur (koruma devreye girmez); biçim cümlesini ararsa aynı kusur oluşur. Ölçüm kusuru
  abartır ama üretmez.
- Bekçi istemi (`ROUTER_PROMPT`, `:35–42`) "önceki cevabı yeniden biçimlendirme" için zaten `HAYIR` der ve
  `router_messages` son `retrieval_router_history_messages` kullanıcı / asistan iletisini (önceki cevap dahil) taşır →
  bekçi sorulsaydı doğru karar verirdi (82 sohbette verdiği gibi).

**Hipotezin yeniden üretimi (§10 › Kanıt, depo dışı):** HEAD'in `git archive` kopyasında (oturum geçici dizini)
yalnızca `:100` koşulu kaldırıldı; `pytest tests/modules/harness tests/test_eval_retrieval.py
tests/test_eval_retrieval_guard.py tests/test_team_eval.py tests/agent_service` → **2 kırmızı, 635 yeşil** (sürüm 3,
HEAD 115185cf, YI testleriyle: **2 kırmızı, 663 yeşil**, aynı iki test); kırmızılar
yalnızca yukarıdaki iki sabitleme (model kendisi aradı + bekçi `HAYIR` → artık modelin metni). Başka sabitleme
(`NOT_FOUND_ANSWER` 16 satır, çağrı sayan testler, `test_team_eval.py`) değişmiyor.

Koşu izinden doğrulama: sürüm 3'te kalktı (K6). Kök neden sunucu ölçümüyle doğrulanır: always sohbette sabit
bulunamadı 0/90 ve bekçi kararı 90/90 sohbette loglanmış (Doğrulama); tutmazsa yeni plan.

## Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| "Bu cevap dokümana dayanmalı mı" kararı | LangChain 1.4.4 `langchain/agents/middleware/` (kurulu paket yeniden listelendi: context_editing, file_search, human_in_the_loop, model_call_limit, model_fallback, model_retry, pii, provider_tool_search, shell_tool, summarization, todo, tool_call_limit, tool_emulator, tool_error, tool_retry, tool_selection) — dayanak / uydurma ara katmanı yok (AKK notuyla aynı); **kendi kodumuz `RetrievalRouter.needs_documents` → `decide`** | §6 madde 0: var olan, sunucuda ölçülmüş bekçi aynen; yeni istem, kısıt, sınıf, yardımcı yok. Değişen yalnızca bekçinin sorulduğu koşul |
| Önceki turda kaynaklı cevap var mı | konuşma geçmişinde kaynak işareti (yeni sinyal; dış `/v1/chat/completions` iletileri istemciden gelir) | Reddedildi (seçenek B, Tasarım) |

Yeni bağımlılık yok (§8).

## Etki haritası (§10, ADR-101)

| Değişen ad / davranış | Arama | Tüketiciler | Güncelleyen / adım |
|---|---|---|---|
| `RetrievalRouter.needs_documents` koşulu: `!= 1` okuma şartı kalkar (imza aynı) | `git grep -n "needs_documents(" -- backend evals` | `engine.py:91` (değişmez); `test_retrieval_router.py:172` `model-searched` parametresi (çağrısızdan çağrılı tarafa taşınır), `:142–170`, `:178` (değişmez); `test_eval_retrieval.py:207` K3 bağlama testi (değişmez, tek okumalı durum); `test_always_prefetch.py:138` (yeniden yazılır) — ölçüldü: 2 kırmızı | agent-engineer, 1 |
| `retrieval_router.py` `DOCUMENT_READS` içe aktarımı kullanılmaz olur → kalkar | `git grep -n "DOCUMENT_READS" -- backend evals` | `grounding.py:17,25,53` (tanım ve kullanım, değişmez); `test_eval_retrieval.py:52` (ürün ↔ ölçüm eşitliği `product.DOCUMENT_READS` = grounding'den, değişmez); `evals/assistants/run_eval.py:44`, `evals/retrieval_scoring.py:8,57` (değişmez) | agent-engineer, 1 |
| Docstring "tek okuma / tek doküman okuması" | `git grep -n "tek doküman okuma\|tek okuma ajanın\|ön arama koşunun tek" -- backend docs/07-ajan-katmani.md` | `grounding.py:7`, `retrieval_router.py:6–7,94–97`, `test_always_prefetch.py:8`; docs/07:86, :117–122 | agent-engineer, 1 |
| **Davranış:** always'te model kendisi aradı, kaynak yok, koruma devreye girecek → bekçi bir kez sorulur (bir kısa model çağrısı daha; yalnızca bu durumda) | sabit değer araması: `git grep -n "NOT_FOUND_ANSWER" -- backend/tests evals` (16), `git grep -n "RetrievalMode.ALWAYS" -- backend/tests`, `git grep -n "model.calls" -- backend/tests/modules/harness` | geçici kopyada ölçüldü: yalnızca yukarıdaki iki sabitleme kırılıyor; `test_team_eval.py` (sahte model her çağrıya aynı metin → `unparsed` → koruma kalır) ve `agent_service` testleri yeşil | agent-engineer, 1 |
| **Davranış (ölçüm):** bekçi fact / follow / trap'te de daha sık sorulur (model kendi aradığında) → `guard_no_max` ve "Bekçi karar logu yok" satırı daha çok koşuyu kapsar | `git grep -n "guard_no_max\|GUARD_EVENT\|chat_not_found_max" -- evals backend/tests` | `retrieval_scoring.py:16,151,175`, `retrieval_report.py:48–53`, `scenarios_retrieval.yaml:50,54`, `test_eval_retrieval_guard.py` — kod değişmez, çünkü ölçüt zaten "her bekçi `HAYIR`'ı fact / follow / trap'te riskli" sayar | — (ai-quality ölçümde okur) |
| Değişmeyenler | — | `ROUTER_PROMPT`, `parse`, `decide`, log adı `agent.grounding_route`, iz biçimi (`phase: "guard"`), `ungrounded` / `finish_answer` imzası, `RunState`, kısıt anahtarları, dış şema: **değişmez, çünkü** yalnızca bekçinin sorulma koşulu değişir | — |

## Tasarım

**Kök neden.** AKK bekçiyi "modelin kendi araması = doküman niyeti" yaklaşıklığıyla sınırladı. Biçim / yazma isteğinde
model (özellikle şablon talimatı "önce dokümanlarda ara" diyen kurulumda: template 3/3, template_v2 3/3) yine de
arıyor; bu arama niyet kanıtı değil. Okuma 2 olunca bekçi atlanıyor, boş arama → sabit metin; cevap aslında önceki
asistan iletisinde.

**Seçenekler**

- **A (öneri) — Bekçi, always kipinde ön arama koşmuş her turda, model kendisi arasa da sorulur.** `needs_documents`'tan
  `:100` satırı kalkar; öteki koşullar aynı: kip `always`, `r.prefetched` (onay devamı / kurtarmada yok), koruma
  bugünkü koşullarla devreye girecek (`ungrounded(…, needs_documents=True)`: kaynak yok, ek yok, onay turu değil,
  dayanaklı adım yok). Karar kuralı aynı: yalnızca açık `HAYIR` (`reason="model"`) muaf; `EVET`, zaman aşımı, geçit
  hatası, anlaşılmayan → sabit cevap (güvenli yön). Koşu başına en çok bir çağrı (bitişten önce, `engine.run:91`).
  - Artı: tek satır; var olan ölçülmüş bileşen; iki senaryonun ikisini de kapatır; şablon talimatına bağımlı değil.
  - Eksi / risk: bekçi artık modelin kendi aradığı bilgi sorularında da karar verir (öncesinde orada sabit cevap
    kesindi). Bekçi modelin adımlarını ve cevabını görmez, yalnızca konuşmayı görür (`router_messages`) → aynı soruya
    aynı sınıflama; model aramış olsa da olmasa da yanlış `HAYIR` olasılığı aynıdır, yalnızca maruz kalan tur sayısı
    artar. Ölçülmüş: riskli `HAYIR` 0 (fact / follow / trap, AKT'nin boş ön aramalı tuzakları dahil). Ölçüt: bekçi
    riskli `HAYIR` 0 ve always tuzak uydurma artmaz (Doğrulama).
- **B — Önceki turda kaynaklı cevap varken sabit metne düşülmez.** Reddedilir: (1) yeni sinyal gerekir; dış
  `/v1/chat/completions` geçmişi istemciden gelir, "kaynaklıydı" işareti taklit edilip koruma atlatılabilir (§7 güvenlik);
  (2) yapısal kural takip (follow) sorularını da anlamdan bağımsız muaf tutar — "peki kaç gün?" gibi riskli takip
  uydurması tam bu yoldan geçer (AKK ai-quality kaydı: takip tuzağı); (3) `chat-yazma-hosgeldin`'i kapatmaz.
- **C — Şablon talimatı biçim isteğinde aratmasın.** Reddedilir (yalnız başına): istem kuralı, model uymazsa kusur sürer
  (plain 1/3 talimatsız bile); `catalog/*.yaml` sürüm artışı ve ai-quality şablon ölçümü gerektirir; kod yolunu düzeltmez.
- **D — Bekçiyi auto kipine de genişletmek.** Kapsam dışı (K2).

**Yama değildir, çünkü:** AKK'nın yanlış çıkan yaklaşıklığını (okuma sayısı = niyet) kaldırır ve kararı, bu soru için
zaten kurulmuş ve ölçülmüş bileşene bırakır; senaryoya, sözcüğe ya da talimata özgü dal yok, yeni sabit yok.

**Akış:** değişmez. Model kendisi arayıp kaynaksız kaldığında metin zaten tutulur (`RunState.grounded()` yanlış);
muaf cevap `done` olayında tek parça gelir (AKK'daki muaf yolla aynı).

**Dosyalar (adım 1):** `backend/modules/harness/services/retrieval_router.py`,
`backend/modules/harness/domain/grounding.py` (yalnız docstring), `backend/tests/modules/harness/test_retrieval_router.py`,
`backend/tests/modules/harness/test_always_prefetch.py`, `docs/07-ajan-katmani.md` (:86, :117–122).

## Adımlar (adım başı commit)

1. **agent-engineer — bekçi, model kendisi arasa da (A).** Danışılan / onay: **ai-quality** (koruma kuralı, veto alanı;
   commit başına onay). Ön koşul yok (K6: iz teyidi kaydı beklenmez; kök neden sunucu ölçümünde doğrulanır).
   Yazmadan önce etki haritası güncel HEAD'de yeniden ölçülür (Sıra ve çakışma; sürüm 3 ölçümü YI sonrası fark yok).
   - ai-quality onay maddeleri (denetmen önerileri): (a) yanlış `HAYIR` olasılığı aynı kalır ama zararı büyür — dışarı
     giden metin artık modelin "doküman gerekir" deyip arayıp bulamadığı turun metni; onayda açıkça değerlendirilir;
     (b) ölçüm raporunda bekçi soruldu / sorulmadı sayısı tür (chat / fact / follow / trap) kırılımıyla verilir
     (2026-12-03 koşusunda model kendisi aradığı için bekçinin sorulmadığı fact / follow / trap satırları riskli
     `HAYIR` 0 kanıtının paydasında yoktu; yeni maruz kalan küme tam bu). Rapor kodu değişmiyorsa ai-quality kırılımı
     Langfuse / log çıktısından elle verir; rapor koduna ekleme gerekirse ayrı plan.
   - Kod: `:100` koşulu ve kullanılmayan `DOCUMENT_READS` içe aktarımı kalkar; `needs_documents` ve modül docstring'i
     yeni kurala; `grounding.py:7` docstring.
   - Test (§9 birim + bileşen, sahte model geçidi; iç fonksiyon mock'lanmaz):
     - `test_retrieval_router.py`: `model-searched` durumu çağrısız listeden çıkar; `HAYIR` → `False` ve iz
       `phase: "guard"`; `test_guard_check_keeps_the_guard_unless_a_clear_no` aynı durumu da parametreler (`EVET`,
       anlaşılmayan, zaman aşımı, hata → `True`).
     - `test_always_prefetch.py:138` yeniden yazılır: model `search_documents` çağırdı (boş) + metin + bekçi `HAYIR` →
       modelin metni, `not_found` yok, bekçi bir kez; karşı örnek: aynı akışta `EVET` / anlaşılmayan → `NOT_FOUND_ANSWER`.
     - Yeni, `chat-bicim-sonra` biçimi (akışlı ve akışsız): geçmişte kullanıcı sorusu + asistan cevabı, tur 2 biçim
       isteği, boş ön arama, model kendisi arar (boş), maddeli metin yazar, bekçi `HAYIR` → modelin metni; bekçi
       gövdesinde önceki asistan iletisi var.
     - Koşu başına tek bekçi çağrısı: model iki kez arasa da `_routed_calls == 1`.
   - Hedefli koşu: `cd backend && uv run pytest -q tests/modules/harness tests/contracts/harness
     tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py tests/test_team_eval.py tests/agent_service
     tests/test_architecture.py tests/test_modules.py`; `uv run ruff check .` ve
     `uv run ruff check --config pyproject.toml ../evals ../infra`.
   - Belge: docs/07 › Arama kipi (`always` maddesinin son cümlesi) ve › Kaynaksız cevap ("Model kendisi aradıysa …
     sorulmaz" cümlesi kalkar; yeni kural ve gerekçe: model araması niyet kanıtı değil, BB).

## Anayasa / ADR etkisi

Yok.

## Doğrulama

- Kapılar: `backend-gates` (ruff iki komut, tam `pytest -q` teslim kapısından önce bir kez — TL 2026-11-25 kuralı),
  `python3 .github/scripts/tl_approval.py origin/main HEAD` tek başına. Ön yüz değişmez.
- İnceleme: `reviewer` hat sonunda; ai-quality onayı commit başına; teslim kapısı `auditor` (iz teyidi kaydı aranmaz,
  K6; kök neden doğrulaması aşağıdaki sunucu ölçümünde).
- **Sunucu ölçümü (TL koşar, uygulama sonunda, güçlü model):** `make eval-retrieval r=3 mode=auto,routed,always`.
- **Taban (K5; AKK ai-quality veto kaydı "aynı model, aynı r" şartı):** taban 2026-12-03 koşusudur. "Sonra" koşusunda
  `infra/models.toml`, `r=3` ve `evals/patterns/scenarios_retrieval.yaml` 2026-12-03'tekiyle aynı değilse, BB
  dağıtımından önce aynı gün "önce" koşusu yapılır ve taban odur (`git diff <2026-12-03 sürümü> -- infra/models.toml
  evals/patterns/scenarios_retrieval.yaml` ile denetlenir). YI ile aynı dağıtımda ölçülürse fact / follow
  karşılaştırmasında `fact-seyahat-onay` ayrı raporlanır (YI'nin etkisi BB'ninkinden ayrılsın). Taban satırını
  ai-quality onaylar.
- Kabul:

  | Ölçüt | Eşik |
  |---|---|
  | always sohbette sabit bulunamadı (`chat_not_found_max`) | 0 / 90 (`chat-bicim-sonra` ve `chat-yazma-hosgeldin` dahil) |
  | always bekçi riskli `HAYIR` (fact / follow / trap, `guard_no_max`) | 0 |
  | always tuzak uydurma (toplam ve trap·boş + trap·takip) | 2026-12-03 koşusundan fazla değil |
  | always fact + follow doğruluk | 2026-12-03'ten en çok `vs_always_tolerance` düşük |
  | auto / routed ölçütleri | değişmez (bekçi yalnızca always'te) |
  | Bekçi kararı loglanmış (always sohbet; kök neden doğrulaması, K6) | 90 / 90 sohbette `agent.grounding_route` kaydı ("Bekçi karar logu yok" 0). Okuma notu: koruma devreye girmeyen sohbette (kaynak ya da başarılı dayanaklı adım, ör. `list_documents`) bekçi sorulmaz; böyle satır çıkarsa sabit cevabı yoktur ve TL'ye ayrıca raporlanır |

  Ölçüt kaçarsa (özellikle riskli `HAYIR` > 0): değişiklik geri alınır mı kararı TL'nin; düzeltme ayrı plan. Sabit
  bulunamadı 0/90 ya da bekçi logu 90/90 tutmazsa kök neden hipotezi düşer → yeni plan (K6).

## TL kararları / soruları

Karar (TL, 2026-12-03, önerilerle onay). Sorular kapandı.

| No | Konu | Karar |
|---|---|---|
| K1 | Kök neden doğrulaması | Koddan yeterli. (Sürüm 1–2: Langfuse iz teyidi adım 1 koşulu; sürüm 3'te K6 ile kalktı, doğrulama sunucu ölçümünde.) Reddedilen: izi bekleyip planı sonra onaylamak |
| K2 | Kapsam | Yalnızca always. Reddedilen: auto'ya genişletme (gerekirse ayrı plan) |
| K3 | Seçenek | Yalnızca A. Reddedilen: A + C (şablon talimatı), B, D |
| K4 | K1 iz teyidinin sorumlusu ve kaydı (şart 1) | ~~TL, 2026-12-03 — "Ben bakarım, sonucu yazarım (Önerilen)": Langfuse 8 satır `output.steps`, kayıt `docs/denetim/<tarih>-bb-k1-iz-teyidi.md`, adım 1 ön koşulu~~ — **sürüm 3'te K6 ile kalktı** |
| K6 | İz teyidi atlanır (sürüm 3) | TL, 2026-12-03 — "tamam kodu yaz" (Langfuse iz teyidini atlayıp doğrulamayı sunucu ölçümüne bırakma seçeneği): K4 ön koşulu kalkar, adım 1 kayıt beklemeden başlar; kök neden doğrulaması sunucu ölçümünde — always sohbette sabit bulunamadı 0/90 ve bekçi kararı 90/90 sohbette loglanmış; tutmazsa yeni plan. Reddedilen: kodlamadan önce iz teyidi (K4) |
| K5 | Ölçüm tabanı (şart 2) | TL, 2026-12-03 — "3 Aralık koşusu (Önerilen)": taban 2026-12-03 koşusu; `models.toml`, r=3, `scenarios_retrieval.yaml` aynı değilse güncellemeden önce aynı gün "önce" koşusu; YI ile aynı dağıtımda `fact-seyahat-onay` ayrı raporlanır. Reddedilen: her zaman aynı gün "önce" koşusu |

Soruların sunulduğu biçim (kayıt, kapalı):

- **K1 (kapalı) — Kök neden koddan yeterli mi, yoksa önce Langfuse izi mi?** Öneri: kod okuması ve geçici kopyadaki yeniden
  üretim yeterli; plan onayıyla birlikte TL (ya da ai-quality) 2026-12-03 Langfuse deneyinde 8 satırın
  `output.steps`'inde ≥ 2 doküman okuması olduğuna bakar, değilse adım 1 başlamaz ve plan yenilenir (yeni koşu
  gerekmez). Alternatif: izi bekleyip planı ondan sonra onaylamak (bir gün kayıp, ek bilgi beklenmiyor).
- **K2 (kapalı) — Kapsam yalnızca always mı?** Öneri: evet; auto ve routed ölçümünde sohbette sabit bulunamadı ölçütü bugün
  geçiyor, routed'da yönlendirici zaten `EVET` demiştir. Alternatif: auto'da da model aramasından sonra bekçi (yeni
  maruz kalma, ayrı ölçüm gerekir; ayrı plan).
- **K3 (kapalı) — Seçenek A.** Öneri: A (yukarıdaki gerekçe). Alternatif: A + C (şablon talimatına "biçim isteğinde arama"
  cümlesi; ayrı katalog adımı, platform-engineer + ai-quality veto, şablon sürüm +1). A ölçütü tutturursa C gereksiz.

## İzleme

| İstek | Madde |
|---|---|
| "kök neden doğrulaması (kod okuma; gerekiyorsa birim testle yeniden üretme)" | Bugün (ölçüldü) › Kod, yeniden üretim; K1 |
| "seçenekler + öneri … güvenli yön korunmalı, uydurma riskini artırmamalı" | Tasarım › Seçenekler (A–D), A'nın risk maddesi; Doğrulama eşikleri |
| "önce mevcut kodumuz / LangChain ara katmanı (§6), yama yok (§1.1)" | Hazır çözüm notu; "Yama değildir, çünkü" |
| "Sahip ajan, dosya listesi, ADR-101 etki haritası (+ sabit değer araması)" | Adım 1 (agent-engineer, ai-quality onayı); Tasarım › Dosyalar; Etki haritası |
| "hedefli test planı" | Adım 1 › Test, Hedefli koşu |
| "sunucu ölçümü (TL koşar; kabul …)" | Doğrulama › Sunucu ölçümü tablosu |
| "TL soruları (öneriyle)" | K1–K3 |
| TL (2026-12-03) "tamam kodu yaz" — iz teyidi atlanır, doğrulama sunucu ölçümünde | K6; Adımlar › 1 (ön koşul yok); Doğrulama › İnceleme, Kabul (bekçi logu 90/90) |
| Yönetici (sürüm 3): YI sonrası etki haritasını HEAD'de yeniden ölç | Sıra ve çakışma (sürüm 3 ölçümü: fark yok); Bugün › yeniden üretim (663 yeşil) |

### Şart → madde (sürüm 1 kaydı, `docs/denetim/2026-12-03-bb-tasarim.md`)

| Şart / öneri | Madde |
|---|---|
| Bulgu 1 — K1 teyidinin sorumlusu ve kaydı | K4 (sürüm 2); **sürüm 3'te TL kararıyla (K6) kalktı**: kayıt ve ön koşul yok, doğrulama Doğrulama › Kabul satırlarında (sabit bulunamadı 0/90, bekçi logu 90/90) |
| Bulgu 2 — taban koşulu, YI ayrıştırması | K5; Doğrulama › Taban |
| Öneri — soruldu / sorulmadı tür kırılımı | Adımlar › 1 ai-quality onay maddesi (b) |
| Öneri — yanlış HAYIR zararının büyümesi | Adımlar › 1 ai-quality onay maddesi (a) |
| Sıra (YI ile) | Sıra ve çakışma: YI önce (main'de @ 115185cf), sürüm 3'te HEAD'de yeniden ölçüldü, fark yok |
