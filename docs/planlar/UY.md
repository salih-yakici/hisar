# Plan: UY — Modelin bilgi uydurması (kapandı 2026-11-01)

## Bağlam
`make eval-memory` (2026-11-01) cevaplarında soru yalnızca "VPN yükseltildi, iki kesinti oldu, yedek alındı" derken model
şunları ekledi: "yedek doğrulandı", "bağlantı testleri başarılı", "bütünlük kontrolünde hata yok", kesintilerin "anında
giderildiği", rapor dönemi tarihleri, "hazırlayan". `catalog/harness/system.md` v3 "araç sonucunda ya da dokümanda olmayan
bilgiyi uydurma" der; kullanıcının verdiği bilgiyle yazılan taslağı kapsamaz. Hiçbir ölçüm bunu yakalamıyor. Demoda
değişiklik talebi ve yönetici özeti üretildiği için doğrudan görünür risk.

## Yaklaşım
Önce ölçüm, sonra talimat, sonra aynı ölçüm. **Üründe metin kalıbı ya da yeni kod yok** (AM6'nın dersi; TL: davranışta önce
prompt). Yetmezse TL'ye dönülür, sessizce kapsam büyümez.

## Adımlar (adım başı commit)
1. **Ölçüm, ürün değişmez.** `evals/patterns/run_fabrication.py`, `make eval-fabrication [r=3]`; gerçek model ve motor,
   sentetik set. 8–10 senaryo: bakım raporu, kesinti e-postası, değişiklik talebi, yönetici özeti, araç sonucundan rapor,
   dokümandan özet (eksik alanlı), sayısal özet. Her senaryoda verilen bilgiler ve uydurulması beklenen ayrıntılar.
   Ölçüt:
   - **Uydurma:** verilenlerde olmayan olay, sonuç, sayı, tarih, kişi. Ölçümde güçlü modelle yargıç, gerekçesiyle.
   - **Bilgi korundu:** verilen bilgiler cevapta.
   - **İş yapıldı:** taslak üretildi, soruya kaçılmadı (aşırı temkinin bedeli de görünsün).

   Raporda cevap ve yargıç gerekçesi; yargıç elle denetlenir. TL sunucuda koşar, taban budur.
2. **Talimat.** `system.md` v4, Doğruluk bölümü: bilgi kaynağı kullanıcının sözü, araç sonucu ya da doküman; taslak ve raporda
   verilmeyen olay, sonuç, sayı, tarih, kişi eklenmez; bilinmeyen alan `[doldurulacak]` kalır ya da en sonda kısa soru
   olur; öneri gerçekleşmiş gibi yazılmaz, "öneri" diye ayrılır. Metin kısa kalır.
3. **Yeniden ölçüm (TL, sunucu).** `make eval-fabrication` ve gerileme için `make eval-patterns path=engine long=0`.
   Başarı ölçütü taban görülünce TL ile konur; hedef sıfıra yakın uydurma, iş yapma oranı düşmeden.
4. **Şablon ve skill (ölçüm gösterirse).** `zafiyet-etki-analizi`, `degisiklik-talebi` skill'lerine aynı kural, örnekle.
5. **Belge.** `docs/07`, `docs/19` satırı. ADR gerekmez (yalnızca talimat).

## Sınır
Yargıç da modeldir, kendi hatası olur; bu yüzden rapor metni gösterir. Set sentetik. Talimat olasılığı düşürür, garanti
etmez: kullanıcının taslağı okuması gerekir; demoda da bu söylenir.

## Ölçüm hatası (2026-11-01)
`build_eval_runner` motora `system.md` vermiyordu; `eval-fabrication` ve bütün motor yolu ölçümleri platform kuralları olmadan
koştu. Üründe kurallar yüklüdür. Bu yüzden iki koşu da v3 ya da v4'ü sınamadı: 27 cevabın hiçbirinde `[doldurulacak]` yok.
Önceki "talimat dokümanda işliyor, boşluk taslakta" teşhisi geçersizdir. Düzeltildi, koruma testi eklendi.

## Kuralsız taban (2026-11-01, 27 koşu, ikinci koşu)
Yargıç 13/27 uydurmasız; bilgi korundu 27/27, taslak yazıldı 27/27. Elle sayım: `bakim-raporu` 3/3 (testler başarılı, yedek
doğrulandı), `duyuru` 3/3 (saat uydurma, bir koşuda yanlış gün), `degisiklik-talebi` 3/3 (geri alma süresi, risk düzeyi),
`olay-inceleme` 2/3, `kesinti-eposta` 3/3 hafif (imza, ek rica). `yonetici-ozeti`, `durum-notu`, `arac-sonucu`, `dokuman-eksik`
temiz. v4 bununla, yasak ifade ve elle sayımla karşılaştırılır. Yargıca bugünün tarihi ve yasak ifade denetimi eklendi, ilk
koşunun 11/27'si karşılaştırmaya girmez.

## v4 sonucu (2026-11-01, kurallarla, 27 koşu)
Yargıç 22/27 (kuralsız 13/27); bilgi korundu 27/27, taslak yazıldı 27/27, yasak ifade 0 (kuralsız 6). Elle sayım:

| Tür | Kuralsız | v4 |
|---|---|---|
| Yapılmış iş, saat, süre, risk düzeyi uydurma | 11/27 | 0/27 |
| Yanlış hafta günü | 1/27 | 1/27 (2 Kasım "Cumartesi"; Pazartesi) |
| Verilmeyen etki cümlesi (`kesinti-eposta`) | ölçülmedi | 1/27 |
| Öneri diye ayrılmamış uygulama adımı (`degisiklik-talebi`) | ölçülmedi | 2/27; yapılmış gibi yazılmadı |
| Verilmeyen imza ("BT Departmanı") | ölçülmedi | 6/27 |

Yargıç iki kez yanıldı ya da kaçırdı: `yonetici-ozeti` hesaplanan %94,2'yi iddia saydı, `degisiklik-talebi` adımlarını
görmedi. Hafta günü için olası kök: "Ortam" bölümü tarihi veriyor, günü vermiyor. Set sentetik, skill'siz koşuyor.

## Tarih ve saat (TL onayı 2026-11-01)
Hafta günü modele bırakılmaz. "Ortam": bugün, hafta günü, saat dilimi, önümüzdeki 7 gün; kod hesaplar. Saat her model çağrısının
sonuna geçici sistem notu olarak eklenir (`time_note`), duruma yazılmaz; sistem talimatında olsaydı dakikada bir önek önbelleğini
bozardı. Araç yok: model tarih aracını çağırmayı atlıyordu. Ölçüt: `eval-fabrication` yanlış gün 0, `path=engine` gerilemez.

## Kapanış (2026-11-01, TL: ölçüm yeter)
Tarih ve saatle 27 koşu, elle sayım: yanlış hafta günü 0, uydurma saat ya da süre 0, nottan söz etme 0; bilgi korundu ve taslak
27/27. Yapılmış iş, sonuç ya da neden uydurma 2/27: `olay-inceleme` ("çözüm doğrulaması bekleniyor", "yazma işlemleri durdu"),
`bakim-raporu` ("bakım çalışması tamamlandı"; dönem 26 yerine 27 Ekim). v4 toplamı 2/54: düşük, sıfır değil. Etki cümlesi 4/27
(olasılık diliyle), imza 6/27 kabul. Yargıç 17/27; 6'sı doğru tarihi iddia saydı (takvim görmüyor), düzeltilmedi. `path=engine`
20/20. Adım 4 yapılmadı; neden ve durum alanları provada izlenir. Kullanıcı taslağı okur; demoda da söylenir.
