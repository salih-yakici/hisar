# RAG hattı

## Alma akışı

```
Yükleme → MinIO + iş kaydı → kuyruk → işçi:
  ayrıştır → normalize → parçala → gömme → indeksle → durum: ready
```

Senkron yapma. 200 sayfalık PDF dakikalar sürer; istek zaman aşımına uğrar.

## Ayrıştırma

| Format | Araç (ADR-017) |
|---|---|
| PDF (metin) | pdfplumber — metin + tablo |
| PDF (taranmış) | Şimdilik `failed: scanned_pdf`; OCR (Tesseract, `tur`) sonraki adım |
| DOCX, PPTX, XLSX | python-docx, python-pptx, openpyxl |
| HTML, MD, TXT | Standart kütüphane |

Kayıt defteri: yeni ayrıştırıcı = yeni kayıt (ör. Recall@8 gerektirirse Docling).

Tablo yapısını koruyan bir ayrıştırıcı seç. Sözleşme ve İK dokümanlarında bilginin
önemli kısmı tablolarda; düz metne çevrilirse satır-sütun ilişkisi kaybolur.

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
3. Hedef: 400-800 token, 80-120 token örtüşme
4. Her parçaya `heading_path` meta verisi ekle
5. Tablolar bölünmez; tablo tek parça olur, taşarsa satır gruplarına ayrılır

`heading_path` cevabın doğruluğunu belirler. "Madde 7.3" yalnız başına anlamsızdır;
hangi bölümde olduğu bilinmeden yorumlanamaz.

## Gömme

- Model: `embedding` takma adı (yerel bge-m3, sunucuda vLLM)
- Toplu çağrı: 32-64 parça/istek
- Boyut şemada sabit (`vector(1024)`); model değişirse yeniden indeksleme gerekir
- Her parçanın gömme girdisi: `heading_path` + içerik (başlık bağlamı kaliteyi artırır)

## Arama

Tek başına vektör araması yetmez. Altı adım (rag-service, 1.4):

```
1. Vektör araması         → pgvector cosine, top 50 (süzgeçli HNSW: iterative_scan)
2. Tam metin (turkish)    → Snowball kökleri, top 50
3. Tam metin (simple, F5) → köksüz sütunda ilk 5 harf önek eşleşmesi, top 50
4. Birleştirme            → ağırlıklı RRF (k=60; vektör 1, FTS listeleri 0,5)
5. Yeniden sıralama       → reranker modeli, top_k (yerelde yok: RRF sırası olduğu gibi)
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
- Sunucuda (1.9) yeniden sıralayıcıyla aynı betik koşulur; reranker RRF sırasını yeniden kurar,
  ağırlık kararı o zaman tekrar değerlendirilir.

### Filtreler

Her sorguda zorunlu:
- `tenant_id` (RLS ayrıca uygular, uygulama da uygular)
- `collection_id IN (...)`
- `is_active = true`
- ACL: `acl_groups = '{}' OR acl_groups && user_groups`

## Bağlam derleme

```
[Kaynak 1] cerceve-sozlesme-2024.pdf · Bölüm 4 > Madde 12 · s.14
<içerik>

[Kaynak 2] ...
```

Sistem promptunda modele talimat: her iddia için kaynak numarası ver, dokümanda
olmayan bilgiyi uydurma, emin değilsen "dokümanda bulunamadı" de.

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
