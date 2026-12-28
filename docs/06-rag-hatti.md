# RAG hattı

## Alma akışı

```
Yükleme → nesne deposu (RustFS) + iş kaydı → kuyruk → işçi:
  ayrıştır → normalize → parçala → gömme → indeksle → durum: ready
```

Senkron yapma. 200 sayfalık PDF dakikalar sürer; istek zaman aşımına uğrar.

## Ayrıştırma

| Format | Araç (ADR-017) |
|---|---|
| PDF (metin) | pdfplumber — metin + tablo |
| PDF (taranmış) | Şimdilik `failed: scanned_pdf`; OCR sonraki adım (ADR-017 eki: aday PaddleOCR-VL, CPU yedeği Tesseract `tur`) |
| DOCX, PPTX, XLSX | python-docx, python-pptx, openpyxl |
| HTML, MD, TXT | Standart kütüphane |

Kayıt defteri: yeni ayrıştırıcı = yeni kayıt (ör. Recall@8 gerektirirse Docling).

Tablo yapısını koruyan bir ayrıştırıcı seç. Sözleşme ve İK dokümanlarında bilginin
önemli kısmı tablolarda; düz metne çevrilirse satır-sütun ilişkisi kaybolur.

### Uzun ve karmaşık dokümanlar: yapı çıkarma

PDF ve düz metin aynı yapı çıkarıcıdan geçer (`modules/knowledge/domain/documents/parsers/structure.py`). Ayrıştırıcı
satırları düzen ipuçlarıyla verir, yapı orada kurulur:

| Sorun | Kural |
|---|---|
| Madde adı ayrı satırda, "Madde 6 - (1) …" satırı gövdeyle başlıyor | Kenar başlığı (1–3 kısa satır, noktalama ile bitmez) + "Madde N" → `Madde 6 — İşyerinin yükleniciye teslimi`; satırın kalanı gövde. "Madde 12 Ödeme" tek satır olduğu gibi |
| "BİRİNCİ BÖLÜM" tanınmıyordu | Sıra sayılı bölüm/kısım → 1. seviye, ardından gelen satır bölümün adı (`BİRİNCİ BÖLÜM — Genel Hükümler`) |
| Değişiklik notu başlığa karışıyor | `(Değişik: …)`, `(Ek fıkra: …)` başlığa değil madde gövdesine |
| Sayfanın bütün satırları tek paragraf | PDF'te girinti ya da belirgin satır aralığı yeni paragraf; fıkra/bent işareti (`(2)`, `a)`, `1)`, `•`) her zaman |
| Sayfa sonu paragrafı bölüyor | Sayfa geçişi paragrafı bölmez; paragraf sayfa aralığını taşır (`page_to`) |
| Sayfa numarası ve üst/alt bilgi metne karışıyor | Sayfanın üst/alt %7'sinde sayfa numarası biçimindeki ve sayfaların yarısından çoğunda tekrar eden satırlar atılır |
| Dipnot gövdenin ortasına giriyor | Satır başındaki küçük üst simge rakam dipnotu başlatır (yazı boyu gövdeyle aynı olsa bile); dipnot `Dipnot: …` paragrafı olarak işaretinin geçtiği bloğun ardına konur; gövdedeki üst simge işaret metinden çıkar |

Kapsam dışı: çok sütunlu sayfa düzeni (satırlar sütunlar arasında karışabilir) ve taranmış PDF (OCR).

### Türkçe normalizasyonu

Ayrıştırma sonrası zorunlu adım:

- Bozuk kodlama düzeltmesi (eski dokümanlarda sık)
- Unicode NFC normalizasyonu
- Tireli satır sonu birleştirme (`sözleş-\nme` → `sözleşme`)
- Fazla boşluk ve kontrol karakteri temizliği

Bunu atlarsan arama "sözleşme" kelimesini bulamaz.

## Parçalama

Sabit uzunlukla bölme. Yapı farkında böl:

1. Başlık hiyerarşisini çıkar (`Bölüm 4` → `Madde 12` → `12.3`)
2. Başlık sınırlarında böl, bölüm çok uzunsa paragraf sınırında alt-böl
3. Üst sınır 800 token, ~100 token örtüşme (aynı bölüm içinde; okuma görünümü örtüşmeyi çıkarır)
4. Her parçaya `heading_path` meta verisi ekle
5. Tablolar bölünmez; tablo tek parça olur, taşarsa satır gruplarına ayrılır
6. Uzun paragraf Türkçe cümle sınırında bölünür (`domain/sentences.py`: "md.", "vb.", "R.G." gibi
   kısaltmalar, "13. Dairesi" gibi sıra sayıları, baş harfler cümle sonu sayılmaz). Tek cümle sınırı aşarsa
   sırasıyla `;` / `:` / `,` sınırında, en son kelime sınırında — kelime ortasından asla

`heading_path` cevabın doğruluğunu belirler. "Madde 7.3" yalnız başına anlamsızdır;
hangi bölümde olduğu bilinmeden yorumlanamaz.

## Gömme

- Model: `embedding` takma adı (yerel bge-m3, sunucuda vLLM)
- Toplu çağrı: 32-64 parça/istek
- Boyut şemada sabit (`vector(1024)`); model değişirse yeniden indeksleme gerekir
- **Gömme boyutu (DZ4 adım 6):** tek kaynak `infra/models.toml` gömme modelinin `dimensions` alanı (iki arka uçta
  aynı; rag-service, ingest-worker ve uzun süreli bellek store'u bağlamada buradan okur). Göçlerdeki her
  `vector(N)` (0001 `chunks`, 0024 soru içgörüleri, 0041 araç kataloğu, 0080 bellek store'u) buna eşit
  (`tests/test_embedding_dimensions.py`). **Göç notu:** boyut değişirse eski göçler değiştirilmez; sütunları yeni
  boyuta çeviren yeni göç yazılır, `dimensions` aynı değişiklikte güncellenir ve bütün dokümanlar, sorular, araç
  kataloğu ve bellek notları yeniden gömülür (eski vektörler yeni modelle aynı uzayda değildir)
- Her parçanın gömme girdisi: `heading_path` + içerik (başlık bağlamı kaliteyi artırır)

## Arama

Tek başına vektör araması yetmez. Altı adım (rag-service, 1.4). Parça okuma ve yazma `VectorIndex` portunun
pgvector adaptöründe (M2, ADR-061); sorgu gömmesi her zaman çağıranın anahtarıyla (portal "Arama dene" kurumun
çağrı anahtarı, genel RAG API'si müşterinin anahtarı):

```
1. Vektör araması         → pgvector cosine, top 50 (süzgeçli HNSW: iterative_scan)
2. Tam metin (turkish)    → Snowball kökleri, top 50
3. Tam metin (simple, F5) → köksüz sütunda ilk 5 harf önek eşleşmesi, top 50
4. Birleştirme            → ağırlıklı RRF (k=60; vektör 1, FTS listeleri 0,5)
5. Yeniden sıralama       → reranker modeli (RRF'nin ilk 3×top_k adayı), top_k (yerelde yok: RRF sırası)
6. Bağlam derleme         → kaynak referanslarıyla (1.5, agent-service)
```

FTS sorgusunda terimler VEYA'lanır (doğal dil sorusunda tüm kelimeler geçmez), sıralamayı
`ts_rank_cd` yapar.

**Türkçe kök bulma sorunu ve F5 listesi:** Postgres `turkish` (Snowball) kökleyicisi
tutarsız: "izin" → `iz` (eki iyelik sanıyor), "izinler" → `izin`; ikisi eşleşmez. Kökleme
kelime başına bağlamsız olduğu için köksüz tam eşleşme (`simple`) bunu çözmez — aynı yüzey
biçimini zaten ikisi de bulur. Çözüm, Türkçe bilgi erişiminde bilinen güçlü taban çizgisi
**F5**: sorgu kelimesinin ilk 5 harfi önek olarak aranır (`'izin':*` → "izinleri", "izinli").
`tsv_simple` sütunu (göç 0010) bu listeye hizmet eder; 3 harften kısa kelimeler alınmaz (her
şeyle eşleşir). Ters yön ("izinler" sorgusu, dokümanda "izin") F5'te de kaçar; onu vektör
listesi yakalar. Büyük/küçük harf ("İzin"/"izin") doğru katlanıyor.

Yeniden sıralama adımını atlama. Yeniden sıralayıcı cevap kalitesindeki en büyük tek
iyileştirmedir ve GPU'da neredeyse bedava çalışır.

**Yeniden sıralama (RR, 2026-10-16).** rag-service `RERANKER=litellm` (sunucuda zorunlu, check-env): LiteLLM
`/v1/rerank`, `reranker` rolü, **çağıranın anahtarıyla** (kurum anahtarı; model kurum takımlarının izninde, fiyatlı —
ADR-009 korunur). Sorgu ve parça modelin talimat biçimiyle gönderilir (`models.toml` `rerank_query` /
`rerank_document`; Qwen3-Reranker ham metinle sıralamayı bozuyor). Yeniden sıralayıcı hata verir ya da
`RERANK_TIMEOUT_S` (5 sn) aşılırsa arama durmaz, RRF sırasıyla döner: uyarı `search.rerank_failed` (içeriksiz) +
`hisar_search_rerank_failures_total`. `score` alanı yeniden sıralayıcının ilgililik puanı olur (0–1).
Ölçüm: `evals/reports/2026-10-16-rerank.md` — uzun sette Recall@3 0,80 → 0,95, MRR 0,66 → 0,86; kısa set tavanda
(MRR 0,91 → 0,89, tek soru); gecikme +170–320 ms.

### RRF formülü

```
score(d) = Σ w_i / (k + rank_i(d))    k = 60, w_vektör = 1, w_FTS = FTS_WEIGHT (0,5)
```

Listelerdeki sıralamadan beslenir; skorları normalize etmeye gerek kalmaz.

### Ölçüm sonuçları (1.4, `make eval-search`)

Derlem `evals/search/`: 6 Türkçe kurum dokümanı (izin, iş sözleşmesi, KVKK, bilgi güvenliği,
seyahat, disiplin — ortak kelimeli şaşırtıcılar dahil), 42 parça, 43 soru (çekim, eş anlam,
günlük dil ve tam terim: kanun no, e-posta, "VPN"). Yerel: bge-m3, yeniden sıralayıcı yok.

| Listeler | Recall@8 | MRR |
|---|---|---|
| yalnız vektör | 1,00 | 0,98 |
| yalnız turkish FTS | 0,91 | 0,64 |
| yalnız simple F5 | 0,98 | 0,75 |
| vektör + turkish (eşit RRF) | 1,00 | 0,90 |
| vektör + turkish + F5, eşit ağırlık | 1,00 | 0,88 |
| **vektör + turkish + F5, FTS 0,5 (varsayılan)** | **1,00** | **0,92** |

Okuma:
- **F5 işe yarıyor:** köksüz önek listesi tek başına turkish FTS'ten belirgin iyi (0,98 / 0,75'e
  karşı 0,91 / 0,64) — kökleyici sorunu sayıyla görünür.
- **Bu derlemde vektör tek başına en iyi.** bge-m3 tam terimleri bile buluyor. Eşit ağırlıklı
  RRF zayıf FTS sıralamalarıyla doğru parçayı aşağı itiyor; FTS ağırlığı 0,5 bu kaybın yarısını
  geri alıyor. Hibrit yine de kalır: büyük koleksiyonlarda (binlerce parça) gömmenin kaçırdığı
  ürün kodu, sözleşme numarası, kişi adı gibi terimleri FTS yakalar; 42 parçalık sette bu
  durum oluşmuyor. Ağırlığı 43 soruya göre daha fazla oynatmak aşırı uyum olur.
- **Recall@8 doygun:** 42 parçada ilk 8 derlemin %19'u; ayırt eden metrik şimdilik MRR. Set,
  ilk gerçek müşteri koleksiyonuyla (izinli, anonimleştirilmiş sorular) büyütülmeli.
- Sunucuda yeniden sıralayıcıyla ölçüldü (RR, `RERANK_URL=… make eval-search`): MRR 0,89 (tek soru farkı).
  FTS ağırlığı yeniden sıralayıcıyla aday havuzunu besler; ağırlık değişmedi.

### Uzun doküman ölçümü (`make eval-long`)

Set `evals/search/long/`: Yapım İşleri Genel Şartnamesi (31 sayfa PDF, 51 madde, uzun fıkralar, dipnotlar,
değişiklik notları), 64 soru. Doğru parça başlıkla değil **kanıt cümlesiyle** tanımlanır (parça içeriği
kanıtı içeriyorsa isabet) — ölçüm parçalayıcıdan bağımsız. Betik ayrıca parça kalitesini raporlar.

| Parça kalitesi | Önce | Sonra |
|---|---|---|
| Kanıtı bölünen soru | 1 / 64 | 0 / 64 |
| Başlığa gövde metni karışan parça | 79 / 80 | 0 / 79 |
| Cümle ortasından başlayan parça | 50 / 80 | 2 / 79 |
| Etiketsiz dipnot karışan parça | 2 | 0 |
| Başlık yolu örneği | `EK-8 › Madde 6 - (1) Sözleşmenin imzalanmasından sonra…` | `İKİNCİ BÖLÜM — İşyerleri › Madde 6 — İşyerinin yükleniciye teslimi` |

| Arama (Recall@8 / Recall@3 / MRR) | Önce | Sonra |
|---|---|---|
| yalnız vektör | 0,86 / 0,80 / 0,72 | 0,92 / 0,81 / 0,69 |
| vektör + turkish + F5 (varsayılan) | 0,88 / 0,77 / 0,65 | 0,92 / 0,77 / 0,67 |

Parça üst sınırı denemesi (aynı set, sonrası): 400 → 0,92 / 0,81 / 0,70; 600 → 0,92 / 0,81 / 0,66;
800 → 0,92 / 0,77 / 0,67 (varsayılan listeler). Fark gürültü düzeyinde (bir soru = 0,016); sınır 800 kaldı.

Okuma:
- Parça kalitesi kökten düzeldi; arama sıralamasına etkisi sınırlı (Recall@8 +0,04). Kalan kaçırmalar
  anlam boşluğu ("kazıda tarihi eser" ↔ "kültür değerleri, sanat eserleri") ve tanım listesi gibi çok
  konulu parçalar — bunlar **yeniden sıralayıcının** işi: sunucuda yeniden sıralayıcıyla 0,97 / 0,95 / 0,86 (RR).
- İki sette de FTS listeleri MRR'ı vektör tek başınayken düşürüyor; ağırlık kararı yeniden sıralayıcıyla
  birlikte yeniden ölçülür (kısa set: 1,00 / 0,91, değişmedi).

### Filtreler

Her sorguda zorunlu:
- `tenant_id` (RLS ayrıca uygular, uygulama da uygular)
- `collection_id IN (...)`
- `is_active = true`
- ACL: `acl_groups = '{}' OR acl_groups && user_groups`

## Bağlam derleme

```
[1] cerceve-sozlesme-2024.pdf · Bölüm 4 › Madde 12 · s.14 (doküman <kimlik>)
<içerik>

[2] ...
```

Hazır genel asistan ve doküman asistanının sabit metni kaynağın numarasını yazdırır (`[1]`);
doküman asistanı yalnızca araçlardan gelen doküman içeriğine dayanır
(`backend/modules/harness/domain/assistant.py`). Kurumun kendi asistanında kaynak numarası
asistanın talimatına bağlıdır. "Bilgiyi uydurma" kuralı sabit metinde yoktur: genel
asistanın ve yeni asistanın talimat alanında varsayılan metin olarak gelir, kurum
değiştirebilir ya da silebilir.

## Kalite ölçümü

Her koleksiyon tipi için 30-50 soruluk bir değerlendirme seti tut. Ölçülecekler:

| Metrik | Ne gösterir |
|---|---|
| Recall@8 | Doğru parça ilk 8'de mi |
| MRR | Doğru parça kaçıncı sırada |
| Kaynaksız iddia oranı | Model uydurma yapıyor mu |

Parçalama veya gömme modeli değiştiğinde bu set yeniden koşulur. Set olmadan
"iyileştirme" yaptığını iddia edemezsin.

## Yapılmayacaklar

- Qdrant/Milvus kurmak (gerekçe: `docs/adr/README.md`)
- Open WebUI'ın yerleşik RAG'ini kullanmak (API'den çağrılamaz)
- Tek sorguda 50+ parça bağlama koymak (kalite düşer, maliyet artar)
