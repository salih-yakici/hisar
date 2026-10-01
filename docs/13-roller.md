# Roller

İki tür rol var ve karıştırılmamalı:

**İnsan rolleri** — kararı veren, onaylayan, sorumluluğu taşıyan. Şu an iki kişi.

**AI ajan rolleri** — kodu yazan. `.claude/agents/` altında tanımlı; Claude Code
ile çağrılır. Her biri bir insan rolünün eli gibi çalışır, yerine geçmez.

> `.claude/` klasörü nokta ile başladığı için Windows Gezgini ve macOS Finder'da
> varsayılan olarak gizlidir. Görmek için: Windows'ta *Görünüm → Gizli öğeler*,
> macOS'ta Finder'da `Cmd + Shift + .`

## Genel tablo

| Kod | Rol | Tür | Ajan dosyası | Sahip olduğu dizin |
|---|---|---|---|---|
| TL | Teknik lider / ürün sahibi | İnsan | — (`reviewer` ile çalışır) | `docs/`, ADR'ler |
| URN | Ürün mühendisi — backend | Ajan | `backend` | `backend/portal_api/`, ortak altyapı, göçler |
| URN | Ürün mühendisi — frontend | Ajan | `frontend` | `frontend/` |
| AIE | AI mühendisi — ajan | Ajan | `ai-engineer` | `backend/agent_service/`, `catalog/` |
| AIE | AI mühendisi — RAG | Ajan | `rag-engineer` | `backend/rag_service/`, `backend/ingest_worker/` |
| AIQ | AI kalite ve değerlendirme | Ajan | `ai-quality` | `evals/` |
| PLT + SRE | Platform, DevOps, nöbet | Ajan | `devops` | `infra/`, CI |
| SEC | Güvenlik ve uyum | Ajan | `security` | Çapraz — veto yetkisi |
| SME | Alan uzmanı | İnsan | — | Değerlendirme setlerindeki doğru cevaplar |
| — | Kod inceleyici | Ajan | `reviewer` | Çapraz — PR kapısı |

Kod sütunu fizibilite Excel'indeki rol kodlarıyla aynı.

## İnsan rolleri

### TL — Teknik lider (siz)
**Karar verir:** kapsam, öncelik, ADR'lerin kabulü, kısıt gevşetme, PR birleştirme.
**Onaylar:** her ADR, her şema değişikliği, her yeni bileşen.
**Devretmez:** mimari kararı ajana bırakmaz. Ajan önerir, TL karar verir.

### SME — Alan uzmanı (mevcut operasyon ekibinden)
**Tek görevi:** değerlendirme setlerindeki doğru cevapları onaylamak.
"Bu sözleşmede fesih ihbar süresi 90 gün mü?" sorusunun cevabını mühendis
belirleyemez. SME olmadan değerlendirme seti olmaz; set olmadan şablon yayınlanmaz.

## AI ajan rolleri

Her ajan dosyasında aynı yapı var: kapsam, sorumluluk, değişmez kurallar,
**sınır (yapmaz)**, devir, okuma listesi. "Sınır" bölümü en önemlisi — rollerin
birbirinin işine girmemesini sağlar.

### backend (URN)
Portal API, servisler arası ortak altyapı (oturum, kiracı bağlamı, hata biçimi),
Alembic göçleri. **Ajan ve RAG mantığını yazmaz** — onların üzerine oturduğu
temeli yazar.

### frontend (URN)
Portal arayüzü. Tasarım DNA'sına bağlı, her ekranı tarayıcıda Playwright ile
görmeden teslim etmez. **Yeni renk veya boşluk değeri uydurmaz.**

### ai-engineer (AIE)
Ajan döngüsü, araçlar, promptlar, katalog şablonları. Müşteri anahtarını aşağıya
geçirir (ADR-009). **Arama algoritmasını değiştirmez, şablonu kendi başına
yayınlamaz.**

### rag-engineer (AIE)
Alma hattı, ayrıştırma, Türkçe normalizasyon, parçalama, gömme, hibrit arama.
**Ajanın aramayı nasıl kullandığına karışmaz.**

### ai-quality (AIQ)
Değerlendirme setleri, ölçüm, gerileme testi, LLM-as-judge kalibrasyonu.
**Yayın kapısıdır:** set olmadan veya eşiğin altında şablon yayınlanmaz.
**Kendi işini değerlendirmeme ilkesi:** ajanı veya arama hattını yazan rol kendi
çıktısını değerlendirmez.

### devops (PLT + SRE)
Compose, CI, dağıtım, izleme, GPU sunucusu. Elle `docker run` yok. **Kısıtı kod
sabitine çevirmez**, yapılandırmadan okur.

### security (SEC)
RLS ve rol ayrımı, yetki modeli, denetim kaydı, silme, loglama politikası.
**Veto yetkisi var:** yeni tablo, yazma yetkili araç, yeni dış erişim noktası,
loglama değişikliği ve kimlik doğrulama değişikliği bu rolün onayı olmadan
birleştirilmez.

### reviewer
PR kapısı. Önce çok kiracılık, gizlilik ve yetki (reddetme sebepleri), sonra
diğerleri. TL adına inceler, TL'nin yerine karar vermez.

## Kim neyi onaylar

| Değişiklik | Yazar | Zorunlu onay |
|---|---|---|
| Yeni endpoint | backend / ai-engineer / rag-engineer | reviewer |
| Yeni tablo veya RLS politikası | backend | **security** + reviewer |
| Göç | backend | reviewer |
| Portal ekranı | frontend | reviewer |
| Ajan veya araç | ai-engineer | reviewer |
| Yazma yetkili araç | ai-engineer | **security** + **TL** + ADR |
| Katalog şablonu yayını | ai-engineer | **ai-quality** (set + eşik) |
| Parçalama veya arama değişikliği | rag-engineer | **ai-quality** (gerileme) |
| Compose / altyapı | devops | reviewer |
| Yeni dış erişim / port | devops | **security** |
| Yeni bileşen | herhangi | **TL** + ADR |
| Kısıt gevşetme | devops | **TL** + metrik kanıtı |
| Değerlendirme setindeki doğru cevap | ai-quality | **SME** |

Kalın yazılanlar atlanamaz.

## Çakışma çözümü

İki rol aynı dosyaya dokunmak zorundaysa:
1. Dizin sahibi rol (yukarıdaki tablo) yazar
2. Diğer rol talebini gerekçesiyle iletir
3. Anlaşmazlıkta TL karar verir

Ajanlar arasında sessiz çakışma olmaz: bir ajan kendi dizini dışında değişiklik
gerektiğini fark ederse yapmaz, söyler.

## İki kişilik ekipte pratik

Sekiz ajan rolü var ama iki insan. Pratikte:

- Her ikiniz de TL rolündesiniz; ADR ve birleştirme kararını birlikte verin
- Görev başlatırken hangi ajan rolünün çağrılacağını açıkça belirtin
  ("backend rolüyle kiracı tablosunu yaz")
- `security` ve `ai-quality` rollerini atlamayın — iki kişilik ekipte en kolay
  atlanan ve sonradan en pahalıya patlayan ikisi
- SME tahsisini mevcut operasyon ekibinden şimdiden isteyin; değerlendirme
  setleri onlarsız yazılamaz
