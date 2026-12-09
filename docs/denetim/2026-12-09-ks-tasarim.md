PLAN SÜRÜMÜ: `8497c0b7ca9cdb04091cc9c5b17796f2749b300e` — `docs/planlar/KS.md` (sürüm 2)
KARAR: ŞARTLI UYGUN
ÖZET: Seçilen yön anayasaya uyuyor: yeni `guard` modülü ve süreci, LiteLLM Generic Guardrail API, `incremental_diff` / `stream_holdback_chars`, yargıcın kurumun takımında anahtarla çağrılması ve `opted_out_global_guardrails`. Bu yetenek iddialarını sabitlenmiş imajın (v1.103.4) kaynağından doğruladım. Ancak beş (C) türü açık var: güvenlik kapısı (litellm-admin), başlıkla profil seçiminin güven modeli, akış güvencesinin bütün yolları kapsamadığı, takımsız çağrının davranışı ve profil silmenin yayılması. Bunlar plana işlenmeden kod yazılamaz.

BULGULAR (önem sırasıyla):

1. [ANAYASA §7.6, §7.17, §3 B5; ADR-091 F1.8; §6 "yetenek iddiası kanıt ister"] KS.md:497-511, 741-747, 801-802 — Yargıç anahtarı bugünkü litellm-admin geçidinden geçemez. Plan da bu geçidi değiştirmiyor.
   Kanıt:
   - `backend/apps/litellm_admin/main.py:73-74`: geçit yalnızca `{"portal-api": …}` çağıranını tanıyor. `config.py` içinde yalnızca `litellm_admin_token_portal` var. Plan `LITELLM_ADMIN_TOKEN_GUARD` adını yalnızca `services.toml`'a yazıyor (adım 14); geçidin kodu adımların hiçbirinde yok.
   - `backend/modules/platform/domain/litellm_gate.py:21-22`: `KEY_FIELDS` içinde `models` yok. Docstring (:3-5): "anahtar … model listesi verilemez". Planın `models = [<yargıç modeli>]` gövdesi bu yüzden "izinsiz alan" ile reddedilir.
   - Aynı dosya :86-99: `metadata` hiç denetlenmeden geçiyor. KS ile iki ortak koruyucu her çağrıda çalışan genel koruyucu olur. Bu durumda portal-api belirteciyle `metadata.opted_out_global_guardrails` ya da `disable_global_guardrails` taşıyan anahtar üretmek bütün korumayı kapatır. Bunu kaynakta doğruladım: LiteLLM `custom_guardrail.py` `_get_admin_metadata` / `get_opted_out_global_guardrails_from_metadata` korumadan çıkışı anahtar üst verisinden okuyor.
   - Geçidin tehdit modeli (F0.3) tam bu yetki yükseltmesini engellemek için var. Plan bu yeni atlatma yolunu yazmıyor, security danışmasını da yalnızca adım 14'e koyuyor.
   Düzeltme: Plana yeni bir platform-engineer adımı ekle, security danışması commit başına olsun:
   - litellm-admin'e `guard-service` çağıranı ve onun belirteci;
   - `litellm_gate` kuralı: `opted_out_global_guardrails` / `disable_global_guardrails` yalnızca `purpose = guard-judge`, tek `models` öğesi (katalogdaki müşteri modeli), kısa `duration` ve yalnızca guard-service çağıranı için geçer; portal-api için reddedilir;
   - kırmızı testler: portal belirteciyle opt-out reddedilir, guard belirteciyle iki model reddedilir;
   - ADR-104'te geçit kuralı değişikliği bir kalem olarak yazılır.

2. [ANAYASA §7.17, §10 (C: güvenlik ve yetki); ADR-019 ek KR "Atlatma denemesi"] KS.md:463-467, 114-117, 929-931 — `x-hisar-guard-profile` / `x-hisar-guard-semantic` başlıklarını müşteri anahtarını taşıyan herkes gönderebilir. Böylece kurum yöneticisinin seçtiği varsayılan profil istekle gevşetilebilir.
   Kanıt:
   - `infra/traefik/dynamic.yml:193-201` (`litellm-public`): `/v1/completions` ve `/v1/embeddings` doğrudan LiteLLM'e gidiyor.
   - LiteLLM `generic_guardrail_api.py:447`: `extra_headers` izin listesindeki başlıkların değeri servise aynen iletiliyor.
   - Plan "başlıktaki profil, kurumunsa o" diyor. Böylece müşteri anahtarı aynı kurumdaki "izle" kipli bir profili seçip uygulamayı kapatabilir; geriye yalnızca taban kalır.
   - Bu, kabul ölçütüyle ("asistansız `/v1` çağrısına kurum varsayılanı uygulanır", :115) çelişiyor. ADR-019 eki taslağındaki "atlatma denemesi bulgusu (istekle kapatılamaz) aynen geçerli" (:930) cümlesi de bu tasarımda doğru değil.
   - Plan semantic başlığı için gerekçe yazmış ("kendi maliyetini kısar"), profil başlığı için yazmamış.
   Düzeltme: İki yoldan biri planda açıkça seçilmeli:
   - (a) Başlık yalnızca güvenilir kaynaktan kabul edilir; bunun mekanizması planda yazılır, ör. yönetici üst verili anahtar.
   - (b) TL kararıyla kabul edilir; ADR-019 eki ve kabul ölçütü buna göre yeniden yazılır, risk sayfa 1'e girer ve guard-service API testine "müşteri başlığıyla izle profili" vakası eklenir.

3. [ANAYASA §6 (yetenek iddiası), §1.1 madde 1; ADR-019 karar 1] KS.md:310, 122-123, 459-461 — "Bütün kanallar (sohbet, ses, `/v1`, gömme) tek yerde kapsanır" iddiası kaynakla tutmuyor.
   Kanıt:
   - LiteLLM `unified_guardrail.py:410-435` `_resolve_transform_call_type`: `incremental_diff` yalnızca `OpenAIChatCompletionsHandler` alt sınıfı olan yolda çalışıyor.
   - `/v1/completions` işleyicisi `OpenAITextCompletionHandler(BaseTranslation)`; chat işleyicisinin alt sınıfı değil (`llms/openai/completion/guardrail_translation/handler.py:20`). Bu yol :1074-1080'de `block_only`'ye düşüyor.
   - `block_only` kipinde (:1004-1007) "drops guardrail text rewrites on the streaming path". Parçalar da denetimden önce istemciye gidiyor.
   - Sonuç: `/v1/completions` akışında çıktı maskesi uygulanmaz ve "cümle denetlenmeden istemciye gitmez" ölçütü sağlanmaz. ADR-019 bu yolu açıkça kapsamaya almıştı (`docs/adr/README.md:606-608`).
   Düzeltme: Planda açık olan her yol (`/v1/chat/completions` agent-service üzerinden, `/v1/completions`, `/v1/embeddings`) için akışlı ve akışsız davranış ölçülüp yazılmalı. Kabul ölçütü ve risk tablosu buna göre düzeltilmeli. Kapsanmayan yol için seçenek TL'ye gitmeli (ör. yolu kapatmak ya da akışı reddetmek); kendi tamponumuzu yazmak yama olur. Davranışsız geçiş eşdeğerliği bu yollar için de tanımlanmalı.

4. [ANAYASA §7.6, §10 (C: kullanıcıya görünen davranış, güvenlik)] KS.md:463, 482-486 — Kuruma bağlanamayan çağrının davranışı tanımsız.
   Kanıt:
   - Koruyucular artık her çağrıda çalışıyor; servis kurumu `user_api_key_team_id`'den buluyor (:463).
   - Sistem anahtarı (`SYSTEM_INGEST_KEY`, `infra/Makefile:358`) ile yapılan çağrılar takımsızdır. §7.6 istisnası (ANAYASA:472-474) bu çağrıları sayar: gömme, soru konuları, araç kataloğu. Bunlar kurum içeriği taşır.
   - Plan bu çağrılarda servisin ne döneceğini (NONE / engel / sayım), hangi profili kullanacağını, ya da bu anahtarların yönetici üst verisiyle korumadan çıkıp çıkmayacağını yazmıyor.
   Düzeltme: Takımsız ve tanınmayan takım için kural yazılmalı. Önerilen: NONE, sayılmaz, metinsiz log; ya da sistem anahtarına yönetici üst verisi `opted_out_global_guardrails` verilir, bu durumda 1. bulgudaki geçit kuralına dahil edilir. guard-service API testine bu vaka eklenmeli.

5. [ANAYASA §2 "silme olayla yayılır, tüketici kendi tablosundaki bağı temizler (B1, B4)"; §3 B4] KS.md:569-570 — Plan silinmiş profile işaret eden bağı tasarım gereği yetim bırakıyor ve kurum varsayılanına sessizce düşüyor.
   Kanıt:
   - `apps/portal_api/views/integrity_service.py:1-5`: yetim bağ göstergesi "tüketici başarısız kalırsa" görünürlük içindir, tasarlanmış durum değildir.
   - Örnek akış var: `conversations.on_collection_deleted` (`conversations/contract/records.py:148`). `group_in_use` / `role_in_use` 409 deseni de var.
   - Sessiz düşüş korumayı gevşetebilir: sıkı profil silinir, varsayılan "izle" kipindedir.
   Düzeltme: Ya kullanılan profili silmeyi 409 (`guard_profile_in_use`) ile reddet; ya da `guard.profile_deleted` olayı + studio idempotent tüketicisi. Seçim, test ve hata kodu docs/03 tablosuna yazılmalı.

6. [ANAYASA §10 › Etki haritası] KS.md:380, 732 — `/v1/moderations` "bugün traefik varsayılanıyla LiteLLM'e gidiyor" satırı yanlış.
   Kanıt:
   - `infra/traefik/dynamic.yml:221-226` `litellm-closed`: `middlewares: [deny]`.
   - `git grep moderations -- docs/03-api-sozlesmesi.md infra backend frontend/src` sonuç vermiyor.
   - Uç yeni ekleniyor; ADR-099 duyurusu gerekmez, "dış sözleşme değişikliği" satırı yanıltıcı.
   Düzeltme: Satır "yeni uç (ekleme)" olarak düzeltilmeli, adım 9'daki duyuru kalemi çıkarılmalı.

7. [ANAYASA §4.2.6 / §10 (kullanıcıya görünen sayı)] KS.md:468-469, 487-490, 317 — Etkinlik sayıları akışta katlanır.
   Kanıt: Kural katmanı her turda bütün birikmiş metne uygulanıyor; `streaming_sampling_rate: 1` ile parça başına bir tur var (deney: 2 akışta 52 çağrı). Sayım "işaret / engel / denetlenmedi" durumunda yazılıyor; tur başına yazılırsa aynı varlık N kez sayılır.
   Düzeltme: Planda sayım birimi tanımlanmalı (çağrı ve taraf başına bir kez, Redis akış durumu ile) ve birim testi eklenmeli.

8. [ANAYASA §10 › Etki haritası (ADR-101)] KS.md:354-365 — "Silinenler" tablosunda eski hata kodları yok.
   Kanıt: `guardrail_unavailable` / `guardrail_not_loaded` (`modules/platform/adapters/litellm_guardrails.py:26-27`), `frontend/src/lib/errors.ts:168-169` satırları ve docs/03 hata tablosu satırları ile `guardrail_conflict` (`platform/ports/core.py:209`).
   Düzeltme: Bunlar adım 21 (arka uç + docs/03) ve ön yüz adımı olarak (`errors.ts` frontend-engineer'ın) tabloya eklenmeli.

9. [ANAYASA §10 (planın sabitlediği iş)] KS.md:948 — "Planner, KS planının onay commit'inde ACKAPA durum satırına 'KS kapsadı (madde 4 hariç)' yazar" maddesi yapılmamış. Ayrıca ACKAPA madde 5'in "denetim kaydı (kim, ne zaman kapattı)" isteği planda yalnızca bir log satırına karşılık geliyor (`guard.model_changed`, :530).
   Kanıt: `git show --stat 8497c0b7` yalnızca KS.md ve kapsam kaydını değiştiriyor. `docs/planlar/KORUMA-ACKAPA.md:5` hâlâ "bekliyor".
   Düzeltme: Yeni plan sürümünün commit'inde ACKAPA durumu güncellenmeli. Madde 5 için ya denetim kaydı kalemi eklenmeli ya da "kapsam dışı" diye yazılmalı.

10. [ANAYASA §10 (C değil; yeni sürümde yazılmalı)] Küçük eksikler:
    - Yeni `modules/guard` ve `apps/guard_service` dizin girdileri pyright `strict` listesine girmeli. Kanıt: `backend/pyproject.toml:71` "yeni dosya strict listesindeki bir yolun altında olmalı"; plan (:658) yalnızca taşınan dosyayı yazıyor.
    - `infra/openbao/db-roles.toml` kod erişilebilirliğinden üretiliyor. guard-service ve portal-api / ops-api satırları adım 4'te değil, adım 5 / 7 / 10 / 11'de değişir. voice-worker da etkilenir (`apps/voice_service/worker.py:61-63`). Her adımda bağlı dosya satırı ve security danışması bu adımlara göre yazılmalı.
    - `x-hisar-guard-semantic` başlık sabiti `hisar_core/headers.py` listesinde yok (:680).
    - İki ortak koruyucunun `default_on: true` olduğu (genel koruyucu) adım 20'de açıkça yazılmalı; `opted_out_global_guardrails` yalnızca genel koruyucuda çalışır.

Şartların durumu (önceki kayıt varsa): ilk tasarım turu; önceki kayıt yok.

Şartlar (UYGUN için plana işlenip TL'ye gösterilecek): 1, 2, 3, 4, 5 (C türü). 6–10 aynı sürümde düzeltilmeli; tek başlarına karar etkilemezdi.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (karar ŞARTLI UYGUN).

ÖNERİLER (karar etkilemez):
- Portaldaki Dene için B3 HTTP yolu (`http_checks.py` + `/internal/check`) gerekçesiz. guard modülü portal-api sürecinde de koşuyor. B3 aynı süreçte doğrudan çağrıyı öngörür; HTTP'nin gerekçesi (servis sağlığını gerçekten yansıtmak) planda bir cümleyle yazılmalı, ya da süreç içi çağrı kullanılmalı.
- Dış `/v1/guard/check` yargıcı müşterinin anahtarı yerine kurum takımında üretilen anahtarla çağırıyor. Harcama kuruma yazılıyor, ancak müşterinin anahtar düzeyindeki bütçe ve tpm sınırları uygulanmıyor (ADR-020 emsali var). ADR-104'te bu fark bir cümleyle yazılmalı.
- ADR-104'e not: §7.13(d)'deki zorunlu maskeleme (dış model açıldığında) bu açık-hata (`fail_open`) yoluna dayanamaz. Dış model kararında kural katmanının kapalı-hata olması gerekecek.
- Akışta araç çağrısı argümanları `incremental_diff` ile dönüştürülmüyor; akış sonunda yalnızca engel incelemesi var (`unified_guardrail.py:700-735`). Harness'ın araç argümanlarındaki KVKK verisi için bugünkü davranışla eşdeğerlik testi eklenmeli.
- Sürüm 2'deki K1 / K3 tasarım ayrıntıları (`judge_key`, `guard_semantic_required`, uyarı şeridi) TL'nin sürüm 1 onay sözüyle commit edilmiş. Kayıt madde 10 bunu kapsıyor, ancak yeni sürümde TL'ye değişen kısmın ayrıca gösterilmesi iyi olur.

Doğrulanan yetenek iddiaları (LiteLLM v1.103.4 imajından, `docker cp` ile; çalıştırma yok):
- Generic Guardrail API çekirdek dizinde.
- `unreachable_fallback` / `fail_on_error` var ve açık-hata log satırı birebir aynı.
- `stream_holdback_chars`, `extra_headers` izin listesi, `user_api_key_team_id` var.
- Gövdeden gönderilen `user_api_key_*` alanları siliniyor (`litellm_pre_call_utils.py:2166-2186`).
- Dinamik `extra_body` premium dışında yok sayılıyor.
- `opted_out_global_guardrails` yalnızca yönetici üst verisinden okunuyor.
- `llm_as_a_judge` sabit ölçüt ve 0–100 puan kullanıyor.
- `incremental_diff` yalnızca chat completions yolunda; bu yüzden 3. bulgu.

Koşulan testler: koşulmadı (tasarım kapısı; kod yok).
Doğrulanamayan risk: `/v1/embeddings` ve agent-service'in düz model geçişinde Generic koruyucunun girdi maskesinin bugünkü içerik filtresiyle eşdeğerliği ölçülmedi (3. bulgunun ölçümü bunu da kapsamalı).
