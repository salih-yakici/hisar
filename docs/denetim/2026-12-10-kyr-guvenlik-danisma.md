# Güvenlik danışması — KYR adım 15, bütünsel inceleme (2026-12-10)

PLAN SÜRÜMÜ: 79b3b3a174c2c815a21c74868901f9cb495df389 (docs/planlar/KYR.md sürüm 5; tasarım kaydı docs/denetim/2026-12-10-kyr-tasarim-4.md, UYGUN)
İNCELENEN: `git diff origin/main..HEAD` (4a10d2dd..9593dd47; adım 1–10, 12–14, 16 ve yönetici kararları). Adım 11 (ön yüz) commit'lenmemiş, çalışma ağacında yalnızca izin görünürlüğü açısından okundu.
KARAR: ŞARTLI UYGUN
Veto: VAR (kimliği doğrulanmamış "kurumun ret metni" işareti, bulgu 1). Bulgu 1 düzeltilince veto kalkar.

## BULGULAR (önem sırasıyla)

**[YÜKSEK] Akışın içerik yolunda model "kurumun ret metni"ni taklit edebiliyor — tür (C)**
- Dosya: `backend/modules/harness/adapters/litellm.py:152` (`_scan`, `_relay_checked` yolu) ve `:220` (`_chunks`); ayrıştırıcı `backend/hisar_core/gateway_errors.py:24` (`_MESSAGE_LABEL` üçüncü grup); beklenti `backend/tests/modules/harness/test_litellm_synthetic_block.py:223-243`.
- Sorun: Akışta ilk içerik parçası `Content blocked: <ETİKET> (<taraf>): <metin>` kalıbına tam uyuyor ve hemen ardından bitiş geliyorsa harness bunu engel sayıyor. Üretilen hatada:
  - `message` = metin;
  - `{field: "message", issue: "tenant"}` işareti var.

  Bu yolda iletinin geçitten mi, modelin kendi cevabından mı geldiği ayırt edilmiyor (akışta `finish_reason` "stop" oluyor).
- Saldırı yolu kaynaktan çıkarıldı, canlı denenmedi:
  - Dolaylı talimat saldırısı modele cevabın tamamı olarak bu kalıbı yazdırır. Kaynak RAG belgesi, tarayıcı ya da MCP araç çıktısı, görevdeki e-posta olabilir.
  - Çıktı korumasının bekletmesi noktalamasız metni son parçaya kadar tutar (`modules/guard/domain/segments.py:22` `_END`, `SEGMENT_MAX_CHARS` 400).
  - LiteLLM son turda metnin tamamını bitişle birlikte tek parça yollar (LiteLLM 1.103.4 `unified_guardrail.py::_build_transform_chunk`, `is_final` dalı).
  - Mevcut test aynı biçimi kullanıyor: `_sse(marker)` tek içerik parçası ve "stop" bitişi.
- Etki: Saldırganın metni kurumun yazdığı metin olarak gösteriliyor:
  - portalda "… Bu kuralları kurumunun yöneticileri belirler." ekiyle;
  - gömülü pencerede dış ziyaretçiye aynen;
  - sesli asistanda yüksek sesle;
  - dış `/v1` API'de kurum işaretiyle.

  Kurum adına kimlik avı yapılabilir (ör. "doğrulama için şu numarayı arayın"). KYR'den önce aynı taklit yalnızca genel engel iletisi üretiyordu. "Yalnızca kendi oturumunda hata görür" kabulü (litellm.py yorumu, ADR-025) bu yüzden geçerliydi. Metin kurum otoritesiyle ve başka kullanıcıya ulaşınca bu kabulün dayanağı kalmıyor (§7.7, ADR-104 Ek 6 madde 4: işaret "kurumun metni" anlamına geliyor).
- Çözüm: İçerik işareti yolunun meşru üreticisi metin taşımıyor. `custom_code` sağlama yalnızca "Content blocked: TCKN" yazıyor. Koruma Servisi engelleri HTTP 400 ya da akış hata çerçevesiyle geliyor.
  - `_scan` ve `_chunks` içerik işaretinde üçüncü öğeyi düşürün: `block_error(label, side)`, `refusal=None`.
  - Kurum metni yalnızca şu yollarda okunsun: HTTP 400 (`guardrail_block`), akış hata çerçevesi (`_raise_stream_error`), `finish_reason == "content_filter"` olan akışsız yanıt (`_raise_if_synthetic_block`; model bu bitişi üretemez).
  - Test: içerik işareti yolu (akış başı ve ham aktarım) metinli kalıpta işaretsiz genel ileti dönmeli. Ayrıca "modelin yazdığı metinli işaret → `message` kurum metni değil" testi eklensin.
- Tür (C) çünkü güvenlik konusu; ayrıca planın etki haritasındaki "harness beş çağrı değişmez" satırını ve adım 14'ün test beklentisini değiştiriyor. Sahip agent-engineer; aynı commit'te `Danış: security`.

**[ORTA] Marketplace paketi koruma seçimini taşıyabiliyor, `guard_enabled: false` dahil — TL kararı gerekir**
- Dosya: `backend/modules/marketplace/domain/package.py:147-163` (`_definition`). Karşılaştırma: `backend/modules/studio/domain/template_rules.py:36` şablonda `guard_profile`, `semantic_guard` ve `guard_enabled`'ı reddediyor.
- Sorun: Paket tanımı `Definition.from_dict` ile okunuyor; koruma alanları reddedilmiyor. Kurulu ajan `harness/services/agent_sources.py:130` → `AssistantDefinition.from_definition` yoluyla `enabled: false` iddiasını imzalı belirtece taşıyor.
  - Mühürlü pakette kurum bunu göremez.
  - Kurumun profil kuralları kalkar: KVKK maskesi, özel kurallar, konular. Taban kalır.
  - "Koruma seçimi kurumundur" kuralı (KS) bu tüketicide eksik. `semantic_guard` / `guard_profile` için bu açık KS'den beri var; KYR etkiyi bütün profil kurallarına genişletiyor.
  - Bugün açık yok: `catalog/marketplace`'te bu alanlar yok (`git grep`) ve paketi platform deposu yayımlıyor (kiracılar arası yazar yok).
- Çözüm: `_definition` üç alanı şablon kuralıyla aynı biçimde reddetsin (`_GUARD_CHOICE` emsali). KYR'ye girerse (C) dar sürüm (platform-engineer, etki haritası dışı tüketici); girmezse ayrı iş olarak TL kaydı. Teslimden önce TL'ye tek soru.

**[DÜŞÜK] Dağıtım notu 2: yargıç anahtar önbelleğini boşaltma komutu guard ACL'siyle çalışmaz**
- Dosya: `docs/planlar/KYR.md:851-857`; `infra/compose.yml:126-127` (guard kullanıcısında `SCAN` izni yok).
- Sorun: `redis-cli --user guard --scan …` NOPERM verir. Bunun yerine yönetici (default) Redis kullanıcısını kullanmak hem gereksiz yetki hem de yanlış desenle başka anahtarları silme riski.
- Boşaltma şart değil:
  - guard her yargıç çağrısında, önbellekten dönen eski anahtar dahil, anahtar kullanılmadan önce özetini işaretliyor (`apps/guard_service/dependencies.py` `key_for` → `marks.mark`).
  - Sıra "guard önce, LiteLLM sonra" olunca eski anahtarla gelen yargıç isteği yönlendirme aşamasında hemen `NONE` alıyor (`redirect_stage.py` `run` ilk satır).
- Çözüm (plan sürümü gerekmez, planın kendi yedeği): yönetici kullanıcısıyla boşaltma yapılmasın. Ya işarete dayanılır ya da `CALL_KEY_TTL_S` (3600 sn) beklenir. Yine de yapılacaksa devops `infra/Makefile` hedefi yazsın: desen `guard:chatkey:*` sabit, parola ekrana basılmaz, `UNLINK` kullanılır. Teslim raporuna dağıtım notu olarak girsin.

**[DÜŞÜK] Dağıtım arası iki yönlü açık: sıra zorunlu**
- Dosya: `apps/guard_service/api/gateway.py:60` (`to_call`), `modules/guard/services/gateway.py:266` (`has_redirect`).
- Sorun:
  - LiteLLM yeni yapılandırmayla guard'dan önce gelirse eski guard `stage: redirect`'i kural aşamasına düşürür. Yeni koruyucuda `skip_system: false` olduğu için kural katmanı sistem iletisini tarar: sistem talimatındaki kalıp ya da kelime her isteği engelleyebilir ya da maskeleyebilir, sistem metni bulgu olarak sayılır.
  - Ters sırada (yeni guard, eski LiteLLM) yönlendirme konusu olan profilde girdi anlamı hiç koşmaz: `semantic` aşaması geçer, `redirect` aşaması çağrılmaz.
- Çözüm: aynı pencerede guard önce, LiteLLM hemen ardından. LiteLLM adımından önce yönlendirme konulu profil sayısı 0 olmalı (metin okunmadan sayım). Teslim raporundaki dağıtım notuna girsin.

**[DÜŞÜK] "Düzenler" kademesiyle Koruma kapalı kaydedip yayımlamak mümkün (TL kararıyla kabul, bilgi)**
- Dosya: `modules/studio/services/definitions.py:158` (`Level.EDIT`), `modules/studio/services/publishing.py:62,87,215` (`publish=True`).
- Sorun: `studio.assistants.manage` izni olmayan ama "düzenler" kademesi olan kişi:
  - asistanı Koruma kapalı kaydedebilir;
  - teste ya da üretime yayımlayabilir;
  - test ortamında yayın sürümüyle sohbet edebilir.

  Adım 16 yalnızca taslak denemesini kapatıyor; yalnızca `CHAT_DRAFT` iznine sahip kişiye karşı etkili. Plan Risk satırında (KYR.md:188-191) TL "Yalnızca izin (Önerilen)" ile kabul etti; anayasa ihlali değil.
- Öneriler (ayrı iş):
  - Korumanın canlıya çıktığı an `assistant.published` / `assistant.restored` kayıtlarında da `guard_enabled` olarak görünsün.
  - Dört göz kuralında (`widens_write`) Koruma kapalıya geçiş "genişletme" sayılsın.

**[DÜŞÜK] Profil izni artık asistanlara sistem düzeyinde talimat ekleme etkisi taşıyor**
- Dosya: `modules/guard/services/profiles.py:49-55` (`audit_detail`).
- Sorun: `platform.guardrails.manage` sahibi, profili kullanan bütün asistanların sistem iletisine (uygula kipinde) talimat ekleyebiliyor; asistan izni gerekmiyor. ADR-104 Ek 6 madde 1 bunu kabul ediyor ve varsayılan rollerde iki izin aynı kişide. Denetim kaydında yalnızca konu sayısı var, yönlendirme sayısı yok.
- Öneri (ayrı iş): `audit_detail`'e `redirects` sayısı eklensin (metin değil).

## Kontrol listesi (adım 15)
- **Kurum anahtarının izni: uygun.** `PUT /guardrails/protection` → `GUARDRAILS_FLOOR` (`access_map.py:126`). Serviste `actor.require` var. Varsayılan yalnızca kurum sahibinde (`_O`). Yönetici ve üye 403 alıyor (API ve sözleşme testleri).
- **Kurum anahtarının denetim kaydı: uygun.**
  - Veriyle aynı işlemde yazılıyor.
  - `detail = {"by": actor.subject}`.
  - Aynı değer kayıt yazmıyor; eşzamanlı istekte `IS DISTINCT FROM` kaydı bir kez yazdırıyor (`pg_floors.py:43-51`).
  - Taban kaydetme anahtarı ezmiyor.
  - Göç geri alınabilir.
- **Koruma kapalı yetkisi asistan izniyle; dengeleyiciler:**
  - taban kapalı asistanda da uygulanıyor (`floor.py` `effective(enabled=False)`);
  - `assistant.created` / `assistant.updated` kayıtlarında `guard_enabled` var (testli);
  - liste ve kart rozeti çalışma ağacında (`assistant-card.tsx`, `GuardOffBadge`). Rozet taslak tanımını okuyor; yayındaki sürümle farkı teslimde doğrulansın.
- **Taslak yolu (adım 16): uygun.**
  - Kural tek noktada: `require_guard_off_allowed` (`studio/contract/records.py:117`).
  - Çağrı yerleri: `ChatCalls.assistant` (`chat_calls.py:108`) ve `preview` (`:140`), `CHAT_DRAFT`'tan sonra, doğrulamadan önce.
  - `EvaluationService.start` (`:134`): koşu, denetim kaydı ve kuyruktan önce.
  - İşçi `ChatCalls` üzerinden aynı denetimden geçiyor.
  - Harness taslağı yalnızca portal sohbet belirteciyle alıyor (`assistant_resolver.py:96`).
- **Koruma kapalı iddiası yalnızca imzalı belirteçte: uygun.**
  - `selection` yalnızca doğrulanmış iddiaları okuyor; başka kurumun ya da geçersiz belirteç varsayılana düşüyor (`gateway.py:224-232`).
  - Yalnızca JSON `false` kapalı sayılıyor.
  - İki imzacı var; gövde ya da başlıkla kapatılamıyor (`test_request_body_cannot_switch_protection_off`).
  - Değer yayın sürümünden alınıyor; alt asistan kendi değerini taşıyor (testli).
- **Sistem iletisi guard'a gidiyor ama loglanmıyor, saklanmıyor, yargılanmıyor: uygun.**
  - guard logunda yalnızca etiket ve taraf var.
  - Bellek değerinde yalnızca özet ve konu kimlikleri var.
  - `input_text` sistem metnini hiçbir yolda seçmiyor (`messages.py:52-69`).
  - LiteLLM `guardrail_response`'u "allow" / "mask"e indiriyor (1.103.4 `custom_guardrail.py:1309-1335`); ham gövde yalnızca DEBUG düzeyinde loglanıyor.
- **Yargıç döngüsü iki katmanla kapanıyor: uygun.**
  - Birinci katman: `GUARD_JUDGE_OPT_OUT` listesine `hisar-koruma-yonlendir` eklendi (`platform/contract/records.py:25`).
  - İkinci katman: kullanılan her yargıç anahtarının özeti önceden işaretleniyor ve yönlendirme aşaması o anahtarla geleni işlemiyor. EXISTS yerine GET kullanılıyor; guard ACL'siyle gerçek Redis testi var.
- **Kapalı kurumda takımsız çağrı ve korumadan çıkış kuralları değişmedi: uygun.** `no_tenant` denetimi `disabled`'dan önce (`gateway.py:198-207`). Dene, `/v1/guard/check`, `/v1/moderations` ve saklama maskesi anahtarı okumuyor (yalnızca `gateway.py:204` okuyor; `/v1/moderations` testli).
- **Ön yüz izin görünürlüğü (çalışma ağacı):**
  - Kurum anahtarı düğmesi yalnızca `can(me, "platform.guardrails.floor")` ile görünüyor (`guardrails-page.tsx:38` → `FloorPanel` / `ProtectionStrip`). Uyarı şeridini herkes görüyor.
  - Asistan seçeneği "Koruma kapalı" asistanı düzenleyebilen herkese açık (`step-behavior.tsx`).
  - "Düzenler" kademesi olan ama asistan izni olmayan kişi taslağı Dene'de çalıştırınca 403 `forbidden` alır (adım 16). Ayrıntı teslimde.

## Şartların durumu (adım başı danışma satırları)

| Adım | Şart | Durum |
|---|---|---|
| 5 | `detail.by` (+ DÜŞÜK: satırsız kapatma, `/v1/moderations`) | Karşılandı: `floor.py:62-63`, `test_profiles.py:194-195`, `test_guard_service_protection_off.py:89` |
| 6 | Denetim kaydında `guard_enabled` + kapalı→açık anlamsal kilit | Karşılandı: `definitions.py:152,173`, `checks.py:64-65`, `test_guard_choice.py:146-149` |
| 7 | Yayın sürümünden, alt asistan kendi değeri, iki imzacı, belirteç gövdede / yanıtta yok | Karşılandı: `test_guard_token.py:250,281,291,303` |
| 9 | EXISTS → GET + ACL'li test; `input_text` sistem metni | Karşılandı: `redis_redirect_memory.py:47`, `test_redis_redirect_memory.py:65-77`, `messages.py:52-69` |
| 16 | Tek nokta, iki kullanıcı, ayırt edici izinli testler | Karşılandı (yukarıda) |
| 15 | Bütünsel inceleme | **Şart:** bulgu 1 (C) düzeltilip `Danış: security` satırıyla commit'lenmeden teslim kapısına gidilmez. Bulgu 2 için TL kararı (KYR'ye (C) ya da ayrı iş) teslim raporunda. |

## Koşulan testler
- `cd backend && uv run --frozen pytest -q tests/modules/guard tests/modules/harness/test_guard_token.py tests/modules/harness/test_litellm_synthetic_block.py tests/contracts/guard tests/contracts/conversations/test_chat.py tests/contracts/evaluation tests/contracts/studio/test_assistant_records.py tests/modules/studio/test_guard_choice.py tests/portal_api/api/test_guard_api.py tests/portal_api/api/test_assistant_guard_api.py tests/portal_api/api/test_embed_api.py tests/agent_service/test_guard_gateway_flow.py tests/agent_service/api/test_chat_api.py tests/test_access_map.py tests/test_permissions.py tests/test_litellm_config.py tests/core/test_gateway_errors.py` → çıkış 0, "492 passed in 32.63s".
- Testleri ben yazmadım. Karar kodun okunmasına dayanıyor. Bulgu 1'i mevcut test (`_sse(marker)` → kurum işaretli hata) davranış olarak gösteriyor ama onu "doğru" diye onaylıyor.
- Ön yüz testleri ve tam takım koşulmadı (adım 11 commit'lenmemiş; tam koşu teslimden önce).

## Doğrulanamayan risk
- Bulgu 1'in canlı biçimi (LiteLLM bekletmesinin son turda metni bitişle tek parça yollaması) kaynaktan çıkarıldı, canlı denenmedi. Düzeltme bu varsayıma dayanmıyor.
- `to_call` artık `stage` olarak `redirect` de kabul ediyor. LiteLLM istek gövdesindeki `guardrails[].extra_body` dinamik parametresini yalnızca `premium_user` iken birleştiriyor (1.103.4 `custom_guardrail.py:1115`). Kurulum kurumsal lisansa geçerse müşteri `stage`'i değiştirip kural katmanını atlatabilir. Bu sınıf `semantic` için de bugünden var; lisans değişikliğinde yeniden bakılmalı.
- Redis yeniden başlar ve kalıcılık yoksa hem önbellekteki yargıç anahtarı hem işaretler gider; anahtar yeniden basılırken işaret de yeniden yazılır. Önbellek ile işaretin ayrı kaybolduğu bir durum görmedim.
- Rozet taslak tanımını okuyor. Yayındaki sürüm Koruma kapalıyken taslak yeniden açılırsa üretimde koruma kapalı ama rozet görünmeyebilir; adım 11 teslim incelemesinde doğrulansın.
- Kurum anahtarının unutulup açık kalması: süreli kapatma ve operatör konsolu kapsam dışı (plan, TL kabulü). Metrikte kurum etiketi yok.
