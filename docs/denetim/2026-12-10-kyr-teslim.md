# KYR teslim kapısı — 1. tur, denetmen kararı (aynen)

PLAN SÜRÜMÜ: `1a99154e53155caed731005d80abaa641dc7d798` — `docs/planlar/KYR.md` (sürüm 6); teslim HEAD `137c649742d2a1ce2f9915ccbb2c27531179492d` (dal claude/kyr, kapsam `0dad3a7d..HEAD`, 45 commit)
KARAR: ŞARTLI UYGUN
ÖZET: KYR'nin 19 adımı ve uygulama düzeltmeleri planla aynı kapsamda yapılmış. Beş TESLİM NOTU karşılanmış, kapılar yeşil (bir altyapı kesintisi dışında, o da dosya tek başına koşulunca geçti), tabanlara ekleme yok, göç başı tek. Bir anayasa ihlali var: adım 9 commit'i (`7dbe567e`) `input_text`'i hem taşıyor hem davranışını değiştiriyor (§4.2.12). Buna dayanan yönetici kararı kaydı da değişikliği "davranış aynı" diye yazıyor. Kod doğru ve testli; düzeltme gerektiren şey commit yapısı ve kayıt. Bu yüzden ŞARTLI UYGUN; şartlar aşağıda.

BULGULAR (önem sırasıyla):
1. [ANAYASA §4.2.12; teslim kapısı madde 12] `7dbe567e` — `backend/modules/guard/domain/messages.py:52-69` (taşınan `input_text`), kaynak `backend/modules/guard/services/gateway.py` (`7dbe567e^`, satır 176-186) — Taşıma ve yeni davranış aynı commit'te.
   - Sorun: `input_text` gateway.py'den domain/messages.py'ye taşınırken mantığı da değişti. §4.2.12: "düzeltme ve yeni davranış ayrı commit'tir".
   - Kanıt (eski gövde): `return call.texts[-1] if ends_with_user(call.rows, text_roles(call.texts, call.rows)) else None`.
   - Kanıt (yeni gövde), iki yeni dal:
     - roller biliniyorsa ayrıca `roles[-1] == USER` şartı;
     - roller bilinmiyorsa sistem satırı metnini dışlayan `system = {…}` süzgeci.
   - Davranışın değiştiği durumlar:
     - Son satır içeriği boş kullanıcı satırıysa eski kod son metni (sistem metni olabilir) dönerdi, yeni kod `None` döner.
     - Roller bilinmiyorsa ve son metin bir sistem satırının metniyse eski kod onu dönerdi, yeni kod `None` döner.
   - Commit iletisi bunu kendisi söylüyor: "input_text domain/messages.py'ye taşındı (davranışsız; …) ve sistem metnini hiçbir yolda seçmez".
   - Davranışın kendisi planlanmış ve testli: plan :579-581 ve :903 "sistem metni yargılanmaz"; test `tests/modules/guard/test_redirect_domain.py:90-100`. Ama plan :579 "`input_text(call, mode)` … değişmez" diyor.
   - Düzeltme: Dal denetimli olduğu için yeniden yazılmaz (rebase yok). Bkz. Şartlar 1.

2. [ADR-102 madde 2 (A); §12] `docs/denetim/2026-12-10-yonetici-karar-KYR-adim9.md` madde 1 — Kayıt gerçekleşeni yanlış anlatıyor.
   - Sorun: Kayıt "imza `(texts, rows, mode)`, davranış aynı, başka tüketici yok" diyor. Yukarıdaki iki dalda davranış değişti. Plan da "`input_text` değişmez" diyor. Yani bu, plan metniyle gerçekleşen arasında davranışlı bir fark.
   - Kanıt: bulgu 1'deki diff.
   - Düzeltme: Eski kayıt değişmez (§12). Bkz. Şartlar 2.

Şartlar (ŞARTLI UYGUN'un kalkması için; kod değişikliği istemez):
1. TL'ye tek soru: `7dbe567e`'deki taşıma + davranış karışımı kayıtla kabul mü, yoksa başka bir yol mu? Karar `docs/denetim/2026-12-10-tl-karar-KYR-input-text.md` olarak yazılır.
2. Yönetici yeni bir düzeltme kaydı yazar: `docs/denetim/<tarih>-yonetici-karar-KYR-input-text-duzeltme.md`. Kayıt iki dalı, plan :579 farkını ve testi (`test_redirect_domain.py:90-100`) adıyla yazar. Türünü de belirtir: planlanan "sistem metni yargılanmaz" davranışından türeyen bir değişiklik mi (A), yoksa (C) mi? Tür belirsizse (C) sayılır ve TL kararına bağlanır.

Şartlar karşılanınca yeniden çağrılırım. Kodda ve testte değişiklik beklenmiyor.

Şartların durumu (önceki kayıtlar):
- **Tasarım-3 not 1 (izin adı): karşılandı.** `git grep -n "platform.assistants.manage" -- ':!docs/planlar' ':!docs/denetim'` boş döndü (rc=1).
- **Tasarım-4 not 1 / tasarım-5 not 1 (adım 16, ayırt edici izinler): karşılandı.** `b443610d`:
  - `tests/contracts/evaluation/test_evaluations.py` `person()`: `EVALUATION_MANAGE, CHAT_USE, CHAT_DRAFT` var, `ASSISTANTS_MANAGE` yok → 403. Koşu açılmıyor, denetim kaydı ve kuyruk değişmiyor. İzin verilince geçiyor.
  - `tests/contracts/evaluation/test_probe.py` `drafter`: `CHAT_USE, CHAT_DRAFT` var, `ASSISTANTS_MANAGE` yok → 403. Asistana çağrı gitmiyor.
  - `tests/contracts/conversations/test_chat.py` dört yolun hepsi aynı biçimde ölçülüyor.
- **Tasarım-5 not 2 (paket iletisi): karşılandı.** `7e81a761`:
  - `package.py:154-155` `_bad`'e öneksiz metin veriyor.
  - `test_guard_choice_message_is_exact`, beş durumda `(code, status, message) == ("validation_error", 422, "Paket: guard_profile / semantic_guard / guard_enabled pakette taşınmaz (kurumun asistanında seçilir)")` ölçüyor. Tek önek, tam eşitlik.
  - Taşıma `fb2b09da`'da ayrı ve davranışsız: şablon iletisi aynen, `_GUARD_CHOICE` → `GUARD_CHOICE_FIELDS`.
  - Sabitin yeri planda "ör." olarak geçiyordu; seçim `yonetici-karar-KYR-adim18.md`'de kayıtlı.
- **Tasarım-5 not 3 (düzeltmeler, Danış, veto): karşılandı.**
  - `137c6497` (`metrics.py`, platform-engineer yolu) ve `7b6f4f03` (`try-result.tsx`, frontend-engineer yolu) `Yönetici kararı: …-duzeltmeler.md` satırını taşıyor.
  - `733f4df6` ve `7e81a761` `Danış: security — UYGUN` satırını taşıyor. `733f4df6` "bütünsel kayıt bulgu 1 kapandı … veto kalktı" diyor, `7e81a761` "bulgu 2 kapandı" diyor.
  - `fb2b09da` (davranışsız taşıma) Danış satırı taşımıyor; adımın güvenlik onayı 18.2'de.
- **Commit başına güvenlik şartları (adım 5, 6, 7, 9): karşılandı.**
  - 5, 6 ve 9'un iletileri "bu commit'te karşılandı" diyor. Adım 9 için kodda doğruladım: `redis_redirect_memory.py:46` `GET` kullanıyor, `EXISTS` kullanmıyor.
  - Adım 7'nin şartı adım 16 ile karşılandı.

Ölçümler (bu HEAD, kendim koştum):
- **Kayıt ve plan:**
  - `python3 .github/scripts/tl_approval.py 0dad3a7d HEAD` → 0 ("45 commit denetlendi, 0 sorunlu"); `origin/main HEAD` → 0 (51 commit).
  - `git diff 1a99154e -- docs/planlar/KYR.md` boş.
  - Merge `0dad3a7d`: `git diff 4a10d2dd 0dad3a7d` yalnızca plan ve kayıt dosyalarını gösteriyor (merge temiz).
- **Arka uç:**
  - `uv run --frozen pytest -q tests/test_architecture.py tests/test_modules.py tests/test_code_standard.py tests/test_type_checking.py tests/test_openapi_contract.py tests/test_litellm_config.py` → 0 (153 passed, 11 skipped).
  - `uv run alembic heads` → tek baş `0116`. Göç downgrade'li; docs/02 güncel.
  - `ruff check . ../evals ../infra` → 0.
  - Tam takım (yönetici koştu, çıktı `/private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/kyr-full-backend.txt`): 4760 passed, 1 error. Hata `fresh_bucket` kurulumunda: `botocore … (503) CreateBucket … Service Unavailable` (MinIO testcontainer). KYR bu dosyalara dokunmuyor (`git diff 0dad3a7d..HEAD --stat -- …test_attachments.py backend/tests/fixtures` boş). Dosyayı tek başına koştum → 6 passed.
- **Ses ajanı:** ruff 0, pytest 61 passed.
- **Ön yüz:**
  - `npx tsc -b --noEmit` 0, `npm run lint` 0, `npx prettier --check src e2e` 0.
  - `npm run gen:types` + `git diff --exit-code` → 0 (üretilen dosyalar güncel).
  - `vitest run` enum-maps, i18n-keys, architecture, code-standard → 83 passed. S18a 0 ihlal, todo yok.
  - `enumMap` eklemelerinde `!` ya da `as` yok.
  - Tam takımda düşen üç test (`kyr-full-vitest.txt`) "Test timed out" idi. Üçünü tek başına koştum → 11 passed.
- **Tabanlar ve boyut:**
  - Taban, izin listesi, kural dosyaları, `pyproject.toml` ve `package.json`'da değişiklik yok. Taban taşıma satırı gerekmiyor.
  - Yeni `type: ignore` yalnızca `tests/portal_api/api/test_guard_api.py:222`'de. Testler pyright kapsamı dışında; var olan desenin aynısı.
  - Ürün kodunda 400'ü aşan dosya yok: `definition.py` 400, `guard/services/gateway.py` 387. 400'ü aşan arka uç test dosyaları §4 madde gereği sınır dışı.
- **Sahiplik:** Her commit sahibinin yolunda. Üretilen dosyalar `Bağlı dosya:` satırlı. Adım 10 iki ardışık commit (`75f361d4` → `7e67d08b`). Dış yüzey onayları `public-api-engineer onayı:` satırlarıyla (adım 2, 3, 12, 14, 17).

TESLİM NOTLARI: — (karar UYGUN değil)

ÖNERİLER (karar etkilemez):
- **docs/03, :1558 ve :2686 (2026-12-10 duyuru satırı).** "Ret metni yazdıysa `message` o metin" koşulsuz okunuyor. Adım 17 sonrası akış içi sentetik işarette metin taşınmıyor. Agent-service paragrafı (`227d1c00`) açıklık cümlesini aldı; bu iki satıra da "yalnızca geçidin kendi engel yanıtlarında" eki public-api-engineer yolunda eklenebilir. Yayımlanmış davranışta bu yol zaten sabit metindi, yani sözleşme kırılmıyor.
- **`fb2b09da` iletisi.** Yer seçimi "uygulama kararı A" diye anılıyor ama `Yönetici kararı:` satırı yok; kayıt sonradan `93a47092`'de yazıldı. Sonraki işlerde kayıt, uygulayan commit'ten önce yazılmalı.
- **`redis_redirect_memory.py:27-30`.** Bozuk JSON'da `except ValueError: return ()` sessizce ıskalıyor (`redis_stream_state.py:31-34` emsali). Bellek önbellek niteliğinde, ama araç turunda talimat sessizce düşer. Uyarı logu ya da sayaç eklenmesi ayrı bir işte değerlendirilebilir (§4.2.6).
- **Teslim raporunun açık takipleri.** Yöneticinin listesi doğru ve karar etkilemiyor. Dağıtım sırası (guard ve LiteLLM aynı pencerede, guard önce) ile chatkey boşaltmada admin kullanıcısı yerine TTL bekleme (güvenlik DÜŞÜK) sunucu dağıtım notuna yazılmalı.
