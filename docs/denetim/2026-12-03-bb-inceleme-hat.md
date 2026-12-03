Sonuç: GEÇER

Karar: GEÇER. KRİTİK, YÜKSEK ya da ORTA bulgu yok. HEAD 4ea05fb8 planın A seçeneğinin birebir uygulaması (docs/planlar/BB.md sürüm 3 @ c2331c83). Bu dalda c2331c83'ten beri değişen dosyalar planın listelediği beş dosya ile iki denetim kaydı. Plan dışı değişiklik yok.

**Doğruluk ve güvenli yön** (`/Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py:94-108`)
- `needs_documents`'tan yalnızca `sum(step.tool in DOCUMENT_READS ...) != 1` koşulu kalkmış. Kullanılmayan `DOCUMENT_READS` içe aktarımı da gitmiş.
- Öteki üç koşul aynen duruyor: kip `ALWAYS`, `r.prefetched`, ve `ungrounded(..., needs_documents=True)`. Yani routed, auto, onay devamı, kurtarma, kaynaklı ve dayanaklı (anchored) koşularda bekçiye çağrı gitmiyor, sonuç yine `True`.
- `decide`, `parse`, iz (`phase: "guard"`) ve `agent.grounding_route` logu değişmemiş. Muafiyeti yalnızca açık `HAYIR` veriyor; `EVET`, zaman aşımı, geçit hatası ve anlaşılmayan cevap `True` döndürüyor. Bu yeni bir sessiz hata yolu açmıyor.
- Koşu başına en fazla bir çağrı garantisi `engine.py:91`'deki tek çağrı yerinden geliyor; bu değişmedi.
- `DOCUMENT_READS` artık yalnızca `grounding.py` ve evals tarafında kullanılıyor. Etki haritasıyla uyumlu.

**Testler kuralı sabitliyor**
- `/Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_retrieval_router.py`: `model-searched` durumu "çağrısız" listesinden çıkmış. Hem `HAYIR` testi hem dört güvenli cevap testi (`EVET`, anlaşılmayan, zaman aşımı, hata) artık iki adım kümesiyle koşuyor: yalnız ön arama, ve ön arama + modelin kendi araması.
- `/Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_always_prefetch.py`, bileşen düzeyi:
  - Model aradıktan sonra `HAYIR` gelirse modelin metni kalıyor; `EVET` ya da anlaşılmayan cevapta `NOT_FOUND_ANSWER` ve `not_found.reason`.
  - `chat-bicim-sonra` biçimi akışlı ve akışsız deneniyor; bekçi gövdesinde önceki asistan cevabının ve biçim isteğinin bulunduğu doğrulanıyor.
  - Model iki kez arasa da bekçi tek kez çağrılıyor.
  - Sahte model geçidi kullanılıyor, iç fonksiyon mock'lanmıyor (§9).
- ai-quality kaydı eski koşulu geri koyan mutasyonla 11 testin kırmızıya döndüğünü bildiriyor. Bunu kendim tekrar koşmadım. Ama testleri okudum: yeni parametrelerin hepsi eski koşulda kırılacak durumlar.

**Docstring ve belge tutarlılığı**
- `grounding.py`, `retrieval_router.py` (modül ve metot docstring'leri), `test_always_prefetch.py` modül docstring'i ve docs/07 (:86 ile Kaynaksız cevap paragrafı) yeni kuralı aynı biçimde anlatıyor.
- Eski "Model kendisi aradıysa … sorulmaz" cümlesi kalkmış. backend, docs/07 ve evals'ta eski "tek okuma" ifadesi kalmadı (`git grep` ile baktım).

Bulgular:

[DÜŞÜK] docs/07 uydurma riski cümlesi yeni doğrudan ölçütü anmıyor (ai-quality kaydından devralındı)
Dosya: /Users/salihyakici/Documents/hisar/docs/07-ajan-katmani.md:128-130
Sorun: Ölçüt yalnızca "always tuzak satırı, değişiklik öncesi koşuyla" diye verilmiş. BB bekçinin karar verdiği tur sayısını artırıyor; bu yüzden asıl gösterge bekçinin riskli `HAYIR` sayısının 0 olması (`accept.guard_no_max`). §13 kapsamında belge eksikliği; davranışı etkilemiyor.
Çözüm: Cümleye "ve bekçi `HAYIR` (fact / follow / trap) = 0, `accept.guard_no_max`" eklenebilir. Yazana bırakılır.

[DÜŞÜK] docs/07 paragrafının son satırı sarılmamış
Dosya: /Users/salihyakici/Documents/hisar/docs/07-ajan-katmani.md:130
Sorun: Satır 183 karakter; paragrafın öteki satırları yaklaşık 120 karakterde sarılı. Yeniden sarma sırasında kalmış. Yalnızca okunabilirlik.
Çözüm: Satırı paragrafın geri kalanı gibi yaklaşık 120 karakterde sar.

Denetmene: yok.

Not (sahiplik, bulgu değil): ai-quality veto kaydı (`docs/denetim/2026-12-03-bb-ai-quality-veto.md`) kod commit'iyle aynı commit'te girmiş. `docs/denetim/` yöneticinin yolu; kaydın metni değişmeden eklendiyse süreçle çelişmiyor. Commit'i kimin attığını doğrulayamadım.

Koşulan testler:
- `cd backend && uv run --frozen pytest -q tests/modules/harness tests/contracts/harness tests/test_eval_retrieval.py tests/test_eval_retrieval_guard.py tests/test_team_eval.py tests/agent_service tests/test_architecture.py tests/test_modules.py` → çıkış 0; 836 passed, 11 skipped.
- `uv run --frozen ruff check .` → çıkış 0. `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → çıkış 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` (tek başına) → çıkış 0; 3 commit denetlendi, 0 sorunlu.
- Tam `pytest -q` koşulmadı: TL kuralına göre teslim kapısından önce bir kez koşulacak. Değişiklik `hisar_core`'a ya da göçe dokunmuyor. pyright kapısı da tam takımda; değişiklikte yeni tip yok, yalnızca içe aktarım ve koşul silindi. E2E koşulmadı (istenmedi).

Doğrulanamayan risk:
- Bekçi artık modelin kendi aradığı bilgi sorularında da karar veriyor. Yanlış `HAYIR` gelirse dışarı giden metin modelin arayıp bulamadığı turun metni oluyor. Bunu birim testleri yakalamaz; yalnızca sunucu ölçümü gösterir: `guard_no_max` = 0, trap·boş ve trap·takip satırları, sohbette sabit "bulunamadı" 0/90 ve bekçi logu 90/90 (K6). Takip tuzağı yalnızca 12 satırla ölçülüyor, istatistiksel gücü düşük.

Rapor (yöneticiye):
- Yapılan: hat sonu kod incelemesi, BB adım 1 (4ea05fb8).
- Commit'ler: 4ea05fb8 BB adım 1.
- Kapılar: hedefli pytest 0, iki ruff 0, `tl_approval` 0.
- Sapmalar: yok.
- Açık kalanlar: iki DÜŞÜK bulgu (yazana bırakıldı) ve sunucu ölçümü (TL).
