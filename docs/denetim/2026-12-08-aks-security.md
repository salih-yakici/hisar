# AKS — security veto alanı onayı (§11), 2026-12-08

Aralık `f77e29af..cfa56a4c` (f2783e27, c64017bf, cfa56a4c). Kaynak: security çıktısı, aynen.

Veto: YOK → **ONAY** (AKS, aralık `f77e29af..HEAD`: f2783e27, c64017bf, cfa56a4c). Kararım kendi kod okumama dayanıyor; bu incelemede test koşmadım.

Kaynak kanıtı yereldeki `hisar-litellm-1` konteynerinden (imaj `ghcr.io/berriai/litellm:v1.103.4`, paket litellm-1.103.4). Aşağıda LP = `/app/.venv/lib/python3.13/site-packages/litellm`, PSE = `LP/proxy/ui_crud_endpoints/proxy_setting_endpoints.py`.

## Gerekçe

1. Ana anahtar komut satırına, ps'e, loga ya da ekrana düşüyor mu? Hayır. `litellm-settings` hedefinde anahtar konteynerin içinde `os.environ["LITELLM_MASTER_KEY"]` ile okunuyor; `docker compose exec` komut satırında ve python sürecinin argv'sinde yalnızca betik metni var; tarif satırları `@` ile başlıyor; `infra/.env` okunmuyor; anahtar zaten konteynerin ortamında (`infra/compose.yml`, litellm `LITELLM_MASTER_KEY`), yeni taşıma yolu açılmıyor.
2. Yanıt gövdesi basılıyor mu? Hayır. PATCH yanıtı atılıyor; GET'ten yalnızca `values.disable_custom_api_keys` okunuyor; ekrana yalnızca sabit Türkçe başarı/hata satırı; GET yanıtında sır yok (PSE:1699-1747).
3. Vekil: kapalı. İki istek de `u.build_opener(u.ProxyHandler({}))` ile; `HTTP_PROXY=mcp-egress` devre dışı; hedef `127.0.0.1:4000`.
4. Hata yolları anahtar sızdırmıyor. `python3 -c` traceback'i kaynak satırını göstermez; `HTTPError`/`URLError`/`KeyError` başlık ve gövde yazmaz; bekleme döngüsü 120 sn sonunda açık hata ve çıkış 1; doğrulama tutmazsa çıkış 1.
5. LiteLLM tarafındaki uç doğru. `PATCH /update/ui_settings` yalnızca PROXY_ADMIN (PSE:1751-1768); `STORE_MODEL_IN_DB=True` gerekli ve açık; `disable_custom_api_keys` izin listesinde (PSE:335-352); kısmi PATCH birleşiyor (`{**existing, **incoming}`, PSE:1838-1850); kendi denetim kaydı var.
6. Tekrar koşma güvenli (birleştirmeli upsert, idempotent).
7. Etki doğru. Denetim `/key/generate` `key` ve `/key/regenerate` `new_key` alanlarında (KMEP:1474, :5361); kodumuz `key` göndermiyor; portal geçidi süzüyor (`litellm_gate.py:21` `KEY_FIELDS`); `/key/update` çağrısındaki `"key"` (`litellm_admin.py:96`) özet, etkilenmiyor.
8. 256 bit. `LP/constants.py:1831` içe aktarma anında okuyor; `"32"` → `sk-` + 43 karakter; kodda 25 karakter varsayımı yok; log maskesi uzunluktan bağımsız (`hisar_core/log.py:27`, `config.alloy:45` `sk-[A-Za-z0-9_\-]{8,}`); `test_compose_hardening.py` değeri sabitliyor.
9. Belge iddiaları kaynakla tutarlı (TTL 600 sn PSE:1621; regenerate 403; eski anahtarlar geçerli).

## Bulgular

[DÜŞÜK] update.sh'te bu adım başarısız olursa sonraki adımlar atlanıyor — `infra/host/update.sh:200` (`set -euo pipefail`, satır 15). Hata verirse `models-sync`, `guardrails-sync`, `limits-sync`, `host-firewall`, `crypto-rewrap check=1`, kontroller ve sandbox denetimleri atlanır. "Hata yutulmaz" planın kararı ve yerinde; ancak geçici bir LiteLLM hatası o koşuda `host-firewall`'un yeniden uygulanmasını da atlatır (önceki kurallar yerinde kalır, açık kapı oluşmaz). Çözüm şart değil: hata iletisine "düzelt ve update.sh'i yeniden koş" yönlendirmesi ya da adımı `host-firewall`'dan sonraya almak; onayı engellemez.

[DÜŞÜK] Hedefi otomatik koşan test yok — `infra/Makefile` `litellm-settings`. Altyapı betiği için kabul edilebilir; LiteLLM yükseltmesinde docs/05'teki iki `grep` doğrulaması yeterli.

## Doğrulanamayan risk
- Sunucudaki LiteLLM imajının yereldekiyle aynı sha256 özetiyle çalıştığı doğrulanmadı.
- `--num_workers` ile çok işçide ayar 10 dakikaya kadar gecikmeli etkinleşir (docs/05 yazıyor).
- Hedefin gerçek koşu çıktısı görülmedi (devops yerel kanıtı: 1. ve 2. koşu 0, "yazıldı ve doğrulandı", sonrası 403, yeniden başlatma sonrası 403).
