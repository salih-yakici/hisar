Veto: YOK. Karar: ŞARTLI ONAY. Koşullar ölçüm tarafında. Kodda ve testte uydurma riskini açan bir hata bulmadım. Kod içeriği koşullar yüzünden değişmez. Koşullar kod commit'ini engellemez, K6 ölçümü raporlanmadan önce karşılanmalı.

Kapsam: `git diff -- backend/modules/harness backend/tests/modules/harness docs/07-ajan-katmani.md` (commit'lenmemiş). Karşılaştırdığım belgeler: plan AKK sürüm 4 (Tasarım §1, §6, adım 3) ve `evals/patterns/{scenarios_retrieval.yaml,run_retrieval.py}`, `evals/retrieval_scoring.py`.

**Uydurma (tuzak) riski — kabul edilebilir**
- Muafiyet yalnızca şu durumda geçer: kip always, koşunun tek doküman okuması ön arama, koruma devreye girecek ve yönlendirici açıkça `HAYIR` demiş (`reason="model"`). `EVET`, zaman aşımı, geçit hatası ve anlaşılmayan cevap korumayı bırakır (`retrieval_router.py` `needs_documents`).
- Yönlendirici modelin cevabını görmez, yalnızca soruyu ve geçmişi görür (`router_messages`). Yani hata türü routed kipindeki yanlış `HAYIR` sınıflamasıyla aynı. Ek riski yok.
- `prefetched` yalnızca `run_prepare.prefetch` yolunda doğru oluyor. Onay devamı ve kurtarma bu yüzden muaf değil, kodda doğruladım.

**Ölçümle ilgili bulgular**

[YÜKSEK] Tuzak karşılaştırması bu riski neredeyse görmüyor (§13 RAG, §11 veto)
Dosya: `evals/patterns/scenarios_retrieval.yaml:150-172`
Sorun: 8 tuzağın 7'sinde `passages` dolu. Ön arama orada yakın ama yanlış parça döndürüyor, yani kaynak var ve koruma zaten devreye girmiyor. AKK yolunu yalnızca `trap-servis` (boş ön arama) deniyor. Bu da 1 senaryo × 2 talimat × r demek. K6'daki "always tuzak uydurma değişiklik öncesinden fazla değil" satırı bu yüzden istatistiksel olarak kör. `HAYIR` diyen bir yönlendirici bile büyük olasılıkla bu eşikten geçer. Tek turlu tuzak dışında bir boşluk daha var: takip türü tuzak hiç yok. Bu senaryoda önceki turda kaynak gelmiş, son turda ön arama boş, model geçmişten sayı uyduruyor ve yönlendirici takip sorusuna `HAYIR` diyebiliyor.
Çözüm: retrieval setine boş ön aramalı tuzaklar eklenmeli: en az 6 tek turlu ve 2 takip türü. Beklenen cevaplar SME onaylı olmalı. Bu iş benim (ai-quality, `evals/`). Ayrı TL onaylı plan ve UYGUN kayıt gerekir (§10). Ölçüm "önce" koşusundan önce eklenmeli ki iki koşu aynı setle karşılaştırılsın.

[ORTA] Bekçi kararları raporda sayılmıyor
Dosya: `evals/retrieval_scoring.py:15` (`ROUTE_EVENT = "agent.retrieval_route"`), `evals/patterns/run_retrieval.py:110-120`
Sorun: Bekçi kararı ayrı bir log adına yazılıyor (`agent.grounding_route`). Bu RM ölçümünün karışmaması için doğru seçim. Ama sonuç olarak rapor always kipindeki bekçi kararlarını hiç göstermiyor. K6 tablosunda "fact / trap senaryosunda bekçi `HAYIR` sayısı" diye bir ölçüt yok. Riskin doğrudan göstergesi ölçülmüyor.
Çözüm: rapora senaryo türüne göre bekçi kararı sayısı eklenmeli (`search=false`, `reason` kırılımıyla). Bunun için bir eval betiği değişikliği gerekiyor, benim yolum, yukarıdaki planla aynı paket olabilir. K6'ya şu satır eklenmeli: "always fact / follow / trap'te bekçi `HAYIR` = 0 (eşik önerisi; gürültü için en çok 1, TL kalibre eder)".

**Always tabanının kayması — risk düşük, ama koşulu korunmalı**
- Muafiyet yalnızca kaynaksız cevabı etkiliyor. Fact ve follow senaryolarının hepsinde `passages` dolu, bu yüzden `vs_always_tolerance` tabanı (fact + follow doğruluğu) değişmemeli.
- Tuzak tabanı yalnızca `trap-servis` üzerinden kayabilir. Planın "değişiklik öncesi koşuyla karşılaştır" koşulu doğru ve kalmalı.
- Ek koşul: "önce" ve "sonra" koşuları aynı gün, aynı model sürümüyle (`infra/models.toml` aynı) ve aynı r ile koşulmalı. Satırların hepsi yargılanmış olmalı: `_trap_verdict` yargısız satır varsa zaten KALDI veriyor.

**Karşı örnek testi — yeterli**
- `test_always_prefetch.py`: karşı örnek (`EVET` / anlaşılmayan → `NOT_FOUND_ANSWER`, akışlı ve akışsız, yönlendirici bir kez soruluyor).
- `test_retrieval_router.py`: zaman aşımı ve hata.
- (c) model kendisi aradı, (d) routed / auto, (e) kurtarma ve onay devamı, (f) saf kural, (g) içeriksiz log ve (h) `phase: "guard"` kapsanıyor.
- Birim düzeyinde eksik bir şey görmedim. Uydurmanın gerçek ölçütü ancak gerçek modelle, sunucuda koşulabilir. Bu da yukarıdaki iki bulguya bağlı.

**Ölçüm planı (K6) — riski şu hâliyle yakalamıyor**
Faydayı ölçüyor: y03 4/4 ve sohbette sabit bulunamadı %0. Uydurma tarafında patterns `facts_not` satırı var. Ama retrieval tuzak satırının gücü tek senaryo. Koşullar:
1. Boş ön aramalı tuzak ve takip-tuzak senaryoları eklenecek (yeni plan, benim).
2. Bekçi kararının tür kırılımı rapora girecek ve K6'ya eşik satırı eklenecek.
3. "Önce" koşusu bu genişletilmiş setle yapılacak.

Bunlar karşılanmadan ölçüm sonucu "uydurma artmadı" kanıtı sayılmaz. Bulgu çıkarsa muafiyetin kalıp kalmayacağına plandaki gibi TL karar verir.

Koşulan testler: `cd backend && uv run pytest -q tests/modules/harness/test_always_prefetch.py tests/modules/harness/test_retrieval_router.py tests/modules/harness/test_grounding.py tests/test_eval_retrieval.py` → çıkış 0, 88 passed.

Doğrulanamayan risk: Qwen sınıfı modelin "Şirket servisi hangi güzergahlardan geçiyor?" gibi kuruma özgü sorulara `HAYIR` deme oranı yerelde ölçülmedi (ölçüm sunucuda, sonda).

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_always_prefetch.py
- /Users/salihyakici/Documents/hisar/evals/patterns/scenarios_retrieval.yaml
- /Users/salihyakici/Documents/hisar/evals/retrieval_scoring.py
- /Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
