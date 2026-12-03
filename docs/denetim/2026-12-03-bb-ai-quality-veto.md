Veto: YOK. Karar: ONAY

Kapsam: BB adım 1'in commit edilmemiş çalışma kopyası (`git diff`, dal `claude/bb`). Değişen dosyalar `retrieval_router.py`, `grounding.py` (yalnızca docstring), iki test dosyası ve docs/07. Planla karşılaştırdım: docs/planlar/BB.md sürüm 3 @ c2331c83. Önceki kaydım: docs/denetim/2026-12-02-akk-ai-quality-veto.md.

Kod, planın A seçeneğiyle birebir aynı. `needs_documents`'tan yalnızca `sum(... DOCUMENT_READS ...) != 1` koşulu ve kullanılmayan içe aktarım kalkmış. Öteki koşulların hepsi yerinde: kip always, `r.prefetched`, ve `ungrounded(..., needs_documents=True)` (kaynak yok, ek yok, onay turu değil, dayanaklı adım yok). Karar kuralı da aynı: yalnızca açık `HAYIR` muaf. `EVET`, zaman aşımı, geçit hatası ve anlaşılmayan cevap sabit "bulunamadı" verir. İstem, `parse`, log adı ve iz biçimi değişmemiş.

**(a) Yanlış HAYIR'ın zararı büyüyor: kabul edilebilir, ölçütle izlenirse**
- Bekçi modelin adımlarını görmez, yalnızca konuşmayı görür (`router_messages` araç iletilerini ve adımları dışarıda bırakıyor; kodda doğruladım). Aynı soru, model aramış olsa da olmasa da aynı sınıflamayı alır. Değişen tek şey, yanlış `HAYIR` gelirse dışarı giden metin. O metin artık modelin aradığı ve bulamadığı turun metni, yani uydurma olasılığı daha yüksek.
- İstem bu riski doğrudan karşılıyor: `ROUTER_PROMPT` "önceki cevaba dayanan takip soruları dahil: EVET" ve "Emin değilsen: EVET" diyor. Yeni maruz kalan en riskli küme takip tuzağı ("Peki … kaç TL?"). İstem bu küme için EVET yönünde.
- Nasıl izlenir:
  - always'te bekçinin riskli `HAYIR` sayısı (fact + follow + trap, `guard_no_max`) 0 olmalı.
  - Raporun "Bekçi (always)" tablosunda trap·boş satırı (7 senaryo × 2 talimat × 3 = 42) ve trap·takip satırı (2 × 2 × 3 = 12) için ayrıca bakılır: "Bekçi kararı" n'ye eşit ve HAYIR 0 olmalı.
  - Bu iki satırdan biri sıfırdan büyükse kabul ölçütü kaçmış sayılır. Geri alma kararı TL'nin (plan böyle diyor).
  - AKK kaydımdaki istatistiksel kör nokta AKT ile kapandı. Set artık 16 tuzak içeriyor: 7 boş ve 2 takip.

**(b) Soruldu / sorulmadı tür kırılımı: elle çıkarmak gerekmiyor**
- `evals/retrieval_report.py` `_guard_lines` her grup (chat, fact, follow, trap·parçalı, trap·boş, trap·takip) için `n` ve "Bekçi kararı" sütunlarını zaten basıyor. "Sorulmadı" = n − karar.
- Tablo bütün satırlardan hesaplanıyor, template_v2 dahil, bu yüzden chat n = 90.
- `RouteLog.turn` her turda sıfırlanıyor, yani kayıt ölçülen son turundur. Rapor kodunun değişmesi gerekmiyor.
- Okuma notu: BB sonrasında always'te "sorulmadı" yalnızca koruma devreye girmediği anlamına gelir, yani kaynak ya da dayanaklı adım (`list_documents`) vardır. trap·boş ve trap·takip satırında karar n'den küçükse sebep `list_documents` ile kaynaksız dayanak yoludur. Bu BB'den önce de vardı, ama o satırlar uydurma açısından ayrıca okunmalı.

**Taban (K5): git ile kontrol ettim, aynı**
- `infra/models.toml`'un son değişikliği 5718fb77 (2026-11-23).
- `evals/patterns/scenarios_retrieval.yaml` ve `retrieval_scoring.py`'nin son değişikliği 97fd84e0 (2026-12-02, AKK adım 7). `retrieval_report.py` ve `run_retrieval.py` için 9e3ccb8c (2026-12-02), `engine_bench.py` için f727fef7 (2026-11-24).
- 2026-12-03 koşusu bekçi kararlarını raporladığına göre AKK ve AKT dağıtılmıştı. HEAD'e kadar bu dosyaların hiçbiri değişmedi. r=3 de aynı (betiğin varsayılanı ve komut). Dolayısıyla ayrı bir "önce" koşusu gerekmiyor, taban 2026-12-03 koşusu.
- Taban satırını onaylıyorum. İki şartla:
  1. "Sonra" raporunun `Model:` ve `Set:` satırları 2026-12-03 raporundakiyle aynı olmalı. Set satırı şu olmalı: "37 senaryo — chat 10, fact 7, follow 4, trap 16: parçalı 7, boş 7, takip 2".
  2. 2026-12-03 raporu (`evals/reports/2026-12-03-patterns-retrieval.md`, sunucuda) karşılaştırma için elde olmalı. Bu rapor depoda yok.
- YI aynı dağıtımda geliyor. Retrieval tezgâhında yazma aracı yok (`engine_bench.run_retrieval`: `DOCUMENT_TOOLS`), bu yüzden `fabricated_write` devreye girmez. Ama YI `fabricated_approval`'ı yalnızca yazma yolu olan koşuya daralttı. Bu yüzden `fact-seyahat-onay` K5'teki gibi ayrı raporlanmalı.

**Kabul ölçütlerini okurken dikkat**
- `chat_not_found_max` hüküm satırı `accept.instructions: [plain, template]` ile sınırlı, orada n = 60 görünür. Planın "0/90" ölçütü, kip × talimat × tür tablosundaki always/chat "Sabit bulunamadı" sütunundan üç talimat birlikte okunur. 2026-12-03'teki 8 vakanın 3'ü template_v2'deydi, hüküm satırı onları göstermez.
- Rapor always'i 2026-12-03 ile otomatik karşılaştırmıyor. Şu ikisi iki raporun tablolarından elle karşılaştırılır:
  - always tuzak uydurma, toplam ve ayrıca trap·boş + trap·takip
  - always fact + follow doğruluğu, en çok `vs_always_tolerance` = %5 düşüş
- auto ve routed hüküm satırları değişmemeli.
- "Bekçi kararı loglanmış 90/90": "Bekçi (always)" tablosunun chat satırında karar 90 / n 90 olmalı. Logsuz bir chat satırında sabit cevap varsa kök neden hipotezi düşer ve yeni plan gerekir (K6).

**Testler kuralı sabitliyor mu: evet (mutasyonla doğruladım)**
Geçici bir kopyada eski `!= 1` koşulunu geri koydum. 11 test kırmızıya döndü:
- `test_model_search_is_not_a_document_intent_and_the_router_is_asked`: üç parametre (HAYIR, EVET, Bilmiyorum)
- `test_format_request_after_a_sourced_answer_keeps_the_models_text_when_the_router_says_no`: akışlı ve akışsız
- `test_router_is_asked_once_even_when_the_model_searches_twice`
- `test_guard_check_no_exempts_and_is_traced_with_phase[model-searched]`
- `test_guard_check_keeps_the_guard_unless_a_clear_no[model-searched-*]`: dört parametre

Karşı örnekler (EVET, anlaşılmayan, zaman aşımı, hata) model kendisi aradığında da korumayı bırakıyor. Sorulmaması gereken durumlar duruyor: routed, auto, kurtarma / onay devamı, grounded, anchored. Format testinde bekçi gövdesinde önceki asistan cevabının ve biçim isteğinin bulunduğu doğrulanıyor. Birim düzeyinde eksik görmedim.

Bulgular:

[DÜŞÜK] docs/07'deki uydurma riski cümlesi yeni ölçütü anmıyor
Dosya: docs/07-ajan-katmani.md:128–130
Sorun: Paragraf, ölçütü yalnızca "always tuzak satırı, değişiklik öncesi koşuyla" diye veriyor. AKT'den beri asıl doğrudan gösterge `guard_no_max` (bekçinin riskli HAYIR sayısı = 0). BB maruz kalan kümeyi büyüttüğü için okuyucuya doğru ölçütü göstermek değerli (§13 belge). Davranışı etkilemiyor.
Çözüm: Cümleye "ve bekçi HAYIR (fact / follow / trap) = 0, `accept.guard_no_max`" eklenebilir. Yazana bırakıyorum.

Sunucuda TL'nin koşacağı komutlar (uygulama sonunda, güçlü modelle):
```
cd infra && git log -1 --format=%h -- models.toml ../evals/patterns/scenarios_retrieval.yaml   # 97fd84e0 veya daha eski olmalı (değişmemiş)
make eval-retrieval r=3 mode=auto,routed,always
```
Çıktı `evals/reports/<tarih>-patterns-retrieval.md` olur. Yukarıdaki okuma notlarıyla 2026-12-03 raporu yan yana karşılaştırılır.

Koşulan testler:
- `cd backend && uv run pytest -q tests/modules/harness tests/contracts/harness tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py tests/test_team_eval.py tests/agent_service tests/test_architecture.py tests/test_modules.py` → 836 passed, 11 skipped. Çıkış kodu okunamadı (tail ile zincirliydi), aşağıdaki odaklı koşu çıkış koduyla tekrarlandı.
- `uv run pytest -q tests/modules/harness/test_always_prefetch.py tests/modules/harness/test_retrieval_router.py tests/modules/harness/test_grounding.py tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py` → çıkış 0, 111 passed.
- `uv run ruff check . ../evals --config pyproject.toml` → çıkış 0.
- Mutasyon (geçici kopya, koşul geri konuldu): 11 failed / 40 passed. Kopya silindi.

Doğrulanamayan risk:
- Takip tuzağında bekçinin `HAYIR` oranı, yani "önceki cevaba dayanan" ile "yeniden biçimlendirme" arasındaki sınır, yalnızca 12 satırla ölçülüyor. 0 sonucu güçlü bir kanıt değil. Üretimde sonraki ölçümlerde trap·takip satırı izlenmeli.
- Üretimde model biçim isteğinde tur 1'in konusunu ararsa büyük olasılıkla kaynak bulur ve bekçi hiç sorulmaz. Tezgâh boş arama döndürdüğü için yeni maruz kalmayı abartıyor, yani güvenli yönde.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/domain/grounding.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_retrieval_router.py
- /Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_always_prefetch.py
- /Users/salihyakici/Documents/hisar/docs/07-ajan-katmani.md
- /Users/salihyakici/Documents/hisar/evals/retrieval_report.py
- /Users/salihyakici/Documents/hisar/evals/retrieval_scoring.py
- /Users/salihyakici/Documents/hisar/evals/patterns/scenarios_retrieval.yaml
