PLAN SÜRÜMÜ: 85fa2ad — docs/20-donusum-plani.md (sürüm 3). Commit iletisinde TL onay satırı var: `TL onayı: 2026-10-12 — "ikisinide onaylıyorum uyarlama ve kodlamaya geçebilirsin"`. Ölçüt olarak docs/ANAYASA.md @ 80b6ffd kullanıldı. Bu kapı yol haritası düzeyinde. Ne bu kapı ne de TL'nin "kodlamaya geçebilirsin" sözü kod izni veriyor (§10: her aşamanın kendi planı, kendi onay commit'i ve kendi UYGUN kaydı gerekir).

KARAR: ŞARTLI UYGUN

ÖZET: v2'nin 16 bulgusundan 13'ü tam karşılandı; 3'ü (3, 6, 8) kısmen karşılandı. Yeni yetenek iddialarının çoğunu birincil kaynakta doğruladım. İki iddia tutmuyor:
- Dış modele Presidio'yu "zorunlu bağlama"nın belgelenmiş yolu LiteLLM Enterprise lisansı istiyor.
- K11'deki sürüm geçişi sırası, sabit `DBOS__VMID` ile DBOS'ta çalışmıyor. DBOS'un hazır "patching" mekanizması da hiç değerlendirilmemiş.

Bunların hepsi plan metninde düzeltilebilir. Plan kendi şartı gereği anayasa eki 1 (80b6ffd) UYGUN almadan zaten UYGUN olamaz. Yerel `main`, origin'in 5 commit önünde; hiçbiri push edilmemiş.

v2 BULGULARININ DURUMU:
- Karşılandı: 1 (HS→H18 sırası), 2 (harness sözleşmesi HS'de), 4 (§15.15→H17; §15.10 d ve e H18'de; f §16'ya), 5 (§17 eşlemesi 11/11), 7 (K2 kiracı ve kullanıcı FK'ları; ölçüm: 33 `tenants`, 3 `users`), 9 (`langchain[mcp]`), 10, 11, 12, 13, 14, 15, 16.
- Kısmen: 3 (aşağıda bulgu 3), 6 (bulgu 4), 8 (bulgu 2).

BULGULAR (önem sırasıyla):

1. [§7.13, §8 model geçidi satırı ("kullanılan özelliğin lisansı doğrulanır"), §6, §1.1 m1] docs/20:298, :315 — H18 d "dış modellere Presidio koruyucusu zorunlu bağlanır" diyor; mekanizması doğrulanmamış ve belgelenmiş yolu ücretli.
   - Kanıt: LiteLLM guardrails quick_start belgesinde "✨ Model-level Guardrails" bölümünün etiketi "Enterprise feature — This feature requires a LiteLLM Enterprise license".
   - Takımın koruma kuralını kapatmasını engelleyen "Disable team from turning on/off guardrails" (`modify_guardrails`) de ✨ işaretli.
   - Ücretsiz yol `default_on: true`. Ama bu bütün trafiğe, yerel modellere de uygulanır.
   - Presidio koruyucusunun kendisi kurumsal değil ve HTTP ile ayrı analyzer ve anonymizer konteynerlerine bağlanıyor (yeniden doğrulandı). Planın "kurumsal sürüm etiketi yok" ifadesi (:315) yalnızca Presidio için doğru; bağlama mekanizmasını kapsamıyor.
   - v2'deki "doğrulandı" notum da yalnızca servis biçimini kapsıyordu; bağlama yolunu doğrulamamıştım (§12 gereği yazıyorum).
   - Düzeltme: H18 d, lisans gerektirmeyen bir zorunlu bağlama yolu adlandırsın ve atlatılamazlık kanıtını yazsın. Seçenekler:
     - (a) dış modeller için `default_on` koruyucuyla ayrı bir LiteLLM örneği. Bu §15.10 f'deki ayrı çıkış yoluyla da örtüşür, ama §8 değişikliği olur ve ADR ister;
     - (b) `default_on`'u bütün trafiğe uygulamak ve ürün etkisini yazmak;
     - (c) Enterprise lisansı için TL kararı.
   - Not: Kendi `custom_code` filtremizle modele göre ayırmak, planın kaldırdığı yolu geri getirir (§1.1 m1/m3).

2. [§6, §1.1 m1, §17.10] docs/20:36, :198, :220 — K11'deki sürüm politikası sabit kimlikle çelişiyor; DBOS'un hazır mekanizması atlanmış. Kaynak: dbos 3.2.0.
   - Kurtarma yalnızca aynı executor kimliği ve aynı uygulama sürümündeki işleri topluyor (`_dbos.py:695–702`, `get_pending_workflows(executor_id, app_version)`).
   - Sürüm yapılandırmadaki `application_version` ile verilebiliyor (`_dbos.py:504–516`; `DBOS__APPVERSION`'ı geçersiz kılar). İddianın bu kısmı doğrulandı.
   - "Eski sürümden bir kopya çalışmaya devam eder" sırası ancak şöyle işler: yeni sürüm farklı bir executor kimliğiyle açılır ve eski kopya hiç durdurulmaz. Sabit `DBOS__VMID` ile aynı servisin imajı yenilenince, eski sürümde yarım kalan işleri hiçbir kopya kurtaramaz.
   - DBOS'un buna hazır çözümü var: `enable_patching` + `DBOS.patch`/`patch_async`/`deprecate_patch` (`_dbos.py:482`, `:508`, `:3701–3790`). Patching açıkken sürüm sabittir (`"PATCHING_ENABLED"`), bu da sabit kimlikle uyumlu.
   - Sürümler DBOS uygulama adıyla kapsamlanıyor (`_sys_db.py:896–904`, `:4840–4870`). Bir işçi en son sürümde değilse, sürüm etiketi taşımayan işleri (`DBOSClient` ile kuyruğa konanlar) almıyor. Beş süreç (portal-api, ingest-worker, runs-worker, webhook-worker, eval-worker) aynı adı paylaşırsa, birinin sürüm artışı ötekilerin kuyruğunu durdurur.
   - Düzeltme: K11, patching'i hazır çözüm notunda versioning ile karşılaştırsın; süreç başına DBOS uygulama adını ve sürüm geçişinin adım adım sırasını (hangi kimlik, hangi kopya, ne zaman durur) yazsın; "H17'de doğrulanır" ertelemesi kalksın.

3. [§2, §15.2, §1.1 m5] docs/20:181–190, :247 — H17 "§15.2 kapandı" diyor ama tasarım bunu kapatmıyor.
   - Araç kataloğu (connections) ile soru konuları, konuşma ve ek süpürmesi (conversations) `ingest_worker/workflows/` altında kalıyor.
   - Kanıt: `backend/tests/test_modules.py:23` `PROCESS_MODULES["ingest_worker"] = {"knowledge"}`. Taban satırları (`:47–52`; `mcp_connections`, `mcp_tools`, `conversations`, `conversation_attachments`, `question_*`, `assistant_questions`) silinemez.
   - Silmenin tek yolu eşlemeyi genişletmek. Kod modül başına ayrılmadan eşleme genişletilirse bu, kuralı daraltıp ihlali gizlemek olur (§1.1 m5).
   - Düzeltme: plan iki yoldan birini açıkça seçsin:
     - (a) §2 süreç listesine "ingest-worker: knowledge + connections + conversations iş akışları" yazılır; iş akışları modül başına ayrı dizinde durur (`ingest_worker/workflows/<modül>/`); `PROCESS_MODULES` bu ayrıma göre dizin düzeyinde güncellenir;
     - (b) §15.2 H17'de değil, M3 ve M5'te kapanır.

4. [§7.6, §15 geçiş kodu koşulu, §1.1] docs/20:32 — K7 eksik; iki boşluk var.
   - (i) Sistem anahtarıyla gömmenin üçüncü kullanıcısı var: araç kataloğu `ToolCatalogJob(..., embedder)` (`backend/ingest_worker/dependencies.py:64`, aynı `system_ingest_key` gömücüsü). K7 (b) "kapsamı yalnızca bu iki iş" dediği için, P0'dan sonra bu kullanım kaydı olmayan bir §7.6 ihlali olur.
   - (ii) (a) M2'de uygulanıyor, ama §17.3 P0'da siliniyor. P0 ile M2 arasında "Arama dene" sistem anahtarıyla çalışıyor (`backend/rag_service/dependencies.py:33`: başlık gelmezse `or s.system_ingest_key`), ve bunun §15 kaydı yok.
   - Düzeltme: (b) araç kataloğu gömmesini de kapsasın ya da onu kurum anahtarına çevirsin; "Arama dene" ve rag-service'teki yedek anahtar için §15'e "M2'de kalkar" kaydı eklensin.

5. [§7.13, §10 kapı daraltma] docs/20:302, :327 — §15.10 f'nin §16'ya taşınması §7.13 kapısını zayıflatıyor.
   - §7.13 "Ön koşullar (§15 madde 10) tamamlanmadan hiçbir dış model eklenmez" diyor. f §15'ten çıkınca bu cümle f'yi kapsamaz.
   - Düzeltme: H18'in anayasa satırına §7.13 eklensin. Metin, ayrı çıkış vekilinin (security vetosu) ilk dış modelden önce kurulmasını şart koşsun.

6. [§6 ölçüt 2, §7.14, §8 bileşen ayrıntısı] docs/20:35, :396 — K10 `langchain[mcp]`'yi listeliyor, ama M3 sunucu tarafını ve `from_openapi`'yi doğrudan FastMCP'den kullanacak.
   - Kaynak: `langchain-1.4.4` METADATA, `mcp` ekstrası `fastmcp>=4.0.11,<5`.
   - `langchain.mcp` yalnızca istemci adaptörü (`MCPAdapter`, `as_langchain_tool`) ve beta (`langchain/mcp/__init__.py`, `LangChainBetaWarning`).
   - `FastMCP.from_openapi` `fastmcp-slim` 4.1.0'da var (`server/server.py:2356`) ve `httpx2` istemcisi alıyor.
   - `fastmcp` (Apache-2.0) `fastmcp-slim[client,server]` çekiyor; bununla birlikte `mcp>=2`, `httpx2` (pydantic, BSD-3), authlib, cyclopts, joserfc, `py-key-value-aio[keyring]` geliyor.
   - Düzeltme: K10'a `fastmcp` doğrudan bağımlılık olarak (M3), sürümüyle ve geçişli ayak iziyle yazılsın. `from_openapi` çıkışının `httpx2` ile hangi çıkış vekilinden geçeceği M3 planında security görüşüne bağlansın.

7. [§2, §7.9] docs/20:243 — H17'nin anayasa satırı §2'yi yalnızca "portal-api süreç içi işçi" için güncelliyor.
   - DBOS'un transaction çıktı tablosu `dbos migrate` CLI'ı ile kurulmuyor. CLI yalnızca sistem veritabanını göç ettiriyor (`cli/migration.py:15–19`). Tablo `AsyncSQLAlchemyDatasource.migrate(database_url, *, schema, application_role)` ile kuruluyor (`_datasource.py:225–235`, varsayılan şema `dbos`, `:154–155`).
   - §2 ve §7.9 bugün yalnızca `dbos migrate`'i anıyor.
   - Düzeltme: H17'nin anayasa listesine §2/§7.9 metninin iki göçü de kapsayacak biçimde güncellenmesi eklensin.

ÖNERİLER (karar etkilemez):
- Doğrulananlar:
  - SQLAlchemy `after_begin` olayı belgeli ve SQL'in olayın verdiği `Connection` ile çalıştırılmasını şart koşuyor (`orm/events.py:2012–2025`).
  - DBOS transaction'ı `sessionmaker(bind=engine)` → `session.begin()` → `session.connection(isolation_level)` sırasıyla açıyor (`_datasource.py:461–467`). Async adım aynı event loop'ta `await` ediliyor (`_core.py:2468–2475`), yani contextvar taşınıyor. Bu yol geçerli; "yama değildir" gerekçesi doğru.
  - `LLMToolEmulator` (`tool_emulator.py:29`), `ModelCallLimitMiddleware` (`model_call_limit.py:94`; `exit_behavior="end"` yapay bir AI iletisi ekliyor, model cevabı değil) ve `ToolErrorMiddleware` (`tool_error.py:37`) langchain 1.4.4'te mevcut.
  - spaCy'nin resmî model listesinde Türkçe yok; plan iddiası doğru.
- H17:
  - contextvar yoksa `after_begin` kapalı kalsın (hata versin).
  - Kiracılar arası saklama süresi işlerinin RLS altında nasıl koşacağı (kiracı başına yineleme) yazılsın.
  - §15.15 mandal testi DBOS datasource çıktı tablosunu (transaction dönüş değerleri) açıkça kapsasın.
- K2: "bugün kiracı silme veritabanında tek seferde yapılıyor" gerekçesi abartılı. Ürün kodunda kiracı silme yok; yalnızca testlerde owner rolüyle var (`tests/live/db_helpers.py:24`); `hisar_app` DELETE yetkisinden yoksun (`tests/db/test_tenants_app_grants.py:59`). Kiracı silme özelliği gelince RustFS, LiteLLM ve Keycloak için saga gerekecek (§5).
- HS:
  - `contract.py` Protocol'lerinin ve geçici uygulamalarının hangi pakette duracağı, §15.9 testlerinin onlara nasıl uygulanacağı yazılsın.
  - H19'daki eval-worker ayrı süreç olduğu için harness sözleşmesinin HTTP taşıması (B3) baştan gerekiyor.
- K4: "tam kapı UYGUN DEĞİL → TL karar verir" dalında kod kalacaksa, bu §1.1 izin kaydıyla olsun.
- Sıra tablosu (docs/20:56): M3, H20'nin MCP yığınına dayanıyor; bağımlılık sütununa H20 eklensin.
- H18 Presidio: `presidio_language` varsayılanı `en`. Türkçe için analyzer NLP motoru (spaCy topluluk modeli, Stanza ya da transformers) ve özel imajın taban/özet kilidi planda yazılsın.
- docs/20:3 "Durum: taslak — TL onayı bekliyor" metni, onaylı commit'le çelişiyor.
- Anayasa (80b6ffd) hakkında görüşüm: bu plan açısından engelleyici çelişki görmedim. Bulgu 5 (§7.13) ve bulgu 7 (§2/§7.9) anayasa metninde de düzeltilmeli. §8'in çekirdek satırı ("SQLAlchemy 2 async + asyncpg") K1 ile H17'de değişecek; bu çekirdek sınıfı değişikliği ADR-056'da göç planıyla yazılmalı.

Kaynaklar: dbos 3.2.0 wheel (`_datasource.py`, `_dbos.py`, `_sys_db.py`, `_core.py`, `cli/`); fastmcp 4.1.0 / fastmcp-slim 4.1.0 / httpx2 2.13.1 wheel'ları; backend/.venv langchain 1.4.4, sqlalchemy 2.1.1; https://docs.litellm.ai/docs/proxy/guardrails/quick_start ; https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2 ; https://spacy.io/models ; depo: backend/tests/test_modules.py, backend/ingest_worker/dependencies.py, backend/rag_service/dependencies.py, backend/migrations/versions/, docs/05-litellm-gateway.md, docs/denetim/2026-10-12-plan-v2-tasarim.md.
