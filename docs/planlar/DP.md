# DP — Uygulama sunucusunu yeni sürüme yükseltme (temiz kurulum) ve yükseltme betiği

**Durum: plan onaylandı (TL, 2026-10-16: "Onaylıyorum"; erişim: komutları TL çalıştırır; sunucudaki veri deneme,
silinebilir; K1 b).** Çalışma biçimi (TL, 2026-10-15): adımlar durmadan, adım başı commit, sonunda
tek rapor; sapmada sorulur.

## 1. Bugünkü durum

- Sunucu (172.16.225.10, `~/hisar`) en son `4fe9a84` (2026-10-08, ADR-035) ile kuruldu; o günden 195 commit.
  Repoda sürüm etiketi yok; bu makineden sunucuya erişim yok (komutları TL çalıştırır).
- Kurulumu etkileyen değişiklikler: MinIO → objectstore (H15), Langfuse v4 / ClickHouse (H16), DBOS (H17), sandbox
  k3s + agent-sandbox (M1), api-bridge, çıkış vekilleri, işçiler; 60 göç; yeni sırlar; `models.toml` değişti.
- `uretim-gecis.sh` ilk geçiş içindir: göç ve `env-sync` yok, iletişim bilgilerini her seferinde sorar.
- **Engel:** sunucuda gVisor'ın k3s'in containerd'sine kaydı ve `RuntimeClass gvisor` yazılmadı (ANAYASA §15.27).
  `check-env` sunucuda `SANDBOX_RUNTIME_CLASS=gvisor` ister; düzenek yokken sandbox pod'ları açılmaz.

## 2. Karar

**K1 — gVisor engeli.**
- **a:** önce gVisor-k3s düzeneği (runsc ve containerd shim'i k3s konteynerine, containerd yapılandırma şablonu,
  RuntimeClass, `sandbox-init` güncellemesi); sunucuda `make sandbox-check` gVisor ile; sonra yükseltme.
- **b (seçildi, TL 2026-10-16):** yükseltme **kod çalıştırma kapalı** yapılır: `.env`'de `SANDBOX_ENABLED=false`; küme
  kurulu kalır (izleme ve alarmlar bozulmasın) ama ajan sandbox'a bağlanmaz, kümede kod çalışmaz; `check-env` bu durumda
  gVisor istemez (asistanlarda kod çalıştırma görünür ama kullanılamaz,
  nedeni ekranda). gVisor düzeneği ayrı aşama; bitince sandbox açılır. §15.27 "doğrulanmadan kod çalıştırma
  açılmaz" olarak korunur.

## 3. Adımlar

1. `infra/host/on-kontrol.sh` (salt okunur): önceki/şimdiki commit, konteynerler, hacimler, disk ve bellek, `uv` ve
   Python, `.env` eksik anahtar adları, runsc ve k3s, dışa çıkış (ghcr.io, PyPI, Docker Hub), GPU modelleri.
2. `infra/host/guncelle.sh`: `--temiz` (onay kelimesi, yedek, bütün profillerin hacimleri silinir) ve normal kip
   (veri korunur); üretim ayarları `.env`'den, yeniden sorulmaz; başta önceki commit ve `.env` yedeği, geri dönüş
   komutu ekrana. Sıra: pull → env-sync → check-env → traefik-config → up → migrate → up-app → up-mon, up-obs →
   kc-portal, kc-smtp, models-sync, guardrails-sync → host-firewall → kontroller (ortak `host/kontroller.sh`).
3. docs/16 › Sürüm yükseltme; K1'e göre docs/08 ve ANAYASA §15.27 notu.
4. Sunucuda: ön kontrol → çıktıya göre eksikler (GPU modelleri) → `guncelle.sh --temiz` → dışarıdan kontrol.

## 7. Adım kanıtları

- **K1 b:** `SANDBOX_ENABLED` (agent-service / runs-worker bağlamaz; `check-env` gVisor'ı yalnızca açıkken arar;
  `/auth/me features.code_exec`, sihirbazda kapalı anahtar); testler (env, features, bağlama).
- **Betikler:** `host/ortak.sh` (sabitler, `.env` yazıcısı, `bekle_keycloak`, `kontroller`; `uretim-gecis.sh` bunu
  kullanır), `host/on-kontrol.sh` (salt okunur; `env_secrets.py report` değer basmaz, test), `host/guncelle.sh`
  (`--temiz` ve veri koruyan kip). CI: `bash -n` + `shellcheck -S error`.
- **Belge:** docs/16 › Sürüm yükseltme.
- **SMTP ve ağ (TL, 2026-10-16; topoloji belgesi 2026-10-09, erişimler açık kabul):** Microsoft 365, port 25,
  STARTTLS, kimlik doğrulamasız (`ortak.sh` varsayılanı, eksikse sorulur); Traefik `PROXY_BIND`
  (`.env`; sunucudaki elle `compose.yml` değişikliği stash). **Düzeltme (2026-10-16):** `172.16.225.10` ile dış istek
  Traefik'e ulaşmadı (WAF'tan 404, günlükte dış istek yok); TL'nin önceki gözlemiyle `0.0.0.0`. Ortak fonksiyonlar: `uretim_ayarlari`, `smtp_ayarla`,
  `yedek_parolasi`; `env_secrets.py value` (yalnızca gizli olmayan anahtar; test). Geçici kopyada `check-env` geçti.
- **Sunucu, 1. deneme (2026-10-16):** ön kontrol temiz (GPU 4/4 sağlıklı, SMTP 25 STARTTLS, DNS → 193.3.32.8;
  `.env` HISAR_ENV=local — ilk kez üretim kipi). Yükseltme yedek adımında durdu: yeni compose eski `.env` ile
  `OBJECTSTORE_ROOT_USER` zorunlu değişkenini bulamadı; hiçbir şey silinmedi. Düzeltme: `sync` compose'un varsayılansız
  değişkenlerini de ekler (test), `.env` aşaması yedekten önce, `--temiz`'de yedek düşerse `YEDEKSIZ` onayı.
- **Sunucu, WAF (2026-10-16):** doğru WAF genel IP'si 212.68.32.3 (DNS hâlâ 193.3.32.8; ağ ekibi değiştirecek). WAF
  isteği 443'e iletiyor ama arka uç SSL'i kapalı: Traefik `websecure`'a şifresiz HTTP geliyor, 404. **TL kararı:**
  pazartesiye kadar geçici şifresiz — `WAF_BACKEND_TLS=false` → `wafhttp` girişi (yalnızca TRUSTED_PROXY_IPS'e güvenir,
  güvenlik başlıkları aynı), 443 → 8081; `check-env` yalnızca WAF IP'siyle izin verir; `uretim_ayarlari` kipi korur.
  WAF SSL'i açınca satır silinir (test: traefik_prod, env_secrets).
