# TL kararları — SA planı sürüm 1

Tarih: 2026-11-28

1. Plan onayı. Soru: "SA planı (docs/planlar/SA.md, sürüm 1) hazır. Sıra: 1) alt koşu zaman aşımında kullanım/iz kaybı
   düzeltmesi, 2) alt asistan + alt görev için ortak paralellik yuvası (delegate_parallel_max gerçekten koşu başına
   toplam), 3) ai-quality ölçüm seti (yönlendirme, bağlam, birleştirme, hata, yazma + alt görev uzun iş), 4) ölçüm
   betiği (--path single ile --path delegate karşılaştırması), 5) sen sunucuda güçlü modelle koşarsın. Sonuca göre
   davranış değişikliği ayrı plan. Onaylıyor musun?" (seçenekler: "Onayla (Önerilen)", "Düzeltme var").
   TL'nin sözü (aynen): "Onayla (Önerilen)".
2. K1 — kodu kim yazar. Soru: "K1: Kodu kim yazsın?" (seçenekler: "Ana oturum (Önerilen)", "Sahip ajanlar").
   TL'nin sözü (aynen): "Kodu sahip ajanlar yazmalı yazmayacaksa neden varlar ? Sen alt ajana yazdır onayları bana düşür".
   Karar: adım 1–2 agent-engineer, adım 3–4 ai-quality alt ajan olarak yazar; yönetici görev özeti verir ve commit'ler;
   alt ajanın izin istekleri TL'ye düşer. Ana oturum istisnası (GS) bu plana uygulanmaz.
3. K2–K3. Soru: "K2 ve K3: Karşılaştırma tek asistan (bütün araçlar) ile şef + uzman alt asistanlar arasında olsun;
   ölçümü yerelde değil plan sonunda sunucuda güçlü modelle sen koş. Uygun mu?" (seçenekler: "İkisi de uygun
   (Önerilen)", "Farklı istiyorum"). TL'nin sözü (aynen): "İkisi de uygun (Önerilen)".
