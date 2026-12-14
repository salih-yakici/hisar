# Hisar — proje bağlamı

**Hisar**: AI-native bulut hizmetleri. Model, veri ve ajan aynı surların içinde. Kurumsal müşterilere, kendi veri
merkezimizde çalışan LLM, RAG ve ajan platformu. Satılan şey ucuz token değil: **verinin binadan çıkmaması** ve
yönetilen hizmet.

## Önce oku: `docs/ANAYASA.md`

Projenin **tek bağlayıcı** mimari ve süreç kaynağı. Modüller ve tablo sahipliği, sınır kuralları, katmanlar, desenler,
çerçeve kullanımı, değişmez kurallar, test stratejisi, roller, denetmen kapıları ve bitti tanımı oradadır. Bu dosya,
rol dosyaları, skill'ler ve diğer belgeler anayasayla çelişirse anayasa geçerlidir; çelişkiyi sessizce kodla çözme,
söyle.

Özet (ayrıntı ve gerekçe anayasada):
- **Ekip (ADR-098):** ana oturum yöneticidir; plan `planner`, kod sahip ajan (sahiplik: `.claude/skills/team-workflow`),
  kapılar `auditor`. Kod işi sahip ajana verilir.
- **Modüler monolit:** platform · inference · knowledge · studio · evaluation · harness · connections · sandbox ·
  conversations · voice · marketplace. Her tablo tek modülün; modüller yalnızca birbirinin `contract`'ını kullanır;
  durum değişikliği outbox olaylarıyla.
- **Altyapı port arkasında:** vektör indeksi, nesne deposu, kuyruk, kira, model geçidi (LiteLLM).
- **Az kod, doğru mimari; önce hazır çözüm (§6):** yığının yeteneği ve kendi kodumuzda zaten olan (yığını / çerçeveyi
  yeniden yazmayan sözleşme, ortak yardımcı; ikinci kopya yok), sonra olgun ve lisansı uygun kütüphane, ancak hiçbiri
  yoksa yeni kendi kodumuz. Az kod sınırı, sözleşmeyi, testi ve değişmezleri azaltmaz (§1). Taşınan / silinen / adı
  değişen adın tüketicileri ve davranış değişikliğinin sözleşme tüketicileri planda (etki haritası, §10, ADR-102);
  taşıma davranışsız (§4.2.12). Ajan katmanı LangGraph + LangChain v1
  (§6.1). Yama yok.
- **Temiz kod (§4.2)** ve **teknoloji yığını bağlayıcı tablo (§8):** çekirdek, port arkasında, kütüphane, çerçeve, platform / altyapı, test ve kalite.
- **Değişmezler:** kiracı süzgeci + RLS, `hisar_app` rolü, sır kodda değil, model rolü (ad değil), müşteri anahtarı
  aşağıya geçer, içerik loglanmaz, yazma araçları onaylı, göçsüz şema yok, kısıtlar yapılandırmadan.
- **Yama yasak (§1.1).** Yalnızca TL yazılı izin verirse. Seçilen bileşen kendi mekanizmasıyla kullanılır.
- **Kapısız kod yok (§10, ADR-105).** Her işte, bir satır dahil, tek akış: **tek sayfa plan → TL onayı → tasarım
  kapısı (tek tur) → kod → tek kontrol (sonda) → TL onayıyla push**. Keşif tur açmaz; yeni tur yalnızca üç tetikte:
  kabul ölçütü değişir (kullanıcıya görünen davranış; veto alanında eşik, set ya da ölçüm tabanı dahil);
  kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, §6 hazır çözüm seçiminin değişmesi, yama; sahiplik ya da istisnası; mimari / kod standardı kuralının, taban ya da izin listesinin kapsamı);
  güvenlik ya da yetki, kiracı sınırı, veri (göç, saklanan ad), modüller arası sözleşme, üretilen şema ya da dış API'ye planda olmayan bir dokunuş. Plan değişirse karar düşer. "Başla" kapı atlatmaz. Kararlar `docs/denetim/`'de.
- **Teknoloji yığını bağlayıcı (§8):** tabloda olmayan teknoloji kullanılmaz; "geçişte" olanın yeni kullanımı yasak.
- **E2E yalnızca TL isterse** ya da çok büyük değişiklikte.

## Dizin düzeni

```
backend/      Python 3.12 + FastAPI; modüller ve süreçler (anayasa §2, §4)
frontend/     React + TypeScript + Vite portalı
catalog/      Asistan şablonları, MCP kataloğu, skill'ler (YAML / markdown)
evals/        Değerlendirme setleri ve ölçüm betikleri
infra/        Compose, LiteLLM, models.toml, limits.toml, dağıtım betikleri
tools/        Geliştirme / CI araçları, kendi kilidiyle (tools/pyright/: pyright, ADR-094)
docs/         ANAYASA.md + alan belgeleri + ADR tarihçesi
.claude/      14 ajan (agents/) ve ajanlara önyüklenen ortak bilgi skill'leri (skills/) — ADR-098
```

Alan belgeleri: `docs/02` veri modeli · `docs/03` API · `docs/06` RAG hattı · `docs/07` ajan katmanı ·
`docs/08` dağıtım · `docs/10` portal · `docs/11` kısıtlar · `docs/18` hesaplar ve parolalar · `docs/19` ajan harness
yol haritası.

## Yerel geliştirme

Ollama + Qwen 2.5 14B; `infra/models.toml` yerelde `strong` rolünü `hisar-qwen2.5-14b`'ye bağlar. Sunucuya geçişte
yalnızca `.env` içindeki `MODEL_BACKEND` değişir. Kurulum: `docs/04-yerel-gelistirme.md`.

```bash
cd infra && make init && make up && make migrate   # demo kurumu: docs/04 › Yerel demo kurumu
make up-app          # uygulama konteynerleri (yeni kısıt anahtarında hepsi yeniden kurulur)
```

Kaldırma: `make down` (veri korunur) / `make clean` (veri gider). Altyapı akışı: `devops` ajanı (`.claude/agents/devops.md`).

## Arayüz geliştirme

`frontend-design` taban estetik; görsel doğrulama tarayıcıda (ekran görüntüsü); renk, tipografi ve boşluk
`docs/design-dna.md`; PR öncesi `docs/vendor/vercel-web-interface-guidelines.md`. İkinci bir stil skill'i kurulmaz.
Portal ekranı `frontend-engineer` ajanının akışıyla yazılır (`.claude/agents/frontend-engineer.md`).
