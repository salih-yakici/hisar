PLAN SÜRÜMÜ: `bfa759304b279349c09131c91ad76900e4c31685` — `docs/planlar/GS.md` (sürüm 8)
KARAR: ŞARTLI UYGUN
ÖZET: GS Faz 1'in kodu plan sürüm 8'in 0–3c adımlarıyla eşleşiyor. Bütün kapı komutları kendi koşumumda 0 döndü; trailer'lar ve kayıt atıfları doğru, plan ve tasarım kaydı değişmemiş. Hat incelemesinin bulguları bbca434f'te kapanmış. İki eksik var, ikisi de belge: plandaki mimari harita maddesi yapılmamış ve ADR-100 md. 7 ekinde reddedilen seçenek ile gerekçe yok. Bu şartlar karşılanmadan push yok. Şartlar UYGUN planın kapsamında yeni commit'lerle karşılanır, sonra teslim kapısı yeniden yapılır (yeni kayıt dosyası, §10).

BULGULAR (önem sırasıyla):

1. [ANAYASA §10 (planlanan yapıldı mı), teslim kapısı madde 1] docs/planlar/GS.md "Anayasa / ADR etkisi (adım 0)" — plandaki "`docs/mimari-harita.md` ve harita artifact'i: voice → harness olay yolu" maddesi yapılmamış.
   - Kanıt: `git diff --stat main..HEAD -- docs/mimari-harita.md` boş.
   - Harita bugünkü durumu yanlış anlatıyor:
     - `docs/mimari-harita.md:106` webhook-worker için "Koşu bildirimlerini kurumun webhook'una teslim" diyor.
     - `:275` "Webhook: koşu durumu kurumun adresine" diyor.
     - `:135` harness tablo listesinde `webhook_deliveries` yok.
     - Voice satırında `voice_call_outcomes` yok.
     - voice → harness olay yolu (`voice.call_outcome_recorded` → `harness.on_call_outcome`) hiç yok.
   - ANAYASA §2 ve ADR-100 bu yolu artık yazıyor; harita onlarla çelişiyor.
   - Düzeltme: haritada şunlar güncellensin:
     - webhook-worker satırı: çalıştırma ve ses olayları;
     - voice satırı: yeni tablo;
     - olay yolu ve `/v1/audio/calls/*` dış okuması;
     - tarihçe tablosunda GS satırı.
   - Artifact'i TL tarafı günceller ya da TL'ye bildirilir. Haritayı Faz 2'ye bırakmak plan değişikliğidir; o yol seçilirse yeni sürüm, TL onayı ve tasarım kapısı gerekir.

2. [ANAYASA §10 › Anayasa / ADR incelemesi madde 5] docs/adr/README.md ADR-100 md. 7 (bbca434f) — K10 eki kararı yazıyor, ama gerekçesi ve reddedilen seçenek yok.
   - Kanıt: md. 7 yalnızca "security şart 1" atfını veriyor.
   - ADR'nin "Reddedilenler" satırı değişmemiş. Planın K10 alternatifi ("izinliyse sohbet anahtarı, `voice.calls.view`") ADR'de geçmiyor.
   - Gerekçe, `docs/denetim/2026-11-27-gs-security-veto.md` şart 1'in özü, ADR'de değil. İç anahtar kişinin oturumuna ya da işe bağlı; dış toplu okuma kurumun bilinçli verdiği anahtarla yapılmalı.
   - Düzeltme: md. 7'ye bir cümle gerekçe eklensin. Reddedilenlere "izinli portal / sohbet anahtarıyla okuma (`voice.calls.view`)" eklensin. Geri dönüş koşulu da yazılsın: K4 (a) anahtar kapsamı mekanizması gelince yeniden değerlendirilir. Bunlar TL onay satırlı bir ADR commit'iyle yapılır.

Anayasa / ADR incelemesi (adım 0 ve bbca434f; bu kapının parçası):
- ANAYASA §2 (3ed1da30):
  - `voice_call_outcomes` voice'a, harness sorumluluğu "kurum webhook'u (çalıştırma ve modül olayları — ilki ses, ADR-100)" olarak yazılmış.
  - ADR-100 md. 6 ile tutarlı. `test_modules.py` sahiplik testi yeşil.
  - Kapı daraltan, muafiyet ya da yoruma açık ifade yok.
  - §8 tablosunda değişiklik yok; yeni bağımlılık yok (`pyproject.toml`, `uv.lock`, `package.json` diff'i boş).
- ADR-100 md. 1–5 ve md. 6'nın düzeltmesi (bbca434f):
  - Yeni md. 6 docs/03 › Webhook ile ve kodla tutarlı: kayıt tekil, teslim en az bir kez, alıcı `id` ile tekilleştirir.
  - TL kararı `docs/denetim/2026-11-27-tl-karar-gs-faz1-kapanis.md`'de TL'nin sözüyle yazılı.
- md. 7'nin içeriği kodla tutarlı. `modules/voice/api/public.py:58-66` `org_api_key` sırası: kimlik → amaç (403) → girdi. Bunu `tests/db/test_call_outcomes_api.py:268` (`test_internal_keys_are_refused_before_org_token_and_input`) sabitliyor. Eksik yalnızca bulgu 2.
- `CLAUDE.md`, `.claude/` ve kural dosyaları değişmemiş:
  - kural dosyaları: `arch_rules.py`, `test_architecture.py`, `test_code_standard.py`, ön yüz kural testleri;
  - tabanlar: `backend/tests/baselines`, `frontend/src/baselines`, `db-roles.toml`;
  - eklenen `noqa`, `type: ignore` ya da `eslint-disable` yok.

Adım ↔ plan eşlemesi (commit dosya listeleri plan sürüm 8 tablosuyla karşılaştırıldı):
- 0 → 3ed1da30; 1 → 127cc331; 1b → ba3057c6; 2a → dd5f052b; 2b → 515b8ab5.
- 2c → 56c2a75d, 7e04918a, 7ac68250, 1c569d74, 60d3ebb8, c7d55c6d, 85c54c6d.
- 2d+2e → 305281db; 1c → 86483da3; 3 → bb2719bc; 3b → dc451514; 3c → 2a7846cf; hat düzeltmesi → bbca434f.
- Plan dışı dosya iki tane: `tests/fixtures/db.py` (305281db) ve `tests/test_proxy_allowlist.py` (dc451514). İkisinin de TL istisna kaydı var. fixtures/db.py bbca434f'te main'e döndü; `git diff main -- backend/tests/fixtures/db.py` boş.
- Webhook portu da main'e döndü; `git diff main -- backend/modules/harness/ports/core.py` boş.
- Sıra planla aynı: 2a önce, 2b → 2c → 2d, 1c → 3.
- 1c zincir incelemesi adım 3'ten önce yapılmış (`gs-inceleme-1c.md`, 86483da3).

Hat incelemesi (`gs-inceleme-faz1.md`) bulgularının durumu, bbca434f diff'inden:
- YÜKSEK, sonlu olmayan sayı → karşılandı.
  - `outcome.py` `_integer_value` ve `_money_value` içinde `math.isfinite`.
  - Test `test_outcome_schema.py:157` (inf, -inf, nan).
- ORTA, uçtan uca test → karşılandı (`test_call_outcomes_api.py:298`).
- ORTA, metni silinmiş bekleyen görüşme → karşılandı. `pg_call_outcomes.py` `_ONE` içinde `transcript_purged_at IS NULL`.
- ORTA, ölü `source_key` → karşılandı (port imzası main'deki hâliyle aynı).
- ORTA, belge → karşılandı (docs/11:173 "uygulanıyor", ADR md. 6 ve md. 7).
- DÜŞÜK → karşılandı (`_speaker_params`, boş satır).

§10 sırası (6. tur bulgu 5'in takibi):
- Her kod commit'i, commit anında UYGUN olan plan sürümünün dosya listesi içinde. tl_approval kayıt, SHA ve ata ilişkisini doğruladı.
- K10 ve 1c kodu sürüm 8 UYGUN'dan sonra yazılmış. Kanıtlar:
  - sürüm 6 ve 7 kayıtlarında `public.py`'de `org_api_key` yok;
  - `gs-inceleme-3-2` tabanı 86483da3;
  - 1c commit'i sürüm 8'den sonra.
- Ama iki kez kod dosya listesinden önce yazıldı, plan sonradan hizalandı:
  - 2d, sürüm 3 → 4 (4. tur);
  - adım 3, sürüm 5 → 6 (6. tur bulgu 5).
  - 7e04918a'daki §8 ihlali (düz adımda DB yazımı) da sürüm 3 ile commit'lenmişti; 7ac68250'de kapandı.
- Commit düzeyinde kapısız kod yok. "Durulur" kuralı yazmadan önce değil, commit'ten önce uygulanmış. Kayıt ve karar etkilemez; ÖNERİLER'de.

Sahiplik ve trailer'lar:
- 28 commit'in hepsinde `TL onayı:` var. Kod ve alan belgesi commit'lerinin hepsinde `Denetim:` ve sahip dışı yollar için `TL istisnası:` var.
- Kayıtlar: `tl-karar-gs-ana-oturum`, `-fikstur`, `-proxy-testi`, `-faz1-kapanis`.
- Kapalı listedeki dosyalar `Bağlı dosya:` satırıyla girmiş: üretilen tipler (127cc331, 56c2a75d) ve `infra/limits.toml` kısıt satırı (305281db).
- Göç başı tek: `alembic heads` → `0114 (head)`.
- Yönetici kapanış kararı ve `Yönetici kararı:` satırı yok; denetlenecek kayıt yok.
- Dış yüzey onayları kayıtlı: `gs-dis-sozlesme-api`, `-api-2`, `-api-3`, `-webhook` (ŞARTLI), `-webhook-2` (VAR). Security vetosu ve eki kayıtlı.

Kod ölçümleri (§3–§7):
- Yeni tablo `voice_call_outcomes` (0114):
  - RLS, FORCE, USING ve WITH CHECK politikası, `REVOKE ALL … FROM hisar_ro`, downgrade var.
  - docs/02 güncel.
  - Politikadaki f-string yalnızca `_CURRENT_TENANT` sabitini koyuyor, tablo adını değil.
- Dosya boyutları:
  - Yeni dosyaların hepsi 400 satırın altında.
  - `modules/voice/ports.py` 392 (300 bölünme sinyalinin üstünde, sınırın altında).
  - `studio/contract/outcome.py` 366.
- 3c sonrası router ince (`api/voice/agent.py` 82 satır). İş kararları `views/voice_ticket_service.py`'de; görünüm yalnızca `contract` ve `ViewScope` kullanıyor.
- `harness/domain/webhook_delivery.py` → voice `contract`: §4 katman tablosunda domain → `modules.*.contract` izinli.
- Hata kodları docs/03 tablosunda (1359, 1498, 1499) ve `errors-voice.ts:48,51`'de.
- Dış sözleşme testi `reason` için kesin metne değil özelliğe bakıyor (`test_call_outcomes_api.py:141-142`, `:332`).

Dağıtım notu: `infra/host/update.sh:176-187` sırası `make migrate` → `make up-app`. Bu, bütün uygulama servislerini birlikte kurar: iki yeni kısıt anahtarı (§7.10) için bütün servisler, webhook-worker da voice-worker'la aynı adımda. Planın "aynı anda ya da önce" koşulunu karşılıyor; bakım penceresinde de aynı. Sunucuda iki göç var (0113 CHECK genişletmesi, 0114 tablo).

Şartların durumu (önceki kayıt `docs/denetim/2026-11-27-gs-tasarim-8.md`, UYGUN; öneriler):
- Security şart 1 (`org_api_key`, adım 3 commit'inden önce) → karşılandı: `public.py:58`, bb2719bc.
- public-api-engineer test notu (`reason` özellikle sabitlenir) → karşılandı (yukarıda).
- Security DÜŞÜK önerileri → karşılandı:
  - `check-routes.sh` deny satırları (dc451514);
  - desen pytest'te sabit (`test_proxy_allowlist.py`).
- 6. tur bulgu 3 (router iş kararı) → karşılandı: K11, 3c (2a7846cf). Hat incelemesi davranış farkı bulmadı.

ŞARTLAR (UYGUN için):
1. Bulgu 1: `docs/mimari-harita.md` GS ile güncellenir: webhook-worker ve harness satırları, voice tablosu, voice → harness olay yolu, dış okuma, tarihçe satırı. Artifact'in durumu TL'ye bildirilir.
2. Bulgu 2: ADR-100 md. 7'ye gerekçe, reddedilen seçenek (izinli portal / sohbet anahtarı, `voice.calls.view`) ve geri dönüş koşulu yazılır. Commit TL onay satırlı olur.
Sonra teslim kapısı yeniden yapılır: `git diff bbca434f..HEAD` yalnızca bu iki belgeye dokunmalı.

ÖNERİLER (karar etkilemez):
- Anayasa boşluğu, TL'ye (önceki kapılarda da yazıldı; şimdi daha belirgin):
  - ADR-098 ek 5 madde 4 `TL istisnası:` için "Emsal oluşturmaz; aynı tür istisna ikinci kez gerekirse kapalı listeye ADR ekiyle girer" diyor.
  - "Kod ana oturumda" istisnasının artık sekiz kaydı var: 2026-11-26 `ana-oturum`, `gh`, `kg`, `kt`, `kv`; 2026-11-27 `ck`, `gs`, `kg-adim8`.
  - Kapalı liste dosya yolu listesi; rol istisnası ona sığmıyor.
  - Bu, §11 / ADR-098'e genel bir madde ya da açık bir ret gerektiriyor. GS planının İleride maddesi bunu zaten söylüyor.
- Kayıt biçimi:
  - Bazı kayıtların başına yönetici başlığı eklenmiş (`# … (kaydı aynen)`, Tarih, `---`): `gs-tasarim-6/7/8`, `gs-inceleme-1c/2d/3/3-2/faz1`, `gs-dis-sozlesme-api*`, `gs-security-veto*`. tasarim-1..5 kayıtlarında böyle bir başlık yok.
  - README "değiştirilmeden" diyor. Denetmen metni bozulmamış görünüyor, ama başlık ya kaldırılsın ya da README'de izinli biçim olarak tanımlansın.
  - Aynenliği asıl çıktılarla karşılaştıramadım (doğrulanamayan).
- 2b zincir noktası (2b → 2c) incelemesinin ayrı kaydı yok. Tek kanıt `gs-inceleme-2c.md:65` "2b reviewer notları" satırı. Zincir noktası incelemeleri de kayda yazılsın (ADR-098 ek 5 madde 2: teslim kapısı zincir noktalarının sonucuna bakar).
- Kodun dosya listesinden önce yazılması iki kez oldu (2d, adım 3). "Dur ve rapor et" yazmadan önce uygulanmalı (§10 "durulur").
- Faz 2 için:
  - `modules/voice/ports.py` (392) yeni ekleme öncesi `ports/` paketine bölünsün (§4.1, 400 sınırı);
  - `outcome.py` (366) büyürse tür kayıt defteri ayrı dosyaya alınsın.
- `/v1/runs` `_api_only` yalnızca `portal-chat` ve `embed`'i reddediyor (`gs-dis-sozlesme-api-2.md:78`). Bu GS kapsamında değil ve GS İleride listesinde de yok. agent-engineer ve security için ayrı bir plan adayı olarak TL'nin listesine yazılsın.
- `harness/adapters/pg_webhooks.py` `add_delivery`: kaynak anahtarsız yolda olamayacak `None` için `RuntimeError` dalı var. Kaynak anahtarsız ekleme `UUID` dönen ayrı bir fonksiyon olursa dal kalkar (§4.2).

Koşulan testler (kendi koşumum, çalışma ağacı = bbca434f):
- Backend (`backend/`):
  - `uv run --frozen pytest -q` → 0, "3973 passed, 11 skipped, 45 deselected";
  - `ruff check .` → 0;
  - `ruff check --config pyproject.toml ../evals ../infra` → 0;
  - `alembic heads` → `0114 (head)`.
- voice-agent: `ruff check .` → 0; `pytest -q` → 0, "58 passed".
- Ön yüz (`frontend/`):
  - `npm run gen:types` ve `git diff --exit-code` iki `*.gen.ts` → 0;
  - `npx tsc -b --noEmit` → 0;
  - `npm run lint` → 0;
  - `npx prettier --check src e2e` → 0;
  - `npx vitest run` → 0, "162 files, 661 passed" (todo yok).
- Bağımlılık taraması: `infra/security/pip-audit.sh` → 0; `npm audit --omit=dev --audit-level=high` → 0.
- Kayıt: `python3 .github/scripts/tl_approval.py main HEAD` → 0, "28 commit denetlendi, 0 sorunlu".
- Plan: `git diff bfa75930 -- docs/planlar/GS.md` → boş.
- Koşulmadı: E2E (kural gereği), `make proxy-test` (canlı yığın; yöneticinin 3b ölçümüne dayanıyor).

Doğrulanamayan risk:
- Kayıtların denetmen ve reviewer çıktısıyla aynı olduğu (asıl çıktılar elimde yok).
- Traefik yollarının canlı davranışı (yalnızca yöneticinin `make proxy-test` sonucu).
- `PgAssistantCatalog.get(..., version=…)`'in gerçek uygulaması bilet yolunda koşmuyor (API testi sahte katalog kullanıyor).
- Üretimdeki dar `webhook_jobs_client()` eşlemesiyle uçtan uca kuyruk davranışı.
- `make up-app` sırasında voice-worker webhook-worker'dan önce ayağa kalkarsa, kuyruklanan `harness.on_call_outcome` işlerinin eski webhook-worker'daki davranışı. Pencere kısa, ölçülmedi.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/GS.md
- /Users/salihyakici/Documents/hisar/docs/mimari-harita.md
- /Users/salihyakici/Documents/hisar/docs/adr/README.md (ADR-100, satır 4991–)
- /Users/salihyakici/Documents/hisar/docs/ANAYASA.md (§2, satır 87 ve voice satırı)
- /Users/salihyakici/Documents/hisar/backend/modules/voice/api/public.py
- /Users/salihyakici/Documents/hisar/backend/apps/portal_api/views/voice_ticket_service.py
- /Users/salihyakici/Documents/hisar/backend/modules/voice/ports.py
- /Users/salihyakici/Documents/hisar/backend/modules/harness/adapters/pg_webhooks.py
- /Users/salihyakici/Documents/hisar/infra/host/update.sh
