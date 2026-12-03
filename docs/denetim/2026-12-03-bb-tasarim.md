PLAN SÜRÜMÜ: `6f169003a598e8a670f9a4b823706da430ca3b53` — `docs/planlar/BB.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Tasarım doğru. Mevcut ölçülmüş bekçi kullanılıyor, güvenli yön korunuyor, etki haritası tam ve kırmızı test iddiası yeniden ölçüldü (yama yok, §6 madde 0 tutuyor). Ancak iki şey yazılı değil: K1 ön koşulunun kimin tarafından, nereye kaydedileceği ve sunucu ölçümünün taban koşulu. Bu ikisi plana işlenip TL'ye gösterilmeden kod izni yok.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 (kanıt ve kayıt; teslim kapısı ölçümü)] docs/planlar/BB.md › TL kararları K1 satırı ve "Bugün › Koşu izinden doğrulama" — K1 ön koşulu kod adımını kilitliyor, ama kaydı belirsiz.
   - Sorun: "8 satırın `output.steps`'inde ≥ 2 doküman okuması yoksa adım 1 başlamaz" deniyor. Teyidi kimin yapacağı karar tablosunda yazmıyor; soru metninde "TL (ya da ai-quality)" diye geçiyor. Sonucun nereye yazılacağı da belli değil.
   - Sonucu plana yazmak plan SHA'sını değiştirir. Bu da bu kararı düşürür, teslim kapısında `git diff <plan SHA> -- <plan>` boş çıkmaz. Kayıt yoksa teslim kapısı K1'in karşılandığını doğrulayamaz.
   - Kilit mantıklı. Kök neden eleme yoluyla çıkarılmış: `NOT_FOUND_ANSWER`'ı üreten tek yer `run_result.py:150`. `agent.grounding_route` logu yalnızca `retrieval_router.py:104–107` dalında yazılıyor. `prefetched` yalnızca `run_prepare.py:156`'da doğru oluyor. Bunlar koddan doğrulandı. İz teyidi bu çıkarımın tek doğrudan kanıtı.
   - Düzeltme: K1'e sorumluyu yaz (TL ya da ai-quality, birini seç). Sonucu yönetici `docs/denetim/<tarih>-bb-k1-iz-teyidi.md` kaydına yazsın; içeriği: deney adı, 8 satır, her birinde okuma sayısı. Adım 1 commit iletisi bu kayda başvursun. Teslim kapısı bu kaydı arar. Teyit tutmazsa plan yenilenir (planda yazdığı gibi).

2. [ANAYASA §11 ai-quality veto alanı, §13 RAG; `docs/denetim/2026-12-02-akk-ai-quality-veto.md` "Ek koşul"] docs/planlar/BB.md › Doğrulama tablosu — taban koşulu yazılı değil.
   - Sorun: Kabul eşikleri "2026-12-03 koşusundan fazla değil / en çok `vs_always_tolerance` düşük" diye konmuş. AKK veto kaydı şunu şart koşmuştu: "önce ve sonra koşuları aynı gün, aynı model sürümüyle (`infra/models.toml` aynı) ve aynı r ile koşulmalı". BB'nin "sonra" koşusu başka bir gün yapılacak. Bu kayıt BB'nin taban koşusu için ne bir eşdeğerlik koşulu koyuyor ne de yeni bir "önce" koşusu istiyor.
   - Aynı dalda YI de retrieval always ölçümünü etkiliyor (`fact-seyahat-onay`). Aynı dağıtımla ölçülürse fact doğruluk farkının hangi plandan geldiği ayrılamaz.
   - Düzeltme: Doğrulama'ya bir taban satırı ekle. Seçenek (a): taban 2026-12-03 koşusu; `models.toml`, r=3 ve `scenarios_retrieval.yaml` aynı olmalı, değilse "önce" koşusu aynı gün yeniden yapılır. Seçenek (b): her zaman aynı gün "önce" koşusu. YI ile birlikte dağıtılırsa fact/follow karşılaştırmasında `fact-seyahat-onay` ayrı raporlansın. Taban koşulu ai-quality'nin onaylayacağı satırdır.

Doğrulanan ve sorun bulunmayan maddeler (bulgu değil, kayıt için):
- **Güvenli yön (§1.1, AKK veto):**
  - `parse` (`retrieval_router.py:53–59`) yalnızca ilk kelime tam olarak HAYIR ise `search=False` döner. `decide` zaman aşımında ve `AppError`'da `True` döner (`:126–131`). Kaldırılan yalnızca `:100` satırı; öteki koşullar yerinde: always, `prefetched`, `ungrounded(..., needs_documents=True)`.
  - Bekçinin girdisi model aramış olsa da olmasa da aynı. `router_messages` (`:62–70`) araç iletilerini, ajanın adımlarını ve `hisar_injected` iletileri almaz. Bu yüzden planın "aynı konuşmaya aynı sınıflama, yalnızca maruz kalan tur artar" iddiası doğru.
  - Koşu başına tek çağrı: tek çağıran `engine.py:91`.
- **Yetenek iddiası (§6):** kurulu LangChain 1.4.4, `langchain/agents/middleware/` listelendi. Dayanak ya da uydurma ara katmanı yok. Planın listesinde yalnızca `internal_call_transformer` eksik; konuyla ilgisiz.
- **Yeniden üretim iddiası:** HEAD'in geçici kopyasında yalnızca `:100` satırı kaldırıldı. `test_retrieval_router.py`, `test_always_prefetch.py`, `test_grounding.py`, `test_eval_retrieval.py` ve `test_eval_retrieval_guard.py` koşuldu: 2 başarısız, 100 başarılı. Kırmızılar planda adı geçen iki sabitleme: `[model-searched]` ve `test_model_search_is_a_document_intent_and_the_router_is_not_asked`. Kopya silindi.
- **Etki haritası (§10, ADR-101), `git grep` ile yeniden ölçüldü:**
  - `DOCUMENT_READS`: `grounding.py:17,25,53`, `retrieval_router.py:23,100`, `test_eval_retrieval.py:52`, `evals/assistants/run_eval.py:44,113`, `evals/retrieval_scoring.py:8,57`. Liste eksiksiz; yalnızca `retrieval_router` içe aktarımı kalkıyor.
  - `needs_documents(` tüketicileri: `engine.py:91`, `test_retrieval_router.py:144,160,174,181`, `test_eval_retrieval.py:207`. Hepsi planda.
  - Kural metni: `grounding.py:7`, `retrieval_router.py:6–7,95`, `test_always_prefetch.py:8,139`, docs/07:86,117–122. Hepsi planın dosya listesinde.
  - `run_layers.py:159` yorumu ("adım modelin kendi aramasından ayırt edilmez") doğru kalıyor.
  - Taşıma yok; kalıcı ad değişmiyor.
- **AKK sabitleme testlerinin değişimi:** bilinçli ve gerekçeli (AKK Tasarım §1'deki yaklaşıklık kaldırılıyor). Karşı örnekler korunuyor: EVET, anlaşılmayan cevap, zaman aşımı ve hata dört parametrede; uçtan uca `EVET` / anlaşılmayan → `NOT_FOUND_ANSWER`. Muafiyet kapsamı AKK veto kaydının sabitlediği koşulu genişlettiği için commit başına ai-quality onayı şart; planda var.
- **Test planı (§9):** birim ve bileşen testleri sahte model geçidiyle yazılıyor, iç fonksiyon mock'lanmıyor. Akışlı ve akışsız yol var, tek çağrı sayacı var, E2E yok. Hedefli koşu listesi uygun.
- **Kapsam:** yalnızca always (K2). Yığın, sözleşme, dış şema, göç ve kısıt anahtarı değişmiyor.

YI ile çakışma ve sıra önerisi:
- **Dosya kesişimi yok:**
  - BB: `retrieval_router.py`, `grounding.py`, `test_retrieval_router.py`, `test_always_prefetch.py`, docs/07.
  - YI: `harness.py`, `run_graph.py`, `run_resume.py`, yeni `answer_checks.py`, `dependencies.py`, `test_reliability.py`, `test_mcp_write.py`, `problems.ts`, `evals/`, docs/19.
  - Görevde adı geçen `harness.py`, `run_graph.py` ve test dosyalarına BB dokunmuyor.
- **Dolaylı bağ 1 (testler):** `test_always_prefetch.py:171–172`, YI'nin değiştireceği `test_mcp_write.py` yardımcılarını içe aktarıyor: `ARGS`, `PORTAL`, `WRITE_DEF`, `Client`, `Pending`, `ask`, `runner`. Bu yardımcıların imzası değişirse BB'nin testi kırılır. Bu YI'nin etki haritası konusu; BB'yi bloklamaz.
- **Dolaylı bağ 2 (davranış):** `run_resume.py:106` `r.needs_documents`'ı geçiriyor; YI bu dosyaya dokunuyor, satırın aynen kalması gerekir.
- **Sıra:** iki plan aynı sahibin (agent-engineer) ve iki ayrı aşama. §10'a göre aynı anda tek aşama kodu yazılır; paralel çalışmak için yazılı TL istisnası gerekir. Öneri sırayla yapmak:
  - K1 teyidi hazırsa önce BB (tek adım), sonra YI.
  - K1 bekliyorsa önce YI.
  - Her durumda ikinci plan, birincinin commit'lerinin üstünde etki haritasını HEAD'de yeniden ölçer.
  - Sunucu ölçümü ayrı yapılmalı ya da yukarıdaki 2. bulgudaki gibi ayrıştırılmalı.

Şartların durumu (önceki kayıt varsa): ilk kayıt.

ÖNERİLER (karar etkilemez):
- "Ölçülmüş: riskli HAYIR 0 (fact / follow / trap …)" iddiasının paydası verilmemiş. 2026-12-03 koşusunda, model kendisi aradığı için bekçinin hiç sorulmadığı fact/follow/trap satırları bu kanıtın dışında. Planın yeni maruz kaldığı küme tam bu satırlar. Kabul ölçütü `guard_no_max = 0` bunu sonradan ölçüyor; raporda "bekçi soruldu / sorulmadı" sayısının tür kırılımıyla verilmesi kanıtı güçlendirir.
- Uydurma riski: bekçi yanlış HAYIR dediğinde dışarı giden metin, artık modelin "doküman gerekir" deyip arayıp bulamadığı turun metni. Yanlış HAYIR olasılığı aynı kalıyor, ama bu olursa zararı daha büyük. ai-quality onayında bu açıkça değerlendirilmeli.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/BB.md
- /Users/salihyakici/Documents/hisar/docs/planlar/YI.md
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/grounding.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/engine.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_prepare.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_result.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_retrieval_router.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_always_prefetch.py
- /Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akk-ai-quality-veto.md
