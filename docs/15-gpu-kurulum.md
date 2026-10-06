# GPU sunucusu kurulumu — uçtan uca runbook

Amaç sırası: **önce modeller GPU sunucusunda ayağa kalkar → yerel makinedeki uygulama o modellere tünelle
bağlanıp tüm testlerden geçer → sonra uygulama sunucusu kurulur.** Her aşamanın sonunda bir "geçti" ölçütü
var; ölçüt sağlanmadan sonraki aşamaya geçilmez. Hata olursa elle müdahale edilir: betikler hiçbir şeyi
sessizce düzeltmez, durur ve neyin eksik olduğunu yazar.

Model, ad, port ve bellek payları tek yerde: `infra/models.toml` (ADR-026). Bu doküman model adı içermez.

```
 YEREL (Mac)                                   GPU SUNUCUSU (tek H200)
 ─────────────                                 ───────────────────────────────────────────
 make gpu-bundle ──── scp paket ─────────────▶ tar xzf → infra/
                                               make gpu-preflight     Aşama 1: sürücü, toolkit, disk
                                               make gpu-pull          imaj + konteynerden GPU
                                               make gpu-fetch         Aşama 2: ağırlıklar → /data/models
                                               make gpu-models-up     Aşama 3: kademeli açılış
                                               make gpu-smoke         Aşama 4: her modele doğrudan istek
 make gpu-tunnel ═════ SSH (yalnız 22) ══════▶ 127.0.0.1:8001-8005 (vLLM, dışarı kapalı)
 make gpu-smoke host=127.0.0.1                 Aşama 5: yerelden doğrudan
 .env: MODEL_BACKEND=vllm                      Aşama 6: uygulama GPU modelleriyle, tüm testler
 make up-app → models-sync → gpu-check → test-live → eval → e2e
                                               Aşama 7: üretime hazırlık (özel IP, izleme)
                                               Sonra: uygulama sunucusu (docs/08)
```

## Aşama 0 — Başlamadan bilinmesi gerekenler

| Soru | Neden | Varsayılan |
|---|---|---|
| GPU sunucusuna nasıl bağlanıyoruz? (SSH kullanıcı@adres, anahtar) | Tünel ve kopyalama | SSH anahtarıyla, parola girişi kapalı |
| İşletim sistemi ve sürücü kurulu mu? | Aşama 1 | Ubuntu 24.04 + veri merkezi sürücüsü kurulu teslim edilir |
| Kart tek PCIe/NVL mi, HGX dilimi mi? | HGX'te `nvidia-fabricmanager` şart | Ön kontrol söyler |
| Sunucunun internete (huggingface.co) çıkışı var mı? | Ağırlık indirme | Var; yoksa Aşama 2b |
| `/data/models` ayrı bölüm mü, kaç GB? | Ağırlıklar ~51 GB | ≥ 90 GB boş |
| `sudo` yetkimiz var mı? | Toolkit, servis ayarları | Var |

Test aşamasında GPU sunucusunda **hiçbir port dışarı açılmaz**: vLLM yalnızca `127.0.0.1`'e bağlanır
(`HOST_IP=127.0.0.1`), erişim yalnızca SSH tüneliyle. vLLM'de kimlik doğrulama yok; açık bir port herkesin
modeli bedava kullanması demek.

## Aşama 1 — Paket ve ön kontrol

**Yerelde** paket (yalnızca GPU dosyaları: Makefile, models.toml, compose.gpu*, betikler, izleme
yapılandırması; sır yok, `.env` yok):
```bash
cd infra && make gpu-bundle
scp ../dist/hisar-gpu-<sha>.tar.gz ../dist/hisar-gpu-<sha>.tar.gz.sha256 kullanici@gpu:~
```

**GPU sunucusunda:**
```bash
sha256sum -c hisar-gpu-<sha>.tar.gz.sha256
mkdir -p ~/hisar && tar -xzf hisar-gpu-<sha>.tar.gz -C ~/hisar && cd ~/hisar/infra
cp .env.gpu.example .env.gpu        # test aşaması: HOST_IP=127.0.0.1; DCGM/LOKI/DOCKER_GID Aşama 7'de
sudo mkdir -p /data/models && sudo chown "$USER" /data/models
make gpu-preflight
```

Ön kontrolün baktıkları: Ubuntu sürümü, `unattended-upgrades` kapalı mı, NTP, RAM, `nvidia-smi` (tek H200,
~141 GB), persistence mode, fabricmanager, Docker + Compose ≥ 2.20, NVIDIA container runtime, `/data/models`
boş alan ve yazma yetkisi, python3 ≥ 3.11 + venv, huggingface.co erişimi, 8001–8005 boş mu, `.env.gpu`.

Sık düzeltmeler (elle, `sudo`):
```bash
sudo systemctl disable --now unattended-upgrades          # çekirdek güncellemesi NVIDIA modülünü bozar
sudo systemctl enable --now nvidia-persistenced
sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker
sudo usermod -aG docker "$USER"                            # sonra oturumu kapat-aç
sudo apt install -y python3-venv
```

Sonra imaj ve konteynerden GPU erişimi:
```bash
make gpu-pull          # vLLM imajı (sabit özet, ~10 GB) + gpu-test: konteyner içinde nvidia-smi
```

**Geçti:** `make gpu-preflight` 0 hata; `make gpu-pull` sonunda konteyner içinden H200 görünüyor.

## Aşama 2 — Ağırlıklar

```bash
make gpu-fetch                     # hepsi (~51 GB); ya da önce küçükler: make gpu-fetch m="bge-m3"
cat /data/models/MANIFEST.tsv      # klasör, depo, sabitlenen commit, boyut, tarih
```

Betik ne yapar: `huggingface_hub` için ayrı bir venv kurar, her depo için güncel commit'i çözer ve **o
commit'i** indirir (`--revision`; dosya özetlerini `hf` doğrular), `models.toml`'daki `hf_exclude` ile
gereksiz dosyaları almaz, `config.json` ve safetensors var mı bakar, lisans dosyasını kontrol eder.
bge-m3 yalnızca pickle `.bin` yayınlıyorsa ağsız araç konteynerinde güvenli kipte (`weights_only`)
safetensors'a çevirir, tensör tensör doğrular, `.bin`'i siler — vLLM'e pickle yüklenmez.

Yeniden çalıştırılabilir: yarıda kalırsa aynı komut kaldığı yerden devam eder.

**2b — sunucunun internet çıkışı yoksa:** aynı betiği internete çıkabilen bir Linux makinede
`MODELS_DIR=/yol make gpu-fetch` ile çalıştır, sonra `rsync -a --progress /yol/ kullanici@gpu:/data/models/`.
MANIFEST.tsv de kopyalanır.

**Geçti:** dört klasör var, MANIFEST'te dört satır, toplam ~51 GB.

## Aşama 3 — Kademeli açılış

Hepsini birden açmak yerine küçükten büyüğe: bellek payı hatası hangi modelde olduğu belli olsun.
```bash
make gpu-models-up m="bge-m3"               && make gpu-ps   # ~1 dk
make gpu-models-up m="qwen3-reranker-0.6b"  && make gpu-ps
make gpu-models-up m="qwen3guard-8b"        && make gpu-ps   # ~3 dk
make gpu-models-up m="qwen3.8-27b"          && make gpu-ps   # ilk yükleme 5–10 dk (CUDA graph derleme)
make gpu-logs m="qwen3.8-27b"                                # takılırsa buradan
```
`make gpu-ps` her adımda toplam bellek kullanımını gösterir. vLLM payı **toplam** bellekten alır; dört
model açıkken kullanım ~%91 civarında olmalı.

| Belirti | Olası neden | Müdahale |
|---|---|---|
| `CUDA out of memory` / "No available memory for the cache blocks" | Paylar fazla ya da başka süreç GPU'da | `nvidia-smi` ile süreçlere bak; `models.toml` `gpu_share` küçült → `make models` (yerelde) → paket |
| Sürekli yeniden başlama | Sağlık kontrolü erken, ağırlık eksik/bozuk | `make gpu-logs`; `start_period` 600 sn; klasörü silip `make gpu-fetch m=…` |
| `unrecognized arguments` | vLLM sürümü bayrağı tanımıyor | `models.toml` `args` / `[vllm.server] image` |
| Araç çağrısı boş | `--tool-call-parser` uyumsuz | Aşama 4'te görünür; parser seçeneği değiştirilip ölçülür |
| Yavaş ilk yanıt | CUDA graph derleme, önek önbelleği soğuk | İkinci istekten itibaren ölç |

**Geçti:** dört servis `healthy`, toplam GPU belleği payların toplamıyla uyumlu.

## Aşama 4 — Sunucuda duman testi

```bash
make gpu-smoke
```
Her model için: doğru adla ayakta mı; ana modelde Türkçe cevap, araç çağrısı, tek istek hızı (token/sn);
gömmede 1024 boyut ve anlam sırası; yeniden sıralayıcıda ilgili dokümanın öne geçmesi; koruma modelinde
zararlı isteği işaretleyip zararsızı geçirmesi. Ölçülen hız ve bellek değerlerini not al (payları
güncellemek ve ADR-026'yı ölçümle tamamlamak için).

**Geçti:** "Özet: … 0 hatalı".

## Aşama 5 — Yerelden erişim (SSH tüneli)

**Yerelde**, ayrı bir terminalde (açık kalır):
```bash
cd infra && make gpu-tunnel host=kullanici@gpu-sunucusu
```
GPU'nun 8001–8005 portları Mac'te `127.0.0.1:8001–8005` olur. Ardından:
```bash
make gpu-smoke host=127.0.0.1                # aynı test, bu kez yerelden
```

**Geçti:** yerelden de 0 hata. (Gecikme tünel yüzünden birkaç ms fazladır; hız ölçümü sunucudakine yakın olmalı.)

## Aşama 6 — Uygulama GPU modelleriyle (yerelde)

`infra/.env` içinde (yedek al: `cp .env .env.ollama`):
```
MODEL_BACKEND=vllm
GPU_HOST_IP=host-gateway      # LiteLLM konteyneri gpu-server adıyla Mac'teki tünele ulaşır (Ollama gibi)
```
Sonra:
```bash
make up && make up-app        # tüm uygulama servisleri yeni arka uçla (models.toml vllm bölümü)
make models-sync              # LiteLLM modelleri (vLLM adlarıyla) + kurum takımı izinleri + indeksleme anahtarı
make gpu-check                # LiteLLM üzerinden her modele gerçek istek
```

Test sırası (her biri geçince bir sonraki):

| # | Komut | Neyi doğrular |
|---|---|---|
| 1 | `make gpu-check` | LiteLLM → tünel → vLLM, dört model sağlıklı |
| 2 | `make test` | Birim/sözleşme testleri yeni arka uçla da yeşil |
| 3 | `make test-live` | Canlı akışlar: kayıt, onay, anahtarlar, harcama, asistan koşu özeti |
| 4 | `make eval-search` | Gömme kalitesi: Recall@8 / MRR, Ollama sonuçlarıyla karşılaştır |
| 5 | `make eval-assistant t=ik-politika` | Asistan cevap kalitesi, yargıç `bp-judge` ile |
| 6 | `make eval-guard c=kelime` ve `c=llm:<koruma modeli adı>` | Koruma ölçümü (ADR-025) |
| 7 | `cd ../frontend && E2E_BASE_URL=http://portal.localhost:8088 npx playwright test` | Portal uçtan uca |
| 8 | Elle | Portalde sohbet, playground, asistan + araç çağrısı, MCP, gömülü pencere, Analitik › Asistan sağlığı |

Notlar:
- **Gömme:** model aynı (bge-m3), parça kaydındaki gömme anahtarı önekten bağımsız; yeniden indeksleme
  zorunlu değil. Ollama (GGUF) ile vLLM vektörleri küçük farklar gösterebilir — `eval-search` bunu ölçer;
  sonuç düşerse test koleksiyonları yeniden yüklenir.
- **Yeniden sıralayıcı ve koruma modeli** bu aşamada yalnızca duman testinden geçer; uygulamaya bağlanmaları
  ayrı geliştirme işi (rag-service'te şimdilik `RERANKER=none`, anlamsal koruma ADR-025 taslak).
- **Hız/yük:** tek istek hızı Aşama 4'te; eşzamanlı yük ölçümü (ör. 8–16 eşzamanlı sohbet, vLLM
  `/metrics` kuyruk ve TTFT) bu aşamanın sonunda, uygulama sunucusundan önce yapılır.

**Geri dönüş (Ollama'ya):** `.env`'i geri al (`cp .env.ollama .env`), `make up && make up-app && make models-sync`.

**Geçti:** 1–8 hepsi yeşil; ölçümler (hız, bellek, Recall, asistan puanı) not edildi.

## Aşama 7 — Üretime hazırlık (GPU tarafı)

Uygulama sunucusu kurulurken GPU sunucusunda:
1. `.env.gpu`: `HOST_IP=<GPU sunucusunun özel IP'si>`, `LOKI_PUSH_URL`, `DCGM_EXPORTER_TAG` (sürücüyle
   uyumlu), `DOCKER_GID` (`stat -c %g /var/run/docker.sock`).
2. Güvenlik duvarı: 8001–8005, 9100, 9400 **yalnızca uygulama sunucusunun IP'sine**; 22 yalnızca yönetim
   ağına. İnternete çıkış kapatılabilir (`HF_HUB_OFFLINE=1`; ağırlıklar diskte).
3. `make gpu-down && make gpu-up` (modeller + izleme), `make gpu-ps`, uygulama sunucusundan `make gpu-check`.

Sonraki adım: uygulama sunucusu kurulumu (`docs/08-dagitim.md`).

## Değişiklik akışı

Model, pay ya da bayrak değişince: **yerelde** `models.toml` → `make models` (compose.gpu.models.yml) →
commit → `make gpu-bundle` → sunucuya kopyala → `make gpu-models-up` (yalnızca değişen servis yeniden
oluşturulur) → `make gpu-smoke`. Uygulama tarafında `make models-sync`.
