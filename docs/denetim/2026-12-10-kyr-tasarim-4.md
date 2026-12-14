# KYR tasarım kapısı — 4. tur, denetmen kararı (aynen)

PLAN SÜRÜMÜ: `79b3b3a174c2c815a21c74868901f9cb495df389` — `docs/planlar/KYR.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Sürüm 5 yalnızca adım 16'yı ekliyor. Taslakla deneme ve formdaki taslakla değerlendirme `guard_enabled: false` taşıyorsa artık `studio.assistants.manage` de aranacak. Bu, güvenlik danışmanının adım 7'deki şartını, TL'nin üç kararıyla birlikte karşılıyor. Plandaki her "bugün" ölçümü HEAD'de doğrulandı: satır numaraları, izin adları, hata metni ve işçi yolu tutuyor. Ek 6 madde 5(a) ile çelişki yok. Sahiplik tek role (platform-engineer) ait. Etki haritası eksiksiz. Teslimde doğrulanacak tek bir test ayrıntısı TESLİM NOTU olarak yazıldı.
BULGULAR (önem sırasıyla): yok (tek kalem aşağıda TESLİM NOTU).

Doğrulananlar (kanıt):
- TL onayı plan commit'inde var. `79b3b3a1` iletisi: `TL onayı: 2026-12-10 — "Onaylı, denetmene gönder (Önerilen)"`. Kademe kararı da aynı satırda. Plan dosyası o commit'ten bu yana değişmedi (`git diff 79b3b3a1 HEAD -- docs/planlar/KYR.md` boş).
- Şartın kaynağı doğru aktarılmış. `92a39642` iletisindeki `Danış: security — ŞARTLI UYGUN … şart (teslimden önce): taslak önizleme yolu (chat_calls, CHAT_DRAFT) guard_enabled:false'u asistan izni olmadan açıyor — TL kabulü ya da (C) ile ASSISTANTS_MANAGE denetimi`. Plan bunu (C) türü olarak işliyor (ADR-102 madde 2: yetki).
- Bugün ölçümleri HEAD'de tutuyor:
  - `backend/modules/conversations/services/chat_calls.py:99-101` ve `:131-134`: taslakta yalnızca `actor.require(Perm.CHAT_DRAFT)` ve `_validated` var, başka izin denetimi yok.
  - `studio/contract/definition.py:291` `guard_enabled=bool(...)`, `:264` `is not False`.
  - İzin adları: `hisar_core/permissions.py:47,63,69`. Varsayılan rollerde `:130,:144`; ikisi de `_A`.
  - Hata: `hisar_core/identity.py:47-50` `AppError("forbidden", 403, "Bu işlem için yetkin yok")`.
  - Uç haritası: `access_map.py:32-33,44`.
  - Değerlendirme: `evaluation_service.py:116-160` `start` yalnızca `EVALUATION_MANAGE` ve `require_level(USE)` arıyor; `:128-129` test / üretim hedefinde `draft = None`.
  - İşçi: `runner.py:49-53` kimliği `permissions=None` ile kuruyor, yani rol varsayılanları geçerli.
  - Harness: `assistant_resolver.py:91-110` `_draft` yalnızca `is_portal_chat` çağıranı kabul ediyor; `CallerKey` izin taşımıyor. Denetimin portal tarafında olması bu yüzden zorunlu ve doğru.
- Ek 6 madde 5(a) ile uyumlu. `docs/adr/README.md:5578`: "asistanı düzenleyebilen herkes (`studio.assistants.manage`) o asistan için korumayı kapatabilir". Adım 16 aynı izni taslak yoluna uyguluyor; ADR metni değişmiyor. Kademe ile izin arasındaki fark (docs/03:2575 "ya da `düzenler` kademesi") TL kararıyla bilerek kabul edilmiş ve risk notunda yazılı.
- Mimari ve §6 madde 0 açısından sorun yok:
  - Yardımcı studio sözleşmesinde, `can_change_access` ve `require_level` emsalinin yanında tek kopya; iki kullanıcısı var.
  - conversations (`chat_calls.py:34`) ve evaluation (`evaluation_service.py:47`) studio sözleşmesini zaten içe aktarıyor. Yeni modül bağımlılığı yok (B1).
  - Yeni izin, uç, şema, üretilen tip ya da metin yok.
- Yeni kullanıcı metni olmadığı iddiası doğru. `frontend/src/lib/errors.ts:39` `forbidden` metni zaten var. Akış yolunda da hata SSE açılmadan yükseliyor: `chat.py:80` çağrısı `sse_response`'tan önce bekleniyor. Bu bugünkü `CHAT_DRAFT` yoluyla aynı.
- Etki haritası yeniden ölçüldü:
  - Plandaki aramalar (`\.preview(|\.evaluation(|calls\.assistant(|CHAT_DRAFT`, `definition_in(`) yalnızca `chat.py:52,58,80,85`, `runs_assistant_probe.py:52`, `api/studio/assistants.py:114,124,258,276` ve `api/evaluation/evaluations.py:107-108`'i buluyor. Hepsi haritada ya da "değişmez" gerekçeli. `connections/mcp.py:264` ilgisiz bir `preview`.
  - Taslak gövdesini `guard_enabled: false` ile gönderen mevcut test yok (`git grep guard_enabled -- backend/tests evals`). `test_skills_api.py:126` açık taslak kullanıyor, etkilenmez.
  - Ön yüzde değişiklik yok.
- Sahiplik ve sıra:
  - Bütün dosyalar platform-engineer'ın: studio, conversations, evaluation; `tests/contracts/<m>`; `tests/portal_api` (test edilen kodun sahibi); docs/03 kodla aynı commit'te.
  - docs/03 değişikliği yalnızca portal bölümünde; dış yüzey değil.
  - 9 → 16 → 10 sırası uygun. Adım 9'un commit'lenmemiş dosyaları (guard, `platform/contract/records.py`, docs/05) adım 16'nın dosyalarıyla ayrık.
- Test planı §9'a uygun: sözleşme seviyesi, sahte ve Postgres (`tests/contracts/conversations/test_chat.py:54` `params=["sahte", "postgres"]`), özel izin kümesi (`Principal.permissions`, `identity.py:36`). Hedefli koşudaki dosyaların hepsi var. E2E yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-10-kyr-tasarim-3.md`, sürüm 4 @ 6f64b7cd, UYGUN; plan değiştiği için düştü):
- O kaydın TESLİM NOTU 1 (izin adı `studio.assistants.manage`) geçerliliğini koruyor. Sürüm 5'in yeni satırları doğru adı kullanıyor. Teslimde `git grep -n "platform.assistants.manage"` aramasının boş dönmesi beklenir; arama kayıt dosyalarını dışarıda tutar.
- Güvenlik danışmasının adım 7 şartı: plan düzeyinde karşılandı (adım 16, kabul 10). Kodda karşılanması teslimde, adım 16 commit'i ve `Danış:` satırıyla doğrulanır.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır):
1. `tests/contracts/evaluation/test_probe.py` (adım 16, işçi yolu testi): "`ASSISTANTS_MANAGE`'siz kimlik → 403" vakasında kimlik `CHAT_DRAFT` (ve `CHAT_USE`) taşımalı, `ASSISTANTS_MANAGE` taşımamalı. Bunun için `Principal(…, permissions=frozenset({...}))` kullanılır.
   - Neden: varsayılan rollerde `CHAT_DRAFT` ile `ASSISTANTS_MANAGE` hep birlikte var ya da hep birlikte yok (`permissions.py:130,144`). Üye rolüyle kurulan bir kimlik 403'ü mevcut `CHAT_DRAFT` denetiminden alır ve yeni denetimi ölçmez.
   - Aynı ayırt edicilik `test_evaluations.py`'deki `start` 403 vakası için de geçerli: kişide `EVALUATION_MANAGE` ve asistanda `kullanır` kademesi olmalı, 403 yalnızca eksik `ASSISTANTS_MANAGE`'ten gelmeli.
   - Karşılayan adım: 16.

ÖNERİLER (karar etkilemez):
- Planın "Anayasa / ADR etkisi" bölümündeki "yeni yetki kuralı getirmez" cümlesi tam doğru değil. Adım 16 taslak yoluna koşullu yeni bir denetim ekliyor; Ek 6 madde 5(a) ise yalnızca kapatma yetkisini yazıyor. ADR değişikliği zorunlu değil, çünkü docs/03 Yetki cümlesi adım 16'da güncelleniyor. Yine de Ek 6'ya bir sonraki dokunuşta taslak yolu kuralı tek cümleyle eklenirse ADR ile docs/03 aynı şeyi söyler.
- `EvaluationService.start` içinde yeni denetimin, set boş / koşu sürüyor / günlük sınır hatalarına göre yeri planda sabit değil; bu bir uygulama kararı (A). 403'ün bu iş kuralı hatalarından önce gelmesi, izni olmayan kişiye asistanın durumu hakkında bilgi vermez.
- Kapsam dışı gözlem (planda yazılı, değişmez): değerlendirme işçisi izinleri rol varsayılanlarından okuyor. Özel rolde `ASSISTANTS_MANAGE` taşıyan üye, `start`'tan geçse bile işçide 403 alır. Bugünkü `CHAT_DRAFT` ile aynı sınır. Teslim raporunda TL'ye ayrı soru olarak bildirilmeli.
