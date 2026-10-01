---
name: degerlendirme-seti
description: RAG veya asistan kalitesini ölçerken, değerlendirme seti yazarken, parçalama/model/prompt değişikliğinin etkisini doğrularken kullan.
---

# Değerlendirme seti

## Kural

Parçalama stratejisi, gömme modeli, prompt veya LLM sürümü değiştiğinde set
yeniden koşulur. **Set koşulmadan "iyileştirdim" denmez.**

## Set yapısı

```yaml
- id: sozlesme-001
  question: Fesih ihbar süresi kaç gün?
  expected_chunks: ["<chunk_uuid>"]       # doğru parça(lar)
  expected_answer_contains: ["90 gün"]
  must_not_contain: ["30 gün", "60 gün"]
  source_required: true
```

`must_not_contain` alanı uydurma tespiti için. Model yakın ama yanlış bir sayı
söylüyorsa bu yakalar.

## Boyut

| Kapsam | Soru sayısı |
|---|---|
| Koleksiyon tipi (sözleşme, İK, hukuk) | 30-50 |
| Katalog şablonu | en az 40 |
| MVP pilotu | 80 |

Soruları alan uzmanı doğrular. Doğru cevabı mühendis belirleyemez — "hangi parça
doğru" sorusunun cevabı domain bilgisidir.

## Metrikler

| Metrik | Hesap | Hedef |
|---|---|---|
| Recall@8 | Doğru parça ilk 8'de mi | > %90 |
| MRR | 1 / doğru parçanın sırası | > 0.7 |
| Kaynaksız iddia | `source_required` olup kaynak vermeyen oran | < %5 |
| Yasaklı içerik | `must_not_contain` ihlali | 0 |

Hedefler başlangıç değeri; kendi verinle kalibre et.

## Koşturma

```bash
uv run python -m scripts.evaluate --set sozlesme --collection <uuid>
```

Çıktı: metrik tablosu + başarısız soruların listesi. Başarısız soruları incele,
genelde parçalama hatası çıkar, model hatası değil.

## CI entegrasyonu

RAG servisinde değişiklik varsa PR'da set koşulur. Recall@8 bir önceki
çalıştırmaya göre %3'ten fazla düştüyse PR engellenir.

## Katalog şablonu yayınlama şartı

Değerlendirme seti olmayan şablon yayınlanmaz. Sebep: model sürümü
güncellendiğinde onlarca müşteride sessizce bozulur ve haberin olmaz.
Set, sürüm geçişlerinde tek erken uyarı mekanizmasıdır.

## LLM-as-judge

Faz 3'te eklenir. Judge'ın insan yargısıyla örtüşme oranı ölçülmeden
kullanılmaz — aksi halde judge'ın kendi yanlılığını ölçersin.

Kalibrasyon: 50 örnekte insan ve judge değerlendirmesi karşılaştırılır,
örtüşme < %85 ise judge promptu düzeltilir.
