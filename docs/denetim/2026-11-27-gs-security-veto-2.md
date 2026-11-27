# GS — security veto eki, adım 3b Traefik deseni (security, kaydı aynen)

Tarih: 2026-11-27 · Kapsam: plan sürüm 7 (df5eeb08) §7 ve 3b deseni

---

Veto: YOK. Şart 3'ün yerine plan sürüm 7'deki deseni kabul ediyorum: `Path('/v1/audio/calls/outcomes') || PathRegexp('^/v1/audio/calls/[^/]+/outcome$')`.

Karar: KABUL (veto yok). Bu, şart 3'ün yeni metnidir. 3b kabul ölçütü plan sürüm 7'de yazıldığı gibi kalır, ek şart koymuyorum.

Gerekçe (kodu ve yapılandırmayı okuyarak):

1. **Şart 3'ün amacı korunuyor.** Amaç, `/v1/audio/calls/` altına ileride eklenecek bir ucun güvenlik turu olmadan dışarı açılmamasıydı. Desen bunu sağlıyor:
   - Önek yok. Yalnızca tek segmentli ve tam `/outcome` sonekli bir yol açılıyor.
   - `^` ve `$` çapalı, bu yüzden `/outcome/x`, `/outcome/` ve `/v1/audio/calls/<id>` hiçbir kurala uymuyor. Bunlar `litellm-closed` (`deny`) kuralına düşüyor (`infra/traefik/dynamic.yml:216-221`).
   - `/internal/voice/calls` kalıpla hiç eşleşmiyor.
   - Emsal aynı dosyada, `dynamic.yml:99`: Go regexp, Traefik v3.7.13 (`infra/compose.yml:492`).

2. **UUID'ye daraltmanın güvenlik değeri yok, çünkü kimlik uygulamada doğrulanıyor.** voice-service'te bu kalıba uyan tek uç `GET /calls/{call_id}/outcome` (`backend/modules/voice/api/public.py:289`). Bu uçta `call_id: UUID`.
   - Segment ne olursa olsun (`abc`, `..`, `outcomes`, boşluk) FastAPI 422 döner.
   - `/v1/audio/calls/outcomes/outcome` da aynı uca gider ve 422 alır.
   - Başka bir yöntem (POST, DELETE) 405 alır.
   - Tanımsız bir yol varsa voice-service 404 verir. Bu 404 iç uç açmaz: `internal.router` başka önekte, kalıp `^/v1/audio/calls/` ile çapalı.
   - Bu yüzden `[^/]+`, onaylı "bozuk `call_id` → 422 `validation_error`" sözleşmesini (`docs/denetim/2026-11-27-gs-dis-sozlesme-api.md` şart 2/9) koruyor ve saldırı yüzeyini büyütmüyor.

3. **Yol geçişi ve kodlanmış karakterler:**
   - **Kodlanmış ayraçlar:** Hem yerel hem üretim giriş noktasında `allowEncodedSlash`, `BackSlash`, `NullCharacter`, `Semicolon`, `Percent`, `QuestionMark` ve `Hash` `false` (`infra/traefik/traefik.yml:10-17`, `infra/traefik/traefik.prod.yml.tmpl:13-20` ve websecure). Bu yüzden `%2F`, `%5C`, `%00`, `%3B` ve `%25` kurala varmadan 400 alır. `check-routes.sh` bunu `/api` yollarında zaten ölçüyor (`/api%2Fmetrics`, `/api/users%2F..%2Fmetrics`, `%3B`, `%00`).
   - **`..` ve `//`:** Traefik v3 `sanitizePath` (varsayılan açık) bunları yönlendirmeden önce temizliyor. `check-routes.sh:60` (`//v1/models`) ve `/v1/../key/list` deny satırları bunu kanıtlıyor. Temizlenen yol başka bir izinli yola düşerse o yol zaten açıktır. Bu bir atlatma değil.
   - **`%2e%2e`:** Engel listesinde yok. En kötü durumda `..` voice-service'e ulaşır. Starlette nokta segmentlerini çözmez ve dosya sunmaz, bu segment `call_id` olur ve 422 döner. Geçiş yok.
   - `[^/]+` sınıfı tek segmenti zorunlu kılıyor. Kodlanmış ayraç reddedildiği için, çözülen yolda da segment sayısı artmıyor.

Bulgular:

[DÜŞÜK] check-routes.sh'e yeni desen için iki deny satırı önerisi (şart değil)
Dosya: `infra/traefik/check-routes.sh:72-77` (api.* deny döngüsü)
Sorun: Giriş noktası korumaları bugün yalnızca `/api` yollarında ölçülüyor. Yeni bir PathRegexp eklenince aynı korumanın bu yolda da çalıştığını gösteren bir satır yok. Risk düşük, çünkü korumalar giriş noktası düzeyinde ve bütün yollara uygulanıyor.
Çözüm: 3b'nin satırlarına ek olarak deny döngüsüne `/v1/audio/calls/a%2Fb/outcome`, `/v1/audio/calls/x/outcome/` ve `/v1/audio/calls/outcome` eklenebilir. devops kendi kararıyla ekleyebilir. Bu satırlar plan değişikliği gerektirmez.

[DÜŞÜK] Desenin pytest'te sabitlenmesi (İleride, test-engineer / devops)
Dosya: `backend/tests/test_proxy_allowlist.py:65-80` (`test_stream_router_matches_only_chat_stream_paths` emsali)
Sorun: `check-routes.sh` yalnızca canlı yığında (`make proxy-test`) koşuyor. Desen ileride önek kuralına geri genişletilirse CI'da bunu yakalayan bir test yok.
Çözüm: Emsaldeki gibi `voice-public` bloğundan PathRegexp okunsun. Şu yollar eşleşmeli: `/v1/audio/calls/<uuid>/outcome` ve `/v1/audio/calls/abc/outcome`. Şunlar eşleşmemeli: `/v1/audio/calls/<id>`, `/outcome/x`, `/outcome/` ve `/internal/voice/calls`. Ayrıca blokta `PathPrefix('/v1/audio/calls` olmadığı doğrulansın. Bu GS kapsamında şart değil.

Not (karar dışı, takip): Çalışma ağacında `public.py:278-292` hâlâ `api_key` kullanıyor. Şart 1 (`org_api_key`, yalnızca kurum anahtarı) adım 3 commit'inden önce karşılanmalı. Bu ek o şartı değiştirmiyor.

Koşulan testler: koşulmadı. Bu karar `dynamic.yml`, `traefik.yml`, `traefik.prod.yml.tmpl`, `check-routes.sh` ve `public.py` okunarak verildi (§11 bağımsızlık). 3b kabulünü (`make proxy-test`: `abc` → 422 voice-service'ten, deny satırları) devops'un koşusundan sonra yönetici ya da `reviewer` doğrulamalı.

Doğrulanamayan risk:
- `sanitizePath` için açık bir ayar yok, Traefik v3 varsayılanına dayanıyoruz. Kanıtı `check-routes.sh:60`'ın geçmesi. İleride biri bu ayarı `false` yaparsa `..` voice-service'e ulaşır. Yine de bu yolda zarar yok (422).
- `/v1/audio/calls/{x}/outcome` yoluna ileride başka bir yöntem eklenirse (ör. KVKK için DELETE) Traefik o ucu da kendiliğinden geçirir. Bu, şart 3'ün UUID'li deseninde de böyleydi. Böyle bir ek zaten dış yüzey değişikliği olduğu için public-api-engineer onayı ister. Yazma niteliği taşırsa security vetosu ister (§11).
