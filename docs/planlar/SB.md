# SB — Kod çalıştırma: uydurulmuş dosya yakalanır, bekleme yazısı doğru, playground'da dosya eki

**Durum: plan onaylandı (TL, 2026-10-16: "Onaylıyorum").** Kaynak: TL'nin denemesi (2026-10-16). Boyut: S.
Çalışma biçimi (TL, 2026-10-15): adımlar durmadan, adım başı commit, sonunda tek rapor; sapmada sorulur.

## 1. Bulgu

- `deneme-1884ab` › `sandbox` asistanı (kod çalıştırma açık, yayında): Sohbet'te veri + "Excel'e koy, büyümeyi hesapla"
  isteği tek turda, **araç çağrısı olmadan** cevaplandı; cevapta uydurma indirme bağlantısı (`cikti/büyüme_orani.xlsx`,
  sistem talimatındaki klasör adından). Aynı istek playground'da 3 turda iki `kod_calistir` çağrısıyla dosya üretti.
- İki ekran aynı ucu ve kanalı kullanıyor (`portal`, aynı yayın); fark yerel modelin (Qwen 2.5 14B) karar
  dalgalanması. Sandbox e2e'si yalnızca "kod_calistir aracıyla…" diye açıkça yönlendirilen isteği sınıyor.
- Bekleme yazısı sabit "Asistan dokümanlarda arıyor…": koleksiyonsuz, kod çalıştıran asistanda yanıltıcı.
- Playground'da dosya eklenemiyor (Sohbet'te ekleniyor).

## 2. Karar

Kararı belli olanlar: yeni bağımlılık yok; çözüm LangChain ara katman kancasında (`HisarMiddleware.awrap_model_call`,
ADR-050 deseni: boş cevapla aynı yeniden deneme + yedek model); davranış değişikliği yalnızca dosya iddiasında.

## 3. Adımlar

1. **Uydurulmuş dosya:** son cevap (araç çağrısı yok) dosya bağlantısı içeriyorsa (`](…cikti/…)` ya da dosya uzantılı
   markdown bağlantısı) ve bu koşuda başarılı bir dosya üreten adım (`kod_calistir`, `dosya_yaz`) yoksa sorun
   `fabricated_file`: ipucuyla yeniden istenir, tükenince yedek model; yine olmazsa cevap sabit, dürüst iletiyle
   değiştirilir ("Dosyayı üretemedim…"). Koşu izinde sebep (içeriksiz).
2. **Talimat:** kod ortamı açıklamasına "dosya ya da hesap istendiğinde kod_calistir'ı çağırmadan cevap verme; dosya
   üretmeden bağlantı yazma".
3. **Bekleme yazısı:** asistanın yeteneğine göre ("Asistan çalışıyor…"; koleksiyonu olanda doküman araması).
4. **Playground'da dosya eki:** Sohbet'teki ek bileşeni ve API'si; kaydedilmemiş ayarla denemede ek de taslak
   çağrısına gider (gerekiyorsa uç genişler), geçmişe yazılmaz.
5. **Test:** birim (uydurma bağlantı → yeniden deneme → dürüst ileti; başarılı kod adımından sonra bağlantı serbest),
   sandbox e2e'sine doğal dilli senaryo, `evals/harness`'e dosya isteyen sorular; e2e yalnızca dokunulan kısım.
