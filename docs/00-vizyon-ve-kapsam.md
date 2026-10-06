# Vizyon ve kapsam

**Hisar** — AI-native bulut hizmetleri. Adı, ürünün özünden geliyor: veri
surların içinde kalır, binadan çıkmaz.

## Problem

Kurumsal müşteriler LLM kullanmak istiyor ama verilerini OpenAI veya Anthropic'e
göndermek istemiyor. Kendi altyapılarını kurmak için ne ekipleri ne vakitleri var.

## Çözüm

Kendi veri merkezimizdeki GPU'lar üzerinde çalışan, çok kiracılı bir platform:

1. **LLM erişimi** — OpenAI uyumlu API, sanal anahtar, kota, kullanım raporu
2. **RAG** — müşteri dokümanlarını yükler, anlamsal arama yapar
3. **Asistan katalogu** — hazır şablonlar (sözleşme, İK, hukuk), çatallanabilir
4. **Sohbet arayüzü** — portalın kendisi: "Asistana sor", playground ve müşteri uygulamasına gömülen pencere (ADR-020). Ayrı sohbet ürünü (Open WebUI) kurulmaz (karar 2026-10-06, ADR-008)

## Kim için

Birincil: mevcut yönetilen hizmet müşterilerimiz. Satış kanalı hazır.
İkincil: veri ikameti zorunluluğu olan kurumlar.

## Kapsam

**Mimari birinci günden tam** (ADR-012): RAG hattı ve ajan katmanı dahil.
Kontrol kısıtlarla sağlanır, kapsam daraltarak değil.

| Katman | Durum |
|---|---|
| LLM erişimi, anahtar, kota | Tam |
| RAG: yükleme, indeksleme, hibrit arama | Tam, hacim kısıtlı |
| Ajan: yerleşik araçlar, katalog, çatallama | Tam, salt okunur |
| Çok kiracılık, ACL, denetim kaydı | Tam |
| Yazma yetkili araçlar, MCP konnektörü | Altyapı var, izin kapalı |

Başlangıç kısıtları: 3 pilot kiracı, tek eşzamanlı indeksleme işi, salt okunur
araçlar, istek başına token tavanı. Ayrıntı: `docs/11-kisitlar.md`

Gevşetme metrik ölçümüne dayanır: `docs/09-yol-haritasi.md`

## Kapsam dışı

- Model eğitimi veya ince ayar
- Görsel ajan tasarım arayüzü (talep kanıtlanana kadar)
- Müşteri sahasına kurulum (ayrı ürün)
- Yurt dışı model sağlayıcılarına yönlendirme

## Başarı ölçütleri

| Ölçüt | Hedef |
|---|---|
| Pilot kiracı kendi dokümanlarıyla üretimde soru soruyor | Aşama 1 sonu |
| Değerlendirme seti Recall@8 | > %90 |
| GPU doluluk ve p95 gecikme ölçülebiliyor | Aşama 1 sonu |
| Kısıt gevşetme kararı metriğe dayanıyor | Sürekli |
| Pilot müşterinin ödeme niyeti | Yazılı |
