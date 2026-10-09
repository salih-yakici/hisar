# Hisar — proje bağlamı

**Hisar**: AI-native bulut hizmetleri. Model, veri ve ajan aynı surların içinde.

Bu dosya, kod yazan her AI asistanının ilk okuyacağı dosyadır. Değişiklik yapmadan önce
`docs/` altındaki ilgili dokümanı da oku.

## Ne inşa ediyoruz

Kurumsal müşterilere, kendi veri merkezimizde çalışan bir **LLM ve RAG platformu**.
Müşteri kendi dokümanlarını yükler, hazır asistan şablonlarından birini seçer veya
özelleştirir, kendi uygulamasından API ile ya da sohbet arayüzünden kullanır.

Satılan şey ucuz token değil: **verinin binadan çıkmaması** ve yönetilen hizmet.

## Mimari özet

```
Portal (sohbet, playground, gömülü pencere) / Müşteri uygulaması
          ↓
     LiteLLM gateway          (anahtar, kota, yönlendirme)
          ↓
RAG servisi   |   Ajan servisi
          ↓
vLLM modelleri | Postgres + pgvector | RustFS (S3)
```

Detay: `docs/01-mimari.md`

## Teknoloji kararları (değiştirmeden önce ADR oku)

| Alan | Seçim | Gerekçe |
|---|---|---|
| Model sunumu | vLLM (prod), Ollama (yerel) | OpenAI uyumlu API |
| Gateway | LiteLLM | Sanal anahtar, kota, kayıt kutudan çıkıyor |
| Vektör | pgvector | Postgres zaten var; RLS ile kiracı izolasyonu |
| Ajan çalışma zamanı | LangGraph | MIT, çok kiracılı ticari kullanıma açık |
| AI izleme | Langfuse (self-hosted) | Cloud sürümü ASLA — veri yurt dışına çıkar |
| Metrik, log, alarm | Prometheus + Loki + Alloy + Alertmanager + Grafana (self-hosted) | Tek ekran, alarmlar kod olarak; SaaS ASLA (ADR-016) |
| Nesne deposu | RustFS (S3 uyumlu, Apache-2.0) | Ham dosya ve sürümler; MinIO 2026'da dağıtımı bıraktı (ADR-028) |
| Backend | Python 3.12 + FastAPI | |
| Frontend | React + TypeScript + Vite | |
| İş kuyruğu | Redis + Arq | Redis zaten Langfuse ile geliyor |

Kullanılmayacaklar ve nedenleri: `docs/adr/README.md`

## Değişmez kurallar

1. **Her sorgu kiracı filtreli.** `tenant_id` olmadan hiçbir SELECT yazılmaz. RLS açık
   olsa bile uygulama katmanında da filtrele.
2. **Sır kodda durmaz.** Ortam değişkeni veya dosya. `.env` asla commit edilmez.
3. **Model adı koda gömülmez.** Kod rol adlarını (`strong` / `medium` / `embedding` …) kullanır;
   rol → ad (`bp-` önekli) yalnızca `infra/models.toml`'da; LiteLLM ve vLLM yapılandırması ondan
   üretilir (`make models`, ADR-026).
4. **Araç çıktısı varsayılan olarak loglanmaz.** Müşteri verisi içerebilir.
5. **Yazma yetkisi olan araçlar varsayılan kapalı** ve onay gerektirir (onay akışı: ADR-040).
6. **Göç (migration) olmadan şema değişmez.** Alembic kullanılır.
7. **agent-service müşterinin anahtarını aşağıya geçirir.** Kendi servis
   anahtarını kullanmaz — harcama yanlış yere yazılır (ADR-009).
8. **Uygulama `hisar_app` rolüyle bağlanır**, tablo sahibi değildir. Sahip
   rolle bağlanmak RLS'i sessizce devre dışı bırakır (ADR-010).
9. **Kısıtlar yapılandırmadan gelir**, kod sabitinden değil (`docs/11-kisitlar.md`).
10. **Kod `docs/14-kod-mimarisi.md` yapısına uyar.** Katman atlayan import yok,
    bağlama yalnızca `dependencies.py`'de, kalıp ilk gerçek ihtiyaçla gelir.
    `tests/test_architecture.py` bunu denetler.

## Dizin düzeni

```
backend/      FastAPI servisleri (portal-api, rag-service, agent-service, ingest-worker)
frontend/     React portal
catalog/      Asistan şablonları (YAML)
evals/        Değerlendirme setleri ve ölçüm betikleri
infra/        docker-compose, yapılandırmalar, dağıtım betikleri
docs/         Mimari ve karar dokümanları
.claude/      Rol tanımları ve skill'ler
```

## Yerel geliştirme

Ollama + Qwen 2.5 14B kurulu. `models.toml` bunu yerelde `strong` rolüne bağlar (`bp-qwen2.5-14b`);
kod sunucuya taşındığında değişmez, yalnızca `MODEL_BACKEND` değişir. Kurulum: `docs/04-yerel-gelistirme.md`

## Çalışma şekli

- Küçük, tek amaçlı PR'lar
- Her endpoint için test
- Şema değişikliği → göç dosyası + `docs/02-veri-modeli.md` güncellemesi
- Mimari karar → `docs/adr/` altına yeni ADR

**Roller, sorumluluk sınırları ve onay matrisi: `docs/13-roller.md`**
**Geliştirme süreci, rol devirleri ve bitti tanımı: `docs/12-gelistirme-sureci.md`**
**Kod mimarisi, katmanlar, SOLID ve kalıp kataloğu: `docs/14-kod-mimarisi.md`**
**Hesaplar, parolalar, sistem kullanıcıları ve sırlar: `docs/18-hesaplar-ve-parolalar.md`**

Rol bazlı talimatlar: `.claude/agents/` · Skill'ler: `.claude/skills/`
Dizin: `.claude/README.md`

## Arayüz geliştirme

| Araç | Rol |
|---|---|
| `frontend-design` (Anthropic) | Taban estetik. Her zaman açık |
| **Playwright MCP** | Görsel geri bildirim döngüsü. Kod → tarayıcı → ekran görüntüsü → düzelt |
| `docs/design-dna.md` | Renk, tipografi, boşluk, hareket — somut değerlerle tanımlı |
| `docs/vendor/vercel-web-interface-guidelines.md` | PR öncesi erişilebilirlik ve UX kontrolü |

**Tek stil motoru kuralı.** frontend-design taban çizgisidir. Üzerine ikinci bir
stil skill'i (Taste Skill, UI UX Pro Max vb.) kurulmaz — çelişen talimatlar
sonucu ilkinden kötü yapar.

Portal ekranı yazarken `.claude/skills/portal-ekrani` akışını izle.

## Altyapı

Her şey `infra/` altında Docker Compose ile. Elle `docker run` yok.

```bash
cd infra && make init && make up && make migrate && make seed
```

Yerelden sunucuya geçiş tek değişken: `.env` içinde `MODEL_BACKEND=ollama` → `vllm`.
Kaldırma: `make down` (veri korunur) / `make clean` (veri gider).

Detay ve servis ekleme kuralları: `.claude/skills/kurulum/SKILL.md`
