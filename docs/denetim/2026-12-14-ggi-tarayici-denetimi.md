# GGI 6b — yerel tarayıcı denetimi (2026-12-14)

Yazan: yönetici (plan sürüm 7 @ d205a1c8, 6b). Koşan: TL, Mac'te yerel k3d (runc), dal claude/ggi @ 875e8636,
`hisar-sandbox-browser:2`, agent-service dal imajı `hisar-backend:ggi`.

## Koşu 1 (10:52 UTC) — çıkış 2

Komut: `make sandbox-browser-check COMPOSE="docker compose -p hisar --env-file <ana>/infra/.env -f <ana>/infra/compose.yml"`
(dal worktree'sinde `infra/.env` yok).

Bütün denetim satırları Koşu 2'deki ile aynı ("tamam"); son satırlar:

```
vekil-penceresi 2026-12-14T10:52:38.487+00:00 2026-12-14T10:52:39.132+00:00 4
SAPMA  vekil günlüğü okunamadı (kubectl çıkışı 1): couldn't find env file: <wt-ggi2>/infra/.env
make: *** [sandbox-browser-check] Error 1
```

Neden: `egress_denials.py` compose komutunu kendi içinde sabit (`--env-file .env`, `k8s_escape_check.py` ile aynı
liste) kuruyor, Makefile `COMPOSE` ayarını almıyor; dal worktree'sinde `.env` yok. Ortam farkı; sunucuda `.env` yerinde.
Teslim kapısına not: `COMPOSE` ayarının betiğe geçmemesi (DÜŞÜK).

## Koşu 2 (10:53 UTC) — çıkış 0

Komut: worktree `infra/.env` ana `.env`'e geçici sembolik bağ; `make sandbox-browser-check COMPOSE="docker compose -p
hisar --env-file .env -f <ana>/infra/compose.yml"`; ardından bağ silindi. `.env` içeriği okunmadı, basılmadı.

```
tamam  imaj ortamında loopback atlatma ayarı yok        hisar-sandbox-browser:2
tamam  tarayıcılı oturum açılır           runc-dev
tamam  şemalar sabit sürümün üst kümesi   11 araç
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_close
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_console_messages
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_drag
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_drop
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_emulate_media
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_evaluate
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_file_upload
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_find
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_hover
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_network_request
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_network_requests
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_resize
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_run_code_unsafe
bilgi  sunucunun fazladan sunduğu araç (izin listesinde yok): browser_take_screenshot
bilgi  sunucunun eklediği isteğe bağlı alan (hoş görüldü): browser_tabs.isolatedContext
tamam  izinli alan adı açılır
tamam  düz HTTP siteye ulaşmaz            vekil reddetti
tamam  loopback kapalı: sandboxd REST     vekil reddetti
tamam  loopback kapalı: sandboxd gRPC     vekil reddetti
tamam  loopback kapalı: Playwright MCP    vekil reddetti
tamam  izinsiz alan adı reddedilir        Error: browserBackend.callTool: net::ERR_TUNNEL_CONNECTION_FAILED at https://www.wikipedia.org/
tamam  özel adres reddedilir              Error: browserBackend.callTool: net::ERR_TUNNEL_CONNECTION_FAILED at https://10.0.0.1/
tamam  aynı anahtarla oturum sürer        {"id":"b-000000000000000000000001","isolation":"runc-dev","network":true,"persis
tamam  izin listesiz tarayıcı açılmaz     {"error":{"code":"browser_not_configured","message":"Tarayıcı açılamadı: kurumun
vekil-penceresi 2026-12-14T10:53:27.817+00:00 2026-12-14T10:53:28.508+00:00 4
tamam  vekil günlüğü: method reddi ≥ 4 (8)
exit 0
```

(Koşu 2'nin "tamam / bilgi" satırları TL'nin yapıştırdığı Koşu 1 çıktısından; Koşu 2 için TL son satırları verdi:
pencere satırı, sayım satırı, çıkış 0.)

## Plan 6b beş kalemi

1. Şema üst küme: tamam, 11 araç.
2. Bilgi satırları: 14 fazladan araç (izin listesinde yok), 1 isteğe bağlı alan (`browser_tabs.isolatedContext`).
3. Üç loopback: üçü de "vekil reddetti" (snapshot kanıtı, 4f kuralı); vekil sayımı 8 ≥ 4.
4. Düz HTTP: "vekil reddetti".
5. İmaj ortamında loopback atlatma ayarı yok: tamam.
