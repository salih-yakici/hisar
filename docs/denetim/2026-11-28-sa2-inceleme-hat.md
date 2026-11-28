Sonuç: DÜZELTİLMELİ (bir YÜKSEK bulgu var)

Bir YÜKSEK bulgu var: adım 5'teki önek eşleşmesi kısa bir soruyu başka bir alt koşunun uzun sorusuyla değiştirebiliyor ve `questions` denetimi haksız yere geçebiliyor. Düzeltmesi tek satır, 5b'ye de bir test eklenmeli. Öteki adımlar plana uygun. 1a, 2, 3, 4 ve 6'da düzeltilmesi gereken bulgu yok; aşağıda yalnızca DÜŞÜK notlar var. Hedefli testler, karışık sıra, iki ruff ve `tl_approval.py` yeşil.

**Bulgular**

[YÜKSEK] Kısa soru, aynı uzmana giden daha uzun bir sorunun tamamıyla değiştiriliyor
Dosya: /Users/salihyakici/Documents/hisar/evals/team_bench.py:557
Sorun:
- Eşleşme yalnızca "adımdaki soruyla başlıyor mu" diye bakıyor: `next((q for q in (full or {}).get(slug, ()) if shown and q.startswith(shown)), shown)`.
- Adımdaki soru 200 karakterden kısaysa zaten tam sorudur. Yine de `full` listesinde onunla başlayan daha uzun bir soru varsa o seçiliyor.
- `full` listesi alt koşuların ilk görülme sırasıyla doluyor. Paralel alt koşularda bu sıra belirsiz.
- Bellekte doğruladım: adımlar `'Zimmet listesi'` ve `'Zimmet listesi ve iade tarihi S-1'`, `full={'it': ['Zimmet listesi ve iade tarihi S-1', 'Zimmet listesi']}` iken iki delegasyonun sorusu da `'Zimmet listesi ve iade tarihi S-1'` çıkıyor.
- Etki: `team_score` içindeki `questions` kuralı ("tek soruda her grup") bağlamı içermeyen kısa soruyu geçer sayabilir. Bu yanlış puan demek; set testinin ilkesi "yanlış puan, yanlış mimari kararı demektir". Plan adım 5'in doğruluğuna dokunuyor.

Çözüm:
- Tam soru yalnızca adımdaki soru kesilmişse aranmalı: `len(shown) >= 200`. 200 sayısı `harness_tools.py:108` ile aynı ve adlı bir sabit olmalı.
- Ya da önce birebir eşit olan soru seçilmeli, önek yalnızca o yoksa denenmeli.
- 5b'ye bu durumun testi eklenmeli (ai-quality kodu, test-engineer testi düzeltir). Ayrıca 200 karakterlik ortak öneki olan iki tam sorunun nasıl seçildiği tek cümleyle belgede yazmalı (bugün listedeki ilki alınıyor).

[DÜŞÜK] 5b testi özel alanı değiştiriyor
Dosya: /Users/salihyakici/Documents/hisar/backend/tests/test_team_eval.py:260
Sorun: `counter._inner = httpx.MockTransport(...)` iç alanı doğrudan değiştiriyor. `Inflight` içi değişirse test sessizce anlamını kaybedebilir.
Çözüm: `Inflight.__init__`'e isteğe bağlı bir `inner` parametresi ekle (varsayılan `httpx.AsyncHTTPTransport()`) ya da kabul et.

[DÜŞÜK] 5b'de yakalama gücü olmayan bir test, bir de kapsanmayan bağlantı var
Dosya: /Users/salihyakici/Documents/hisar/backend/tests/test_team_eval.py:194
Sorun:
- `test_long_question_is_cut_in_the_step` yalnızca kendi test verisini (`LONG[:200]`) doğruluyor; kodu ölçmüyor.
- `team_scenario` içindeki `questions=counter.questions` bağlantısı hiçbir testte yok. Bu argüman düşerse 5b yeşil kalır.
Çözüm: İlk testi kaldır ya da varsayım kontrolü olarak öteki testin içine al. Bağlantı için ayrıca bir not ya da küçük bir test yeterli.

[DÜŞÜK] Bilinmeyen yol artık hata vermiyor
Dosya: /Users/salihyakici/Documents/hisar/evals/team_bench.py:159
Sorun: `_chief_root(team) if path == "delegate" else _single_root(...)`: "delegate" dışındaki her yol tek asistan köküne gidiyor. Eskiden `ROOTS[path]` bilinmeyen yolda KeyError veriyordu. Bugün çağıranlar yalnızca `TEAM_PATHS` geçirdiği için davranış aynı.
Çözüm: İstenirse `single` için de açık bir dal, öteki yolda hata.

**İstenen noktaların kontrolü**
- **1a:** Test akışı gerçekten ölçüyor.
  - Model çağrılmasa `model.calls` boş kalır ve test kırılır.
  - Modele giden ilk istekte bağlantı aracı aranıyor; boş ön arama turunun sorudan sonra geldiği de sınanıyor.
  - Cevabın `NOT_FOUND_ANSWER` olmadığı ve bağlantı cevabının kendisi olduğu doğrulanıyor; `not_found` meta alanı yok. Akışsız ve akışlı iki yol da var.
  - Karşı örnek (araç çağrılmadan metin yazılırsa sabit cevap) iki yolda var.
  - Koruma başarılı `mcp:` adımını dayanak saymasaydı test kırılırdı.
  - Sahte model ve sahte bağlı sistem kullanılıyor, iç fonksiyon mock'lanmıyor. `tests.modules.harness.test_agent_runner`'dan içe aktarma depoda zaten yerleşik bir desen.
- **2:** `before` çiftlerinde `__answer__` gözcüsü dışlanıyor, `check.args` anahtarları araç adı denetimine giriyor, `import re` modül başında, set yolu `patterns.HERE`'den. Setin tanımıyla uyumlu.
- **3:** Lock'ta yalnızca pytest değişti (9.1.1 → 9.2.0, alt sınır 9.2.0); başka paket satırı yok. `uv run pytest --version` → 9.2.0.
- **4:**
  - `report` gövdesi satır satır aynı. `MAX_TURNS` ve `LEAKED_HINT` artık anahtar sözcüklü parametre; çağrı yeri onları geçiyor.
  - `run_eval.py` 397 satır, `patterns_report.py` 76 satır; `patterns_report`'ta `main` ve `print` yok.
  - Yeniden ihraç ya da döngü yok: `patterns_report` → `team_eval` → `team_bench`.
  - Dış tüketiciler değişmedi.
  - `_chief_root` parametresi ve `ROOTS` kalktı; (a) seçeneği uygulanmış.
- **5:**
  - Alt koşu soruyu `[{"role": "user", "content": question}]` olarak alıyor ve adım `question[:200]` tutuyor (`harness_tools.py:106-131`). Bu yüzden önek her zaman tutar; geri dönüş doğru.
  - `Inflight` her senaryoda yeniden kuruluyor (`run_eval.py:208`), senaryolar arası sızma yok.
  - Paralel alt koşularda `questions` güncellemesinin içinde `await` yok, yarış yok. Yalnızca derinlik 1 ve üstü kaydediliyor, kök soru alınmıyor.
- **Sahiplik:** Her commit yalnızca kendi adımının dosyalarına dokunuyor; adım tablosuyla uyumlu (Makefile devops, kök test dosyaları test-engineer, `tests/modules/harness` agent-engineer, evals ai-quality, pyproject ve lock platform-engineer). Hangi ajanın yazdığını commit'ten doğrulayamam.
- **Sapmalar:** Kapsam dışı değişiklik yok.

**Koşulan testler**
- `uv run --frozen pytest -q tests/test_team_eval.py tests/test_eval_patterns.py tests/test_evals_import.py tests/test_logging.py tests/modules/harness/test_always_prefetch.py tests/test_eval_retrieval.py tests/test_architecture.py` → çıkış 0, 176 geçti, 10 atlandı. Atlananlar: `test_architecture.py:189/198`, "ports.py yok / config.py yok"; bu dalda değişen bir şey değil.
- Karışık sıra `tests/modules/harness/test_delegate_chain.py tests/test_evals_import.py tests/modules/harness/test_agent_runner.py` → çıkış 0, 132 geçti. `test_always_prefetch.py` ve `test_team_eval.py` eklenince → 146 geçti.
- `uv run --frozen ruff check .` → 0. `uv run --frozen ruff check --config pyproject.toml ../evals ../infra` → 0.
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0 ("10 commit denetlendi, 0 sorunlu").
- Önek hatasını bellekte gösterdim (yukarıdaki YÜKSEK bulgu).
- Koşulmadı:
  - backend tam takım (talimat gereği; planda teslim kapısından önce) ve pip-audit (plan adım 3 kabulü, teslim kapısına kaldı).
  - `make help | grep eval-patterns` koşmadım; diff tek yardım satırı.

**Doğrulanamayan risk**
- pytest 9.2.0'ın öteki davranış değişiklikleri ancak tam takımda görünür.
- Gerçek modelde alt koşunun ilk kullanıcı iletisinden önce başka bir kullanıcı iletisi eklenirse (özet, ek dosya) `request_question` yanlış iletiyi alır. Bugün kodda böyle bir ekleme görmedim; sunucu ölçümünde görülür.
- 1a yeşil olduğu için bulgu kapanmadı: kalan olasılık model davranışı (boş ön aramayı görüp araç çağırmama). Plan gereği karar TL'de.