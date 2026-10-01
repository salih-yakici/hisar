# Kısıtlar

Mimari tam kapsamlı: RAG ve ajan katmanı birinci günden var. Kontrol, kapsamı
daraltarak değil **kısıt koyarak** sağlanır.

Gerekçe: sonradan vana açmak kolay, sonradan mimari eklemek pahalı.

Tüm kısıtlar yapılandırma değeridir, kod sabiti değil. `limits` tablosunda
kiracı bazında saklanır; boş bırakılırsa platform varsayılanı uygulanır.

## Kiracı ve hacim

| Kısıt | Başlangıç | Nerede | Gevşetme koşulu |
|---|---|---|---|
| Aktif kiracı sayısı | 3 | portal-api, kiracı oluşturma | Kapasite ölçümü yapıldıktan sonra |
| Koleksiyon / kiracı | 10 | portal-api | Talep üzerine |
| Doküman / koleksiyon | 500 | portal-api | Parça sayısı eşiğine bakılarak |
| Doküman boyutu | 50 MB | yükleme ucu | Ayrıştırma süresi ölçülünce |
| Toplam parça / kiracı | 200.000 | ingest-worker | pgvector p95 < 200 ms kalırsa |

Toplam parça sınırı pgvector'ün rahat çalıştığı aralıkta kalmak için. Üç kiracı
× 200.000 = 600.000 vektör; HNSW bu hacimde sorunsuz.

## GPU rekabeti — tek H200'ün asıl riski

İndeksleme ile sohbet aynı kartı paylaşıyor. Müşteri 5.000 sayfa yüklediğinde
gömme işçisi GPU'yu doyurur ve o anda sohbet edenlerin gecikmesi fırlar.

| Kısıt | Değer | Nerede |
|---|---|---|
| Eşzamanlı indeksleme işi | **1 (global)** | Arq `max_jobs=1` |
| Gömme parti boyutu | 32 parça | ingest-worker |
| Parti arası bekleme | 200 ms | ingest-worker |
| İndeksleme duraklatma eşiği | vLLM kuyruk > 20 | ingest-worker ön kontrolü |

Son satır önemli: işçi her partiden önce vLLM `/metrics` kuyruk derinliğini
okur, eşiğin üstündeyse bekler. Sohbet her zaman öncelikli.

Portal müşteriye sıra durumu ve tahmini süre gösterir — "işleniyor" yetmez.

## Ajan ve model çağrısı

| Kısıt | Değer | Nerede |
|---|---|---|
| İstek başına girdi tokeni | 100.000 | agent-service |
| İstek başına çıktı tokeni | 8.000 | agent-service |
| Ajan tur sayısı | 8 | agent-service `max_tool_calls` |
| Eşzamanlı ajan / kiracı | 3 | agent-service semaforu |
| Araç çağrısı zaman aşımı | 30 s | agent-service |
| Bağlama konan parça | 8 | rag-service |

Token tavanı olmadan tek kötü prompt aylık bütçenin yarısını yakabilir.
Aşımda `request_token_limit_exceeded` döner, kesilmiş cevap değil.

## Araç yetkisi

| Kısıt | Değer |
|---|---|
| Araç kaynağı | Yalnızca `builtin` |
| Yazma yetkisi | **Kapalı** — tüm araçlar salt okunur |
| Asistan başına araç | 6 |

`http` ve `mcp` araç kaynakları altyapıda var ama kiracı havuzunda kapalı.
Açılması ADR-007'deki otonomi kademesine tabidir.

## Hız sınırı

| Uç | Sınır |
|---|---|
| Doküman yükleme | 20 / saat / kiracı |
| Arama | 60 / dakika / kiracı |
| Ajan çağrısı | 30 / dakika / kiracı |
| Anahtar oluşturma | 10 / gün / kiracı |
| Portal girişi | 10 / dakika / IP |

LiteLLM anahtar bazında `rpm_limit` ve `tpm_limit` ayrıca uygular.

## Gevşetme süreci

Kısıt değiştirmek yapılandırma işidir ama keyfi değil:

1. İlgili metrik ölçülür (GPU doluluk, p95 gecikme, parça sayısı)
2. Kısıt tek seferde **iki katından fazla** artırılmaz
3. Değişiklik `audit_log`'a düşer
4. Bir hafta izlenir, geri alınabilir olsun

## İzlenecek eşikler

| Metrik | Uyarı | Aksiyon |
|---|---|---|
| vLLM kuyruk derinliği | > 20 | İndeksleme duraklar |
| KV cache doluluk | > %90 | Eşzamanlılık düşürülür |
| pgvector p95 arama | > 200 ms | Parça sınırı gözden geçirilir |
| Kiracı token harcaması | bütçenin %80'i | Müşteri uyarılır |
| İndeksleme kuyruğu | > 50 iş | Yükleme hız sınırı sıkılaştırılır |
