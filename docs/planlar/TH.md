# Plan: TH — Tarayıcı konteynerine hazır olma denetimi

**Durum: onaylandı (TL, 2026-10-28: "bunu onaylıyorum").** TL (2026-10-28): "hepsi tamam ama sanırım bir hazır olma denetimi eklemek yine de iyi
bir fikir."

## Bulgu (sunucu, gVisor, 2026-10-28)
`make sandbox-browser-check` ilk MCP isteğinde `502` (geçit pod'a bağlanamadı, `browser_unavailable`). Tarayıcı
konteyneri çökmüyor (yeniden başlama 0, günlükte "Listening on …:8931"); ilk istekten önce 20 sn beklenince 8/8 tamam.
Neden: tarayıcı konteynerinde hazır olma denetimi yok; Kubernetes pod'u Playwright MCP dinlemeden "Ready" sayıyor,
claim hazır dönüyor, harness'ın ilk aracı boşa düşüyor. gVisor'suz yerelde Node hızlı açıldığı için görünmedi.

## Yaklaşım (önce yığının mekanizması, §6)
Kubernetes `readinessProbe`: `tcpSocket` 8931, `periodSeconds: 1`, `failureThreshold` yüksek değil (hazır olana dek
bekler; açılış sınırı zaten claim'in hazır olma süresi, `ready_timeout_s` 60). agent-sandbox claim'in Ready'sini pod
Ready'sinden alır, SDK `create_sandbox(sandbox_ready_timeout=…)` bunu bekler: yeni bekleme / yeniden deneme kodu yok.
Yalnızca `domain/k8s.py` `_add_browser` (konteyner tanımına bir alan).

Not: yoklamayı kubelet düğümden yapar; ağ politikası 8931'i yalnızca sandbox-service'e açıyor. k3s'in ağ politikası
denetleyicisi düğümün kendi pod'larına yoklamasına izin verir; yerel k3s'te pod Ready olmazsa (yoklama engelleniyorsa)
`tcpSocket` yerine `exec` (konteynerin içinden 127.0.0.1:8931'e bağlanan `node -e`) kullanılır, TL'ye bildirilir.

Var olan şablonlar: sandbox-service açılışta kurumun alanını yeniden kurarken şablonu günceller (birleştirme yaması);
tarayıcılı şablonun havuzu 0, yeni oturumlar yeni tanımla açılır. Şablon adı değişmez.

## Adım (tek commit)
1. `_add_browser`'a `readinessProbe`; birim testi (`test_browser_template_…`: yoklama 8931'de). Yerel k3s'te
   `make sandbox-cluster-service` + `make sandbox-browser-check` (8/8, bekleme eklenmeden). docs/08 tarayıcı satırına
   bir cümle. ruff, tam pytest.

## Sunucu (TL çalıştırır)
`guncelle.sh` (sandbox-service imajı yenilenir) → `make sandbox-browser-check` beklemesiz 8/8 → `BROWSER_ENABLED=true`
→ `make up-app`.

## Uygulama notu
Yerel k3s'te kubelet yoklaması ağ politikasına takılmadı (pod Ready oldu), `exec` yedeğine gerek kalmadı; denetim
pod'unda `readinessProbe` tcpSocket 8931 görüldü, `make sandbox-browser-check` beklemesiz 8/8.
