PLAN SÜRÜMÜ: `0c179c54c0813c0c0c5ea2ce5da6f1f5d80ca791` — `docs/planlar/AKK.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Koruma muafiyeti yapısal bir çözüm, yama değil. Kararı var olan, ölçülmüş `RetrievalRouter.decide` veriyor; LangChain 1.4.4 iddiası doğru; yeni teknoloji, kısıt ve göç yok; mevcut asistanların kipi değişmiyor. Etki haritasında iki tüketici eksik. Birincisi: plan, always yolunda koşu izine yeni bir `route` olayı yazıyor; bu olay `runs.timeline` sütununa kaydediliyor ve koşu detayı ucu (`GET /usage/runs/{id}`) bu olayı doğrulayamayıp 500 veriyor. İkincisi: studio'da eskiyen bir yorum. Ayrıca koruma bayrağının varsayılan değeri ve değerlendirme etiketi düzeltilmeli. Şartlar plana işlenip TL'ye gösterilmeden kod yok.

BULGULAR (önem sırasıyla):

1. [ANAYASA §10 › Etki haritası (ADR-101); §13] Yeni koşu izi olayının tüketicisi eksik ve bu olay koşu detayı ucunu kırıyor.
   - Yer: `backend/apps/portal_api/api/views/usage.py:146`, `backend/apps/portal_api/api/views/schemas.py:214`.
   - Sorun: Plan, koruma yolunda `trace_event(r.result, "route", {"phase": "guard", …})` yazıyor (Tasarım §1 › Gözlem). Haritada "ön yüzde `"route"` izi okuyan yok" deniyor, ama arka uçta bir okuyucu var. `result.trace` → `RunRecord.timeline` (`agent_runner.py:297`) → `runs.timeline` jsonb (`pg_run_log.py:51`) → `run_detail` içinde `RunEventOut(**e)`. `RunEventOut.k` ise `Literal["model", "tool", "retry", "fallback"]`.
   - Kanıt: `uv run python -c "RunEventOut(**{'k':'route','search':True,'reason':'model'})"` → `literal_error: Input should be 'model', 'tool', 'retry' or 'fallback'`. Sonuç: o koşunun detay ekranı 500 verir.
   - Hata eski: routed kipi (RM, `retrieval_router.py:83`) bugün aynı olayı yazıyor; hiçbir test koşu detayını `route` olayıyla okumuyor. AKK bu olayı always kipine de taşıyor. Anahtarı olmayan bütün mevcut asistanlar always kipinde olduğu için etkilenen kitle en büyüğü olur.
   - Düzeltme: plana TL'nin seçeceği iki yoldan biri yazılır.
     - (a) Koruma yolunda koşu izi yazılmaz, yalnızca `agent.grounding_route` logu kalır. Routed kipindeki eski hata TL'ye ayrı iş olarak raporlanır.
     - (b) Önerilen: platform-engineer adımı. `RunEventOut.k`'ye `"route"` değeri ve isteğe bağlı `search` / `phase` alanları eklenir (`T | None = None`, ADR-098 ek 2 / ek 3 sırası). Ön yüzde `run-timeline.tsx` etiketi frontend-engineer adımı olur. Koşu detayının `route` olayıyla 200 döndüğü bir test yazılır (`tests/portal_api/api/` altında, hedefli koşuya da eklenir). Bu yol RM'den kalan hatayı da kapatır.

2. [ANAYASA §10 › Etki haritası] "RM adım 10" araması yalnızca `docs` ile sınırlanmış; arka uçtaki bir tüketici dışarıda kalmış.
   - Yer: `backend/modules/studio/contract/definition.py:53`.
   - Kanıt: `git grep -n "RM adım 10" -- backend` → `definition.py:53 # … routed'a geçiş sunucu ölçümünden sonra (RM adım 10).` Plan `definition.py`'yi "değişmez" sayıyor.
   - Sorun: Plan K4'ü auto yönünde karara bağlıyor; bu yorum yanlış hâle geliyor.
   - Düzeltme: yorum güncellemesi 4. adıma eklenir (platform-engineer). Arama komutu `-- docs backend frontend/src` olarak genişletilir.

3. [ANAYASA §4.2.2, §1.1 madde 3] `needs_documents: bool = True` varsayılanı, aynı kuralın iki çağıranını sessizce ayırıyor.
   - Yer: Etki haritası satır 1–3; `run_layers.py:166`.
   - Sorun: `grounding.py` docstring'i "Akış ve son cevap aynı kararı buradan alır" diyor. Plan ise `RunState.grounded()` için "varsayılanla değişmez" diyor; `r.needs_documents` alanı eklenmesine rağmen akış bu alanı geçmiyor. Bugün zamanlama yüzünden zararsız (karar `invoke`'tan sonra veriliyor), ama varsayılan değer kuralın girdisini örtük kılıyor.
   - Düzeltme: `ungrounded` ve `finish_answer` içinde parametre yalnızca anahtar sözcükle verilir (`*` sonrası; FBT001/FBT002 dışı) ve varsayılanı olmaz. Üretim kodundaki iki çağıran da açıkça geçer: `grounded()` → `needs_documents=self.needs_documents`, `run_resume.finish` → `r.needs_documents`. Testler açık değer verir.

4. [ANAYASA §4.2.6 (varsayılanla örtülen hata)] Değerlendirme raporu bilerek yanlış kip etiketi yazmaya devam ediyor.
   - Yer: `evals/assistants/run_eval.py:40–41`.
   - Sorun: Plan, etiketsiz koşuda "always" etiketinin yanlış olacağını kendisi yazıyor (`eval-<şablon>` artık auto kuruluyor), ama 5. adım yalnızca uyarı metnini değiştiriyor; `DEFAULT_MODE = "always"` kalıyor. Rapor auto kipindeki asistanı always olarak kaydeder.
   - Önceki TL kararı ("Etiket yoksa always say", 2026-11-24) bu değişiklikle dayanağını yitiriyor.
   - Düzeltme: TL'ye K8 olarak sorulur: `DEFAULT_MODE` auto olsun mu, `--mode` zorunlu olsun mu, yoksa kip asistanın tanımından mı okunsun? Seçilen yol 5. adıma yazılır (ai-quality).

5. [team-workflow › Yönetici: aynı dosya aynı anda iki ajana verilmez] docs/03'e iki adım dokunuyor, sıraları yazılı değil.
   - Durum: 2. adım (public-api-engineer, :2255) ve 4. adım (platform-engineer, :575–580) aynı dosyada. Planda "2, 1'den sonra" ve "4, 1'den sonra" var; 2 ile 4 arasında sıra yok.
   - Düzeltme: sıra 1 → 2 → 4 (ya da 2 ile 4 ardışık) olarak yazılır.

6. [ANAYASA §9, §13] Hedefli test listesi koşu detayı yolunu kapsamıyor.
   - Durum: 1. adımın hedefli koşusunda `tests/portal_api` yok.
   - Düzeltme: 1. bulguda (b) seçilirse koşu detayı testi ve dosyası ilgili adımın hedefli komutuna eklenir.

7. [ANAYASA §10 › Etki haritası] Yönlendiricinin motora nasıl bağlanacağı belirsiz.
   - Yer: Tasarım §1 › Yer.
   - Sorun: `RetrievalRouter` bugün yalnızca `RunPreparation` kurucusuna satır içinde veriliyor (`engine.py:67`). Motorda bu nesneye bir başvuru yok.
   - Düzeltme: planda yer adı verilir; motor alanı ya da `RunPreparation` yöntemi. Ikinci bir `RetrievalRouter` örneği kurulmaz. Hafif yol satırı ile yazılır.

Doğrulanan, sorun bulunmayanlar:
- §6 / LangChain iddiası: kurulu `langchain 1.4.4`'ün `agents/middleware/` dizininde dayanak ya da uydurma ara katmanı yok (dizin listelendi).
- §6 madde 0: `RetrievalRouter.decide` yeniden kullanılıyor (`retrieval_router.py:88–111`); aynı istem, aynı kısıtlar (`retrieval_router_timeout_s`, `retrieval_router_history_messages`), aynı güvenli yön. İkinci kopya yok.
- §1.1: muafiyetin koşulu kök nedene bağlı. `prefetch` adımı modelin kendi aramasından ayırt edilmiyor (`tool_setup.py:263`) ve `searched()` (`grounding.py:21–23`) bu yüzden doğru dönüyor. Sözcük listesi ya da senaryoya özel dal yok. "Yama değildir" gerekçesi doğru.
- Kurtarılan koşuda ve onay devamında ön arama zaten koşmuyor (`run_prepare.py:148`), dolayısıyla `prefetched` false kalır.
- Akış: muaf cevap tek parça gidiyor. Yetkili `answer` alanı `done` olayında taşınıyor (`run_stream.py:58–59, 85–86`); ön aramadan sonra `grounded()` false olduğu için metin tutuluyor (`run_layers.py:166, 213–219`).
- §7 değişmezleri: yönlendirici modeli rol adıyla çağırıyor (`self._model_name(r.assistant.model)`). Yeni log `agent.grounding_route` içeriksiz (`mode`, `search`, `reason`). Kullanım kuruma yazılıyor (`add_usage`). Yeni kısıt yok.
- §8: yeni bağımlılık ya da teknoloji yok.
- Göçsüz şema ve mevcut asistanlar: `DEFAULT_RETRIEVAL_MODE` sabit kalıyor. Bunu `test_retrieval_mode.py:27–29` ve `contracts/studio/test_definitions.py:160` sabitliyor. Yeni yol ayrıca kapsanıyor: `auto` varsayılan dışı değer olduğu için sözlüğe yazılıyor (`test_retrieval_mode.py:48–49`); `parse_template` YAML'daki kipi kabul ediyor (`:91–110`).
- Ön yüz tüketicileri: `DEFAULT_RETRIEVAL_MODE`, `RECOMMENDED_RETRIEVAL_MODE` ve test dosyalarındaki `"always"` aramaları planla örtüşüyor (`retrieval-card.test.tsx:94–106, 122–123`, `wizard-values.test.ts:11, 22`, `lifecycle.test.ts`; sonuncusu değişmez).
- Şablonlar: `search_documents` taşıyan beş şablon ve sürümleri doğru. Yerleşik şablonlar dosyadan okunuyor. Şablondan asistan kuran başka betik yok.
- Dış API (K7): ADR-099 madde 2 duyurusu kod, durum, değer kümesi ve alan adı için geçerli; `metadata.not_found`'un gelme koşulu bu kapsamda değil. docs/03:2255 adımı public-api-engineer'da.
- ADR gerekmiyor (§10 ADR listesinde karşılığı yok).
- ai-quality veto alanları adımlarda var: 1. adımda danışma, 4. adımda catalog onayı, 5. adım onun sahipliğinde.
- Test planı §9'a uygun (birim, sahte model ve sahte port); E2E yok.

Şartların durumu: önceki kayıt yok.

ÖNERİLER (karar etkilemez):
- 1. bulgudaki eski hata (routed koşularında koşu detayı 500) üretimde de olabilir. Sunucuda routed asistan varsa TL'ye ayrıca bildirilmeli.
- public-api-engineer, 2. adımda `metadata.not_found` anlamının daraldığını ve ADR-099 madde 2 duyurusunun gerekmediğini kendi sözüyle commit iletisine yazarsa yetki izi açık olur (§11 Yetki).
- Etki haritası yükü gözlemi (davranış değişikliğinde arama sözcüğü addan değil sabit değerden çıkıyor) yerinde. Bu denetimde de eksik tüketici, koşu izi olayının kaydedilen veriye geçtiği yerden çıktı. "Saklanan iz / jsonb alanı" satırının ADR-101 örneğine eklenmesi TL'ye önerilir.

Koşulan ölçümler: `git show 0c179c54:docs/planlar/AKK.md`; `git grep` (ungrounded / finish_answer / RunState, DEFAULT_RETRIEVAL_MODE, "always", retrieval_mode, "RM adım 10", "route", template sürümleri); `RunEventOut` doğrulama denemesi (yukarıda, literal_error); `ls backend/.venv/.../langchain/agents/middleware/`. Kod yazılmadı, git durumu değişmedi.

İlgili dosyalar:
/Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
/Users/salihyakici/Documents/hisar/backend/apps/portal_api/api/views/usage.py
/Users/salihyakici/Documents/hisar/backend/apps/portal_api/api/views/schemas.py
/Users/salihyakici/Documents/hisar/backend/modules/harness/services/agent_runner.py
/Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
/Users/salihyakici/Documents/hisar/backend/modules/harness/domain/grounding.py
/Users/salihyakici/Documents/hisar/backend/modules/harness/services/run_layers.py
/Users/salihyakici/Documents/hisar/backend/modules/studio/contract/definition.py
/Users/salihyakici/Documents/hisar/evals/assistants/run_eval.py
