# GTI ekleri — harfiyen metinler (plan `docs/planlar/GTI.md` sürüm 2)

Yürürlük adım 3'te, TL onaylı commit ve anayasa değişikliği incelemesiyle. Satır numaraları `origin/main` 97becb13
içindir; uygulayan yeri güncel HEAD'de yeniden bulur (numara farkı yalnızca yerdir). Metin adım 1 ölçümünün planla aynı
çıkmasına bağlıdır: (a) ya da (b) tutmazsa bu ek girmez, yeni plan sürümü gelir. (s2) Adım 1 tuttu (kayıt §4).

## E1 — ADR-104 Ek 8 (`docs/adr/README.md`, ADR-104 bölümünün sonuna, LHR'nin Ek 7'sinden sonra; `## ADR-105`'ten önce)

(s2) Ek 7 LHR'nindir. Madde 3, K2'nin seçilen biçimidir (TL 2026-12-24); alternatif silindi. Madde 1'e kayıt §3 security
şart 1 ve 2'nin cümleleri girdi; madde 4 yeni (LHR), eski 4–5 → 5–6. `(s2)` işaretleri ADR metnine girmez.
Madde 1'in hata cümlesi, security'nin yakalama biçimi kararının (plan › Security'ye soru) iki sonucunda da doğrudur.

```markdown
**Ek 8 — koruma belirteci izde: LiteLLM günlük kancası (GTI, <tarih>; plan `docs/planlar/GTI.md` sürüm 2 @ <sha>,
kayıt `docs/denetim/2026-12-18-gti.md`; TL kararları K1 ve K3 2026-12-18 "Günaydın, öneri a uygundur. Diğer şeylerde
uygundur devam et", K2 2026-12-24 "Langfuse'a gitmesin (Önerilen)").** Ek 5'in "öneksiz başlık standart
üst veriye girmez" varsayımı yanlış çıktı. LiteLLM (1.103.4 ve 1.103.11) gelen başlıkları süzgeçten (yalnızca kimlik
başlıkları gizlenir) geçirip `metadata.headers`'a yazar; `requester_metadata` bu üst verinin kopyasıdır ve
`langfuse_otel` onu span'in `metadata` özniteliğine yazar. Belirteç bu yoldan Langfuse'a (ClickHouse, RustFS olay
dosyası) gidiyordu (IM kaydı §10). Ek 5'in geri dönüş koşulu tetiklendi; başlık adı değişmez.
1. Belirteç, geçidin günlük kancasıyla (`CustomLogger.async_logging_hook` / `logging_hook`, LiteLLM'in "loglanan
   kopyayı maskeleme" için belgelediği eklenti noktası) yalnızca loglanan kopyada gizlenir: `hisar-guard-token` ve
   geçiş adı `x-hisar-guard-token`. Gizleme sabit yol listesiyle değil, ada göre ve özyinelemeli yapılır: loglanan
   kopyada `litellm_params.{metadata,litellm_metadata,proxy_server_request}` ve hazır standart günlük yükünün tamamı
   (`requester_custom_headers` dahil); ad eşleşmesi büyük / küçük harf duyarsızdır, değiştirme yazma anında
   kopyalanarak yapılır, değişmeyen dal kopyalanmaz. Kanca kendi hatasında başlık kaplarını (`headers`,
   `requester_metadata`, `requester_custom_headers`, `proxy_server_request.headers`) loglanan kopyadan çıkarır ve
   istek değeri loglamaz. İstek, koruma servisine iletilen başlık ve geçidin yanıtı değişmez. Kanca `infra/litellm`
   altında, geçidin yapılandırma bağlamasıyla yüklenir; başlık adları
   `hisar_core.headers` ile testle eşittir.
2. Kanca yalnızca başarılı isteğin günlük yolunda çağrılır (LiteLLM `litellm_logging.py`, başarı gövdeleri).
3. Hatalı isteğin izi Langfuse'a gönderilmez (`failure_callback`'te `langfuse_otel` yok); hata geçidin JSON günlüğünde
   (Loki) ve LiteLLM harcama kaydında kalır. ADR-005 ekindeki (H16) `langfuse_otel` seçimi yalnızca başarılı istek için
   sürer.
4. Bu ek iki eski kararı daraltır:
   - LHR K5'in (`docs/planlar/LHR.md`) "`failure_callback: langfuse_otel` kalır" yarısı kalkar. Öteki yarısı sürer:
     `disable_error_logs` eklenmez. `redact_messages_in_exceptions` ve `store_prompts_in_spend_logs` kararları da
     değişmez.
   - Ek 7 madde 4'teki iç ağ açık riski Langfuse için kalkar: bu ekten sonra biçimsiz istemin hata iletisi Langfuse'a
     gitmez. Geçidin günlüğünde ve harcama kaydında kalması ve kabulü aynen sürer; ek öncesi Langfuse satırları kendi
     saklama süresince kalır.
5. Geçit yükseltmesinde docs/05 › uyum denemesi `requester_metadata` yolunu, hazır yükü ve kancanın çağrı yerlerini de
   denetler; kanca bir sürümde çalışmazsa ya da çağrı yerleri değişirse yükseltme durur ve TL'ye seçenek sunulur.
6. Sunucuda ek öncesi birikmiş izler Langfuse'un kendi iz silme yoluyla silinir (K3); ClickHouse'ta elle silme yapılmaz.

Reddedilenler: LiteLLM ayarı (başlık süzgeci sabit liste; `standard_logging_payload_excluded_fields` üst veriyi
bütünüyle atar, harcama kaydı da okur, hata yolunda çağrılmaz); başlığı kaldırmak ya da üst veriye taşımak (profil,
anlamsal denetim, kip ve "Koruma kapalı" seçimi kalkar); Langfuse tarafında maskeleme (OTEL alımında yok, ham olay
RustFS'e önce düşer); OTel Collector (§8'de yok); hata geri çağırmasında yükü yerinde değiştirmek (geri çağırma
sırasına ve yan etkiye dayanır, belgelenmiş kullanım değil); hata izini Langfuse'ta tutmak (LHR K5; kanca hata yolunda
çağrılmaz, belirteç o izden sızar); belirteç ömrünü kısaltmak (değişmezi düzeltmez, yalnızca
tamamlayıcı). Yama değildir, çünkü kanca bileşenin bu iş için belgelediği mekanizmadır, kaynak değişmez ve istek
yolu etkilenmez; kök neden (genişletilemeyen başlık süzgeci) LiteLLM'e bildirilir (TL izniyle).

Geri dönüş koşulu: bir LiteLLM sürümünde uyum denemesi belirteci loglanan kopyada görürse ya da kanca çağrı yerleri
başarı yolundan çıkarsa o sürüm kullanılmaz; TL'ye koruma belirtecinin yeniden tasarımı (ADR eki) seçenek olarak sunulur.
```
