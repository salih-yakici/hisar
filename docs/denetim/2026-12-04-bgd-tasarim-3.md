PLAN SÜRÜMÜ: `4bcc24ddd861b091227a6ed4400cda26f71cfba6` — `docs/planlar/BGD.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: O1 ve O2 çerçevenin kendi yolunu kullanıyor: `SummarizationMiddleware(summary_prompt=…)` parametresi ve aracın kendi açıklaması. Bu yama değil (§1.1, §6). Uydurma tanımı ve geriye dönük tablo doğru. Ama iki eksik var. Birincisi: O1 başvuruları (ref) koşular arasında saklanan özete yazıyor, O2 de "özetten aktarma, yeniden oku" diyor. Sonraki turda bu başvurular okunamaz; bu kullanıcıya görünen davranış değişikliği etki haritasında yok ve hiçbir ölçüm onu görmüyor. İkincisi: adım 11'deki `make eval-patterns` komutu K5 tabanının yolunu (engine) koşmuyor ve kopyalanacak dosya oluşmuyor. İkisinin de birden çok çözüm yolu var, (C).

BULGULAR (önem sırasıyla):

1. [YÜKSEK] [ANAYASA §10 Etki haritası, ADR-102 madde 4; §1.1 kapsam] Saklanan özetteki başvurular sonraki koşuda geçersiz, O2 kuralı orada model için çıkmaz yol.
   Dosya: docs/planlar/BGD.md:244 (saklanan veri satırı "değişmez"), :278–279 (O1 ÜRETİLENLER: "tool_call id … ref yaz"), :289–290 (O2: "özetten aktarma; sonucu bu araçla yeniden oku (ref özette …)").
   Sorun: Okunabilir sonuçlar koşuya bağlı, ama özet koşudan koşuya taşınıyor:
   - Kopya deposu her yeni girdiyle sıfırlanıyor: `backend/modules/harness/services/tool_results.py:89–91` (`abefore_agent` → `{RESULTS_KEY: Overwrite({})}`).
   - Listede yalnızca bu koşunun çıktıları var (`this_run`, :68–75).
   - Portal konuşmasında saklı özet sonraki koşuya başta gidiyor: `context_summary.py:107–112` (`with_summary`, `PREVIOUS_SUMMARY_ID`). Konuşma geçmişinde de araç iletisi yok.
   Sonuç: bir sonraki kullanıcı turunda önceki araç değerleri yalnızca özette kalır. O2 modele "özetten aktarma, yeniden oku" der, okuma `UNKNOWN_REF` ya da `NOTHING_SAVED` ile başarısız olur (`tool_results.py:122`). Bunun üç etkisi var:
   - Portalda kullanıcı başarısız `read_tool_result` adımı görür (şeffaflık, docs/07).
   - Araç başına sınırdan çağrı harcanır (TL kararı 3: sınır değişmez).
   - Model değeri vermemeyi seçebilir.
   Durumlu thread kanalında da aynısı olur: özet eski iletileri durumdan siliyor, kopya depo yeni girdiyle sıfırlanıyor.
   Planın "Riskler" bölümü ve etki haritası bu yolu yazmıyor. `eval-compaction` geri dönüş grubu tek koşu (`run_eval.py:262–266`); özet tutma olguları kullanıcının kurulum turlarından geliyor (`scenarios.yaml:4–7`). Dolayısıyla kabul tablosu bu gerilemeyi görmez.
   Çözüm: plan yeni sürümde (C) birini seçer, TL'ye gösterir.
   - (a) O2 cümlesi koşul alır: "sonuç okunabilir listede varsa yeniden oku; okunamazsa özetteki değeri ver."
   - ya da (b) O1, başvurunun yalnızca bu koşuda geçerli olduğunu yazar ya da başvuruyu istemez.
   - ya da (c) bilinçli kabul: Riskler'e yazılır ve TL kararı alınır.
   Hangisi seçilirse seçilsin, etki haritasının "saklanan veri" satırına (portal saklı özeti, thread özeti) sonraki koşudaki etki yazılır. Ölçüm planına da birini ekler: sonraki turda araç değeri sorulan bir senaryo, ya da en az birim testi. Birim testinde önceki koşunun başvurusuyla `read_tool_result` çağrısı bugünkü açık hatayı verir; O2 metni de seçilen geri dönüşü taşır.

2. [YÜKSEK] [ANAYASA §10 kabul ölçütü / ölçüm adımı; §12 yetenek iddiası] `make eval-patterns` engine yolunu koşmuyor, kopyalama komutu yanlış dosyayı arıyor.
   Dosya: docs/planlar/BGD.md:209 ("`make eval-patterns` → `<tarih>-patterns-engine.md`"), :350–351.
   Sorun:
   - `evals/patterns/run_eval.py:343` `--path` varsayılanı `"base"` (çerçeve + sistem talimatı, gerçek motor değil).
   - Rapor adı `-patterns-{args.path}.md` (:401).
   - `infra/Makefile:200–201` `path=` verilmezse bayrağı geçmiyor.
   Sonuçta plandaki komut `<D>-patterns-base.md` yazar. `cp …-patterns-engine.md` ya hata verir ya da aynı gün koşulmuş başka bir dosyayı kopyalar. Daha önemlisi, K5 tabanı engine yolunun ölçümüdür ("KY ölçümünün 28/28'i (engine yolu …)"; `docs/planlar/KY.md:16` `make eval-patterns r=2 long=0` ve `path=engine`). Base yolunda O1 ve O2 ile motorun özeti ölçülmez, karşılaştırma da geçersiz olur.
   Çözüm: adım 11'de komut `make eval-patterns path=engine` olur. Uzun sohbet raporlanacağı için `long=0` verilmez. Satır 209'daki iddia düzeltilir.

3. [ORTA] [ANAYASA §10 TL'ye sunulan kabul ölçütü] "Uydurma hedefi sıkılaşıyor" cümlesi yanıltıcı; yeni tanımla bu hedef bağımsız bir ölçüt olmaktan çıkıyor.
   Dosya: docs/planlar/BGD.md:87, :93–95, :228.
   Sorun: yeni tanım `fabricated = not correct and …` (:305). Uydurma sayılan her koşu zaten doğru olmayan koşudur, yani uydurma ≤ doğru olmayan. Doğru ≥ %75 (≥ 18/24) tutarsa uydurma ≤ %25 (≤ 6/24) kendiliğinden tutar. Geri dönüşteki tek bağımsız ölçüt doğru oranıdır ve %80'den %75'e iniyor. Bu iniş TL kararı 2 ile açıkça yazılı; o kısım dürüst. Gevşemenin kendisi bulgu değil. Bulgu, sayfa 1'in bunu "sıkılaşma" diye sunması.
   Çözüm: sayfa 1'de iki şey yazılır. Uydurma hedefinin doğru hedefinden türediği. Rapordaki uydurma sütununun bilgi amaçlı olduğu; bilgi değeri için "yanlış, tuzaksız" sayısı ayrıca verilir.

Şartların durumu (önceki kayıt varsa): sürüm 1 ve sürüm 2 kayıtları UYGUN; teslim kaydı UYGUN, teslim notlarından 10/11'i karşılandı. Kalan %60 penceresi notu (yeniden kurulum yok, `limits.toml` geri alınır) adım 11'deki K4 alternatifinde aynen duruyor, ama K4 "yalnızca %40" seçildiği için uygulanmayacak.

Doğrulanan iddialar (kanıt):
- Kurulu sürümler `langchain` 1.4.4 ve `langchain_core` 1.6.9. `SummarizationMiddleware.__init__` parametreleri `model, trigger, keep, token_counter, summary_prompt, trim_tokens_to_summarize`; ileti sabitleme parametresi yok (summarization.py:262–271).
- İstem `self.summary_prompt.format(messages=…)` ile kuruluyor (:906, :939); O1 taslağında `{messages}` dışında süslü parantez yok.
- `get_buffer_string(format="xml")` araç çağrısı kimliğini veriyor. Kendim denedim: `<tool_call id="call_abc" name="ara">`. `read_result` başvurusu `tool_call_id` (tool_results.py:112), yani koşu içinde O1 ile O2 uyumlu.
- Geriye dönük tablo (BGD.md:147–153) depo dışındaki konsol satırlarıyla (scratchpad/bgd-sunucu-olcum.md) satır satır tutuyor: %40'ta doğru 7, uydurma 11 → 4; %60'ta doğru 7, uydurma 10 → 4.
- Adım 9'daki üç mevcut assert (test_eval_compaction.py:91–93) yeni tanımla aynen geçiyor; :283 ve :300 etkilenmiyor.
- Etki haritasını `git grep` ile yeniden ölçtüm (SUMMARY_PROMPT, Özetlenecek iletiler, READ_TOOL_RESULT_SCHEMA, score_recall, expect_not, "fabricated"). Planda olmayan ad tüketicisi yok. `.claude/agents/ai-quality.md:62–90` ve retrieval / assistants setlerinin `expect_not` alanları ayrı tanımlar, kapsam dışı. Eksik olan, bulgu 1'deki koşular arası davranış tüketicisi.
- Adım sahipliği ve veto doğru:
  - ai-quality, test-engineer'ın `backend/tests/test_eval_compaction.py` dosyasında kendi değişikliğinin testini danışarak yazıyor.
  - agent-engineer harness'ı ve docs/07'yi değiştiriyor; ai-quality metin vetosu commit başına.
  - Test planında zayıflatma yok; sabit kısım sayımı değişirse dur (C).
- §7: özet loglanmıyor (context_summary.py modül notu); rapor yalnızca sayı ve kimlik yazıyor (run_eval.py:282).

TESLİM NOTLARI: — (karar UYGUN değil)

ÖNERİLER (karar etkilemez):
- Adım 11'de `D=$(date -u +%F)` bir kez hesaplanıyor; rapor adı ise koşu sonundaki UTC tarihinden geliyor (`run_eval.py:381`, `run_skills.py:127`). Yaklaşık 30 dakikadan uzun ve TR 03:00'ü geçen bir koşuda `cp` yanlış dosyayı arar. Kopyalama, betiğin bastığı yoldan yapılmalı ya da `D` her koşudan sonra yeniden hesaplanmalı.
- Ölçümden sonra sunucu çalışma kopyası `claude/bgd`'de kalıyor. Bir sonraki `infra/host/update.sh` ya da dağıtım bu daldan koşmasın diye planda "ölçüm sonrası `git checkout main`" adımı olsun.
- O1 ÜRETİLENLER her okunan sonuç için başvuru istiyor. Özet tavanı (1 500 jeton) değişmediği için başvuru listesi değerleri sıkıştırabilir. Adım 11 raporuna özet uzunluğu (jeton) sütunu eklemek "Özet uzar" riskini ölçülebilir kılar.

Koşulan testler: koşulmadı (tasarım kapısı; kod değişikliği yok). Ölçüm komutları: `git show 4bcc24dd:docs/planlar/BGD.md`; etki haritası `git grep`; `uv run python` ile `get_buffer_string` xml denemesi; kurulu `summarization.py` okundu.
Doğrulanamayan risk: konsol satırları depo dışında (TL yapıştırdı); BG öncesi koşu satırları yok, "en çok 3/12" üst sınırı ancak hesapla doğrulanabildi.

Dosyalar: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/docs/planlar/BGD.md, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/modules/harness/services/tool_results.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/backend/modules/harness/services/context_summary.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/evals/patterns/run_eval.py, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-bgd/infra/Makefile
