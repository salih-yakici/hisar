# Ajan katmanı

## Çalışma zamanı

LangGraph üzerine ince bir sarmalayıcı. LangGraph hazır ajan vermez — durum grafiğini,
araç şemalarını ve hata akışını biz yazarız.

Döngü: mesaj → model → (araç çağrısı → sonuç → model)* → yanıt

`max_tool_calls` ile sınırla. Model döngüye girerse maliyeti sen ödersin.

## Yerleşik araçlar

| Araç | İmza | Yazma |
|---|---|---|
| `search_documents` | `(query, collection_ids?, top_k?)` | hayır |
| `get_document` | `(document_id, page_from?, page_to?)` | hayır |
| `list_documents` | `(collection_id)` | hayır |
| `compare_documents` | `(doc_a, doc_b)` | hayır |
| `extract_fields` | `(document_id, schema)` | hayır |
| `calculate` | `(expression)` | hayır |

### calculate neden zorunlu

Modeller tarih aritmetiğinde düzenli hata yapar ve emin görünür. "14 Mart 2024'te
başladı, 36 ay süreli, 90 gün ihbar — son ihbar tarihi?" sorusunu kafadan hesaplarsa
yanlış cevap verir. Hukuk ve İK bağlamında kabul edilemez. Deterministik araca devret.

İlk sürümde güvenli bir ifade değerlendiricisi yeter (`simpleeval` + tarih fonksiyonları).
Arayüzü sandbox'a bağlanabilecek şekilde tasarla; asistan tanımları değişmesin.

## Araç kaynakları

| Kaynak | Ne zaman | Durum |
|---|---|---|
| `builtin` | Faz 2 | Yerleşik altı araç |
| `http` | Faz 3 | Formdan tanımlanan REST çağrısı |
| `mcp` | Faz 3 | Müşterinin MCP sunucusu, konnektör üzerinden |

Araç tanımında `description` ZORUNLU ve asgari 40 karakter. `GET /api/v2/inv/qry`
modele hiçbir şey anlatmaz; "stok kodu verildiğinde depolardaki güncel miktarı döner"
işe yarar. Araç kalitesini belirleyen tek alan budur.

## Yetki modeli

Üç katman, hepsi zorunlu:

1. **Kiracı havuzu** — hangi araçlar bu kiracıda açık. Siz belirlersiniz.
2. **Asistan listesi** — asistan havuzdan seçer, havuz dışına çıkamaz.
3. **Yazma onayı** — `write_access: true` olan araç çağrıldığında insan onayı.

Müşteri kötü bir asistan kurabilir ama sistemine zarar veremez. Sınırı siz çizdiniz.

## Otonomi kademeleri

Yazma yetkisine kademeli geçilir, asla doğrudan değil:

1. **Salt okunur** — teşhis eder, öneri üretir. Faz 2 ve 3'ün başı burada.
2. **Taslak** — değişikliği hazırlar, insan uygular.
3. **Onaylı uygulama** — insan onaylar, ajan uygular, geri alma hazır.
4. **Sınırlı otonomi** — beyaz listedeki, geri alınabilir, düşük riskli işlemler.

Her müşteri için ayrı ayrı, kanıt biriktikten sonra ilerlenir.

## Şablon ve çatallama

Katalog şablonu: `tenant_id = NULL`, `knowledge_bases` boş.

Müşteri çatallar → kopya oluşur, `forked_from` dolar, `tenant_id` atanır, müşteri
kendi koleksiyonunu bağlar ve promptu düzenler.

Arayüzde ayrım görünür olsun:
- **Doğrulanmış şablon** — değerlendirme seti var, siz garanti ediyorsunuz
- **Özel asistan** — müşteri kurdu, garanti yok

Bu ayrım hem dürüst hem koruyucu. Özel asistan hata verdiğinde sözleşme
tartışmasında fark yaratır.

## Sınırlar

- Asistan başına 5-6 araç. Fazlası model seçiminde hata oranını artırır.
- Katalogda 10'dan fazla araç tutma; bağlam şişer.
- Görsel akış tasarımcısı YAPMA. Akışı model belirler; akış çizmek olmayan bir
  kontrolü varmış gibi göstermektir. Yapılandırma formu yeterli.

## Değerlendirme

Her katalog şablonunun değerlendirme seti olmalı (en az 40 senaryo, doğru
cevaplarıyla). Set olmadan şablon yayınlama — model sürümü değiştiğinde onlarca
müşteride sessizce bozulur ve haberin olmaz.
