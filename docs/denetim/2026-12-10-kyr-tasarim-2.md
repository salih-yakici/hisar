# KYR tasarım kapısı (2. tur) — denetmen kararı (aynen)

PLAN SÜRÜMÜ: `5aa12095f3713e12c79e95742121b3384b5d7e7e` — `docs/planlar/KYR.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: 1. turun dokuz bulgusu karşılandı ve kurum düzeyindeki kapatma anahtarı güvenli kurulmuş. Kod izni yok; üç şart var. (1) Asistan başına "Koruma kapalı" yeni bir yetki açıyor: kişisel veri maskesi ve profilin engel kuralları kaldırılabiliyor, ama hangi iznin gerektiği yazılmamış. (2) Adım 10'daki iki sahipli commit için "istisna değil" deniyor; bu yanlış. (3) Ek 6 madde 5, ADR-104 madde 4'ü ve §7.13'ü adıyla anmıyor.

BULGULAR (önem sırasıyla):

1. [ANAYASA §7.18, §10 (C: güvenlik, kiracı ve yetki)] Plan › Tasarım D "Asistanda Koruma kapalı" ve adım 6: `guard_enabled: false` yazmak için hangi iznin gerektiği tanımsız.
   Kanıt:
   - Asistan tanımı `Perm.ASSISTANTS_MANAGE` ile yazılıyor (`backend/hisar_core/permissions.py:130`).
   - Koruma kuralları ayrı izinle, `GUARDRAILS_MANAGE` ile düzenleniyor (`:121`).
   - Kurum özel rol kurabiliyor (`backend/modules/platform/domain/access.py:75` `role_permissions`, `default_roles.py`). Yani yalnızca asistan izni olan, koruma izni olmayan bir rol olabilir.
   - Bugün bu rol yalnızca var olan bir profili seçebiliyor ya da `semantic_guard` ile yalnızca anlamsal katmanı kapatabiliyor. `without_semantic` (`floor.py`) kişisel veri ve kelime / kalıp kurallarını korur.
   - Yeni seçenekle aynı rol, profilin kişisel veri maskesini ve engel kurallarını o asistan için tümden kaldırabilir (`effective(…, enabled=False)` → yalnızca taban; taban çoğu kurumda `EMPTY_FLOOR`).
   - Plandaki "Kim kapatabilir" satırı yalnızca kurum anahtarını tartışıyor.
   Düzeltme: plan yetkiyi açıkça yazsın. Öneri: `guard_enabled` false'a çekilirken `actor.require(Perm.GUARDRAILS_MANAGE)`, ayrıca 403 testi ve ön yüzde `can()`. Ya da "asistan izni yeter" diye TL kararı ve gerekçesi yazılsın. Her iki yolda Ek 6 madde 5(a)'ya ve security danışmasına (adım 15) girsin.

2. [team-workflow › Sahiplik matrisi, Kayıt ve trailer; ADR-098 ek 5 madde 4] Adım 10'da devops (`infra/litellm/*`) ve test-engineer (`backend/tests/test_litellm_config.py`) yolları tek commit'te; plan bunu "iki sahibin kendi yolları (istisna değil)" diye niteliyor.
   - Kural her commit'in yalnızca sahibinin yollarına dokunmasıdır. İstisna ya kaynağa bağlı dosyalar kapalı listesidir (bu dosyalar listede yok) ya da TL'nin tek seferlik kararıdır.
   - Emsal: `docs/denetim/2026-11-27-gs-tasarim-5.md` madde 2 aynı durumda `TL istisnası:` satırı istedi.
   Düzeltme: iki yoldan biri seçilsin.
   - TL istisnası: `docs/denetim/` kaydı ve iletide `TL istisnası: <tarih> — "<söz>" — backend/tests/test_litellm_config.py (sahip: test-engineer, danışıldı; kayıt …)`.
   - Ya da iki commit; ara durum ve sırası planda yazılı.

3. [ANAYASA §10 (ADR biçimi), §7.13, §16 büyüme yolu] Ek 6 madde 5'te iki eksik var.
   - (a) İstisna "KS T4" diye bir plan etiketine yapılıyor. Kabul edilmiş ADR metni ADR-104 madde 4'tür ("kapatılamaz taban … taban her kipte uygulanır"). Ek, hangi maddeyi nasıl daralttığını adıyla yazmalı ki ana metinle çelişmesin.
   - (b) Kurum anahtarı geçitteki kişisel veri maskesini de kapatıyor. §7.13 madde 13 dış (frontier) model açıldığında maskelemeyi "kurumun isteğe bağlı koruma kuralından bağımsız", zorunlu kılıyor. ADR-104'ün §7.13(d) notu da bunu kapalı-hata kural katmanına bağlıyor.
   - Bugün dış model kapalı olduğu için ihlal yok. Ancak ekte "kurum anahtarı §7.13 zorunlu maskelemesini kapsamaz; dış model kararı bunu ayrıca kurar" cümlesi yoksa, anahtar ileride o kararı tıkayan bir varsayım olarak kalır.
   Düzeltme: madde 5'e "ADR-104 madde 4'teki 'kapatılamaz taban' yalnızca şu istisnayla daralır: …" ve §7.13 cümlesi eklensin.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-10-kyr-tasarim.md`, sürüm 2 @ 5a94e917):
- Bulgu 1 (yardımcı çağrılara talimat sızması) → karşılandı. Bellek anahtarına yargılanan isteğin değiştirilmemiş ilk sistem iletisinin özeti girdi. Yönlendirici ve kaynak denetimi (`ROUTER_PROMPT`), özet ve alt asistan ıskalar. Testler adım 9 ve adım 14 (b'), kabul 2.
- Bulgu 2 (yargıç anahtar önbelleği) → karşılandı. Adım 10 › Dağıtım 2: `guard:chatkey:*` boşaltılır, sayı 0 ile doğrulanır, olmazsa `CALL_KEY_TTL_S` beklenir. İkinci katman olarak `guard:judgekey:<sha256>`. LiteLLM `user_api_key_hash` gerçekten SHA-256 (`proxy/_types.py:265-271`).
- Bulgu 3 (`test_litellm_config.py` adımı) → karşılandı (adım 10, beklentiler yazılı). Commit biçimi 2. bulguda.
- Bulgu 4 (taban + profil konu birleşimi) → karşılandı. Birleşim taraf başına, talimat profilden, testler adım 3'te, kabul 5.
- Bulgu 5 (`gateway.py` ≤ 400) → karşılandı (`domain/redirect.py`, `services/redirect_stage.py`).
- Bulgu 6 (Ek 4 (a) ilişkisi) → karşılandı (Ek 6 madde 3, reddedilenler).
- Bulgu 7 (`COUNTED`, `DETECTED`, `/v1/moderations`) → karşılandı (adım 3, adım 12).
- Bulgu 8 (KSD2 ön koşulu) → karşılandı (sürüm 4 @ dd729a95, `ksd2-tasarim-2`).
- Bulgu 9 (satırsız istek) → karşılandı (Tasarım B › Satırsız istek, adım 9 testi).

Kapatma tasarımında doğrulananlar (bulgu değil):
- Kurum anahtarı `GUARDRAILS_FLOOR` iznine bağlı. Bu izin varsayılan olarak yalnızca kurum sahibinde (`permissions.py:122`, `_O`). Tabanı ve profilleri zaten boşaltabilen kişiyle aynı güven düzeyi.
- Denetim kaydı var (`guard.protection_disabled` / `guard.protection_enabled`). Değişmeyen istekte kayıt yazılmaz. 403 testi var.
- Geçitteki atlama yolu yalnızca `LoadedPolicy.disabled` ile açılıyor; değer guard'ın kendi tablosundan, aynı 10 sn önbellekle okunuyor.
- Asistan iddiası yalnızca imzalı belirteçten okunuyor (`_selection`: imza ve kurum eşleşmesi). Tanınmayan değer "açık" sayılıyor. Müşteri başlığı yok sayılıyor; istemci `enabled: false` taklit edemez.
- Göç 0116 için:
  - `guard_floors` RLS + FORCE ve kiracı politikası 0115'te zaten var (`0115_ks_guard_tables.py:31,96-100`).
  - Sütun eklemek politikayı değiştirmez.
  - Tablo guard modülünün; göçü platform-engineer yazar.
  - `NOT NULL DEFAULT false` geriye uyumlu.
  - Geri almada sütun düşer ve kapalı kurum yeniden açılır; bu dağıtım notunda yazılı.
  - Profil biçimi için "göç yok" iddiası geçerli: jsonb, CHECK yok.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (karar ŞARTLI UYGUN).

ÖNERİLER (karar etkilemez):
- `docs/03-api-sozlesmesi.md:2068` ("kapatılamaz tabanı") dış koruma API'si için doğru kalıyor (TL K5). Adım 12'deki "kurum anahtarı kapalıyken sohbet uçları denetimsiz geçer" notunun bu cümlenin yanında durması okuru yanıltmaz.
- `hisar_guard_checks_total{outcome="disabled"}`: kurum etiketi olmadığı için operatör hangi kurumun kapalı olduğunu göremiyor. Kapsam dışı bırakılan konsol işine not düşülsün.
