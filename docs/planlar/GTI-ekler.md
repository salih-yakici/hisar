# GTI ekleri — harfiyen metinler (plan `docs/planlar/GTI.md` sürüm 1)

Yürürlük adım 3'te, TL onaylı commit ve anayasa değişikliği incelemesiyle. Satır numaraları `origin/main` 97becb13
içindir; uygulayan yeri güncel HEAD'de yeniden bulur (numara farkı yalnızca yerdir). Metin adım 1 ölçümünün planla aynı
çıkmasına bağlıdır: (a) ya da (b) tutmazsa bu ek girmez, yeni plan sürümü gelir.

## E1 — ADR-104 Ek 7 (`docs/adr/README.md`, ADR-104 bölümünün sonuna, Ek 6'dan sonra; `## ADR-105`'ten önce)

Madde 3'ün iki biçimi vardır; K2 kararına göre biri girer, öteki silinir.

```markdown
**Ek 7 — koruma belirteci izde: LiteLLM günlük kancası (GTI, <tarih>; plan `docs/planlar/GTI.md` sürüm <n> @ <sha>,
kayıt `docs/denetim/<kayıt>.md`; TL kararları K1 "<söz>", K2 "<söz>", K3 "<söz>").** Ek 5'in "öneksiz başlık standart
üst veriye girmez" varsayımı yanlış çıktı. LiteLLM (1.103.4 ve 1.103.11) gelen başlıkları süzgeçten (yalnızca kimlik
başlıkları gizlenir) geçirip `metadata.headers`'a yazar; `requester_metadata` bu üst verinin kopyasıdır ve
`langfuse_otel` onu span'in `metadata` özniteliğine yazar. Belirteç bu yoldan Langfuse'a (ClickHouse, RustFS olay
dosyası) gidiyordu (IM kaydı §10). Ek 5'in geri dönüş koşulu tetiklendi; başlık adı değişmez.
1. Belirteç, geçidin günlük kancasıyla (`CustomLogger.async_logging_hook` / `logging_hook`, LiteLLM'in "loglanan
   kopyayı maskeleme" için belgelediği eklenti noktası) yalnızca loglanan kopyada gizlenir: `hisar-guard-token` ve
   geçiş adı `x-hisar-guard-token`, `metadata` / `litellm_metadata` altındaki `headers` ve `requester_metadata.headers`,
   `proxy_server_request.headers` ve hazır standart günlük yükü. İstek, koruma servisine iletilen başlık ve geçidin
   yanıtı değişmez. Kanca `infra/litellm` altında, geçidin yapılandırma bağlamasıyla yüklenir; başlık adları
   `hisar_core.headers` ile testle eşittir.
2. Kanca yalnızca başarılı isteğin günlük yolunda çağrılır (LiteLLM `litellm_logging.py`, başarı gövdeleri).
3. (K2 önerisi) Hatalı isteğin izi Langfuse'a gönderilmez (`failure_callback`'te `langfuse_otel` yok); hata sayısı ve
   türü geçidin JSON günlüğünde (Loki) kalır.
3. (K2 alternatifi) Bu madde girmez; hata yolu için ADR-104'ün koruma belirteci tasarımı ayrı ekle yeniden yapılır
   (madde 9'daki başlık kanalı).
4. Geçit yükseltmesinde docs/05 › uyum denemesi `requester_metadata` yolunu, hazır yükü ve kancanın çağrı yerlerini de
   denetler; kanca bir sürümde çalışmazsa ya da çağrı yerleri değişirse yükseltme durur ve TL'ye seçenek sunulur.
5. Sunucuda ek öncesi birikmiş izler Langfuse'un kendi iz silme yoluyla silinir (K3); ClickHouse'ta elle silme yapılmaz.

Reddedilenler: LiteLLM ayarı (başlık süzgeci sabit liste; `standard_logging_payload_excluded_fields` üst veriyi
bütünüyle atar, harcama kaydı da okur, hata yolunda çağrılmaz); başlığı kaldırmak ya da üst veriye taşımak (profil,
anlamsal denetim, kip ve "Koruma kapalı" seçimi kalkar); Langfuse tarafında maskeleme (OTEL alımında yok, ham olay
RustFS'e önce düşer); OTel Collector (§8'de yok); hata geri çağırmasında yükü yerinde değiştirmek (geri çağırma
sırasına ve yan etkiye dayanır, belgelenmiş kullanım değil); belirteç ömrünü kısaltmak (değişmezi düzeltmez, yalnızca
tamamlayıcı). Yama değildir, çünkü kanca bileşenin bu iş için belgelediği mekanizmadır, kaynak değişmez ve istek
yolu etkilenmez; kök neden (genişletilemeyen başlık süzgeci) LiteLLM'e bildirilir (TL izniyle).

Geri dönüş koşulu: bir LiteLLM sürümünde uyum denemesi belirteci loglanan kopyada görürse ya da kanca çağrı yerleri
başarı yolundan çıkarsa o sürüm kullanılmaz; TL'ye koruma belirtecinin yeniden tasarımı (ADR eki) seçenek olarak sunulur.
```
