# Plan: TA — Tarayıcı ajanı

**Durum: onaylandı (TL, 2026-10-25, plan onayı; kararlar 2026-10-24: izin listesi, yazan işlemler onaylı, giriş yok, indirme plan onayından sonra).** Sürüm: Playwright MCP 0.0.83 (2026-09-28), `mcr.microsoft.com/playwright/mcp@sha256:690763cbb437ee7233f538a953bb5390bf03791eb5c965b471e59d17a6132fcb`.

## Context
TL (2026-10-24): "Tarayıcı otomasyonu … bunu yapalım". Bugün ajan web sayfasını açıp okuyamıyor, tıklayıp form
dolduramıyor; platformda tarayıcı yok (yalnızca ön yüz e2e'sinde Playwright). Hedef: asistana "Web tarayıcısı"
yeteneği — kurumun izin verdiği sitelerde sayfa açar, okur, form doldurur; yazan her işlem onaylı.

**Kararlar (TL, 2026-10-24):** erişim kurumun izin listesiyle (varsayılan ağ yok) · yazan işlemler onaylı (açma,
okuma serbest) · sitelere giriş (parola) ilk sürümde yok · indirme plan onayından sonra.

## Yaklaşım (önce hazır çözüm, §6)
**Playwright MCP** (Microsoft, Apache-2.0; erişilebilirlik ağacıyla çalışır, görsel model gerekmez) **sandbox
pod'unda** çalışır: kod çalıştırmanın yalıtımı aynen (agent-sandbox, gVisor, Pod Security `restricted`, kurum
namespace'i, ağ politikası), ağ yalnızca bugünkü çıkış vekilinden ve kurumun alan adı listesinden. Harness ona
mevcut MCP istemcisiyle (`langchain-mcp-adapters`) bağlanır; tıklama / yazma araçları MCP yazma aracı gibi
`WriteGate`'ten geçer (onay kartı, düzenle / reddet, görev kademeleri — yeni onay kodu yok). Yeni kendi kodumuz
yalnızca bağlama: şablon çeşidi, sandbox-service'te MCP geçidi, harness'ta oturum ve araç sınıflaması.

**Neden Playwright MCP (reddedilenler, ADR-078'e yazılır):**
- LangChain `PlayWrightBrowserToolkit` (§6.1 önce LangChain): yalnızca gezinme, CSS seçiciyle tıklama, metin
  çıkarma — yazma / form doldurma aracı yok, sayfa ağacı yok; ihtiyacı karşılamıyor.
- browser-use, Stagehand: kendileri birer ajan döngüsü (LLM'i kendileri çağırır) — LangGraph harness'ının yanında
  ikinci döngü olur; onay, kısıt, denetim bizim katmanımızdan geçmez; güçlü / görsel model ister.
- Chrome DevTools MCP: hata ayıklama odaklı; form akışı için Playwright MCP'den zayıf.
- Kendi Playwright sarmalayıcımız: hazır MCP sunucusu varken kendi kodumuz (§6'ya aykırı).
Playwright MCP: tarayıcı denetimi kodu yazmıyoruz; bağlanma yolu zaten yığında (MCP istemcisi), erişilebilirlik
ağacı referanslarıyla küçük yerel modelle de çalışır, Microsoft bakımlı, Apache-2.0.

## Adımlar (adım başı commit)
1. **ADR-078 + §8 satırı + imaj.** "Sandbox tarayıcısı: Playwright MCP (sabit sürüm + özet, sandbox imajı)".
   `infra/sandbox/browser/Dockerfile`: `mcr.microsoft.com/playwright/mcp` (en az 2 haftalık sürüm, digest) üstünde
   uid 10001, salt okunur kök; başlatma `--headless --isolated --no-sandbox --port 8931 --host 0.0.0.0
   --config` (vekil `10.43.200.53:3128`, Basic kimlik = imzalı çıkış belirteci; `--caps` kapalı: vision, pdf, devtools
   yok). `make sandbox-image` tarayıcı imajını da kurar. İndirme: imaj + Chromium (TL onayıyla).
2. **sandbox modülü.** `domain/k8s.py` `template()`/`variants()`'a `browser` çeşidi (ayrı imaj, port 8931,
   giriş yalnızca sandbox-service'ten, çıkış yalnızca vekile; havuz 0, bellek platform tavanı içinde);
   `contract.py` `open(..., kind="browser")`; `agent_sessions.py` belirteci kurumun alan adlarıyla imzalar.
   sandbox-service'e `/sessions/{id}/mcp` geçidi (Streamable HTTP, akışı olduğu gibi pod'a; kimlik bugünkü servis
   belirteci). `HttpSandboxes` MCP adresini döner.
3. **harness.** `services/browser_tools.py`: ilk tarayıcı aracında oturum açılır (kod araçlarının `_ensure`
   deseni), sonda kapanır (`finish`). Araçlar izin listesiyle: okuma `browser_navigate`, `browser_navigate_back`,
   `browser_snapshot`, `browser_wait_for`, `browser_tabs`; **yazma** `browser_click`, `browser_type`,
   `browser_fill_form`, `browser_select_option`, `browser_press_key`, `browser_handle_dialog`. Dışarıda:
   `browser_evaluate` (keyfi JS), `browser_file_upload`, `browser_drag`, ekran görüntüsü / vision. Yazma araçları
   `McpBinding(write=True)` ile `WriteGate`'e (sohbette onay kartı, `task` kanalında kademe kuralları; kademe 3–4
   kurala uyarsa onaysız — bugünkü `task_auto`). Sayfa ağacı sonucu kısıtla kısaltılır (`browser_result_chars`).
   Bağlama: `tool_setup.py` (kanal `CODE_CHANNELS`, asistan bayrağı, kurum alan adı yoksa araç yok), `engine.py`,
   `toolbox.py`.
4. **studio + portal.** `Definition.browser` (yanlışsa `to_dict`'e girmez: parmak izleri değişmez), şema,
   sihirbaz Yetenekler adımında "Web tarayıcısı" anahtarı (izin listesi boşsa uyarı + Ayarlar › alan adları
   bağlantısı), platform özelliği `browser` (sandbox açık + tarayıcı imajı tanımlı). Çeviri, OpenAPI + tipler.
5. **Kısıtlar.** `browser_result_chars` (12000), `browser_steps_per_run` (30; aşan araç çağrısı reddedilir) —
   `limits.toml`, docs/11. Mevcut `sandbox_domains_per_tenant` aynen.
6. **Belge.** docs/07 (araç, sınıflama, talimat saldırısı notu: sayfa içeriği güvenilmez veri, yazma onaylı),
   docs/03, docs/10, docs/08 (imaj, işletim), demo senaryosuna bir gösterim.

## Bilinçli sınırlar (ilk sürüm)
Yalnızca HTTPS (vekil CONNECT 443) · giriş gerektiren siteler yok · dosya yükleme / indirme yok · görsel (ekran
görüntüsü) yok · koşu sonunda tarayıcı oturumu kapanır (sohbet turları arasında sayfa durumu yok).

## Doğrulama
- Birim: araç sınıflaması (yazma → WriteGate onayı, düzenle / reddet), kanal ve bayrak kapısı, alan adı yoksa araç
  yok, adım sınırı, sonuç kısaltma; şablon / ağ politikası manifest testleri; studio parmak izi değişmez.
- Küme (yerel k3s, gVisor'suz + sunucuda gVisor): `infra/sandbox/k8s_browser_check.py` — izinli alan adı açılır,
  izinsiz ve özel IP reddedilir, pod'dan doğrudan çıkış yok, sandbox-service dışından 8931'e erişim yok.
- Uçtan uca (yerel yığın, tünel kapalıyken): örnek asistan izinli bir sitede formu doldurur → onay kartı → onay →
  gönderilir; reddet → hiçbir şey yazılmaz. Ekran görüntüsüyle (masaüstü + mobil) sihirbaz anahtarı.
- ruff, pytest (pipefail), tsc -b, eslint, prettier, vitest; e2e yalnızca TL isterse.
