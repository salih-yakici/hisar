# Plan: UY — Modelin bilgi uydurması (TL onayı bekliyor)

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
