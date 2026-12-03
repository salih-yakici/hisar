TL kararı (2026-12-03): "Yeter bu kadar, bunlar modelle ilgili de olabilir. Tamamlayalım bu partı çok uzadı"

Kapsam: YI hat sonu incelemesinin (docs/denetim/2026-12-03-yi-inceleme-hat.md) bulguları plan sürüm 4 açılmadan ertelendi; sunucu ölçümünde izlenir.

İleride:
- (ORTA) `claims_write` sözcük penceresi "ve" bağlacını aşıyor; yazma yolu açık asistanda okuma cevabı yanlış alarm verebilir (ör. "İzin taleplerini inceledim ve listeyi gönderdim."). `make eval-harness` ve `make eval-patterns` raporlarında yanlış alarm (AM6 ölçütü 0) özellikle bu tür için okunur.
- (ORTA) Kalıp "ekledim", e-posta / ileti nesnesi, birinci çoğul ("açtık") ve iyeliksiz edilgen ("İzin talebi oluşturuldu") iddialarını yakalamıyor; `facts_not` da aynı ölçüde dar.
- (DÜŞÜK) K6 testleri `harness.executed_write`'ı sarıyor ve test_subtask'ın özel yardımcısını içe aktarıyor; işaret checkpoint'ten okunmalı.
- (DÜŞÜK) Onay tablosundan "Onayınla PROJ-12 kartı oluşturuldu." olumsuz satırı (write_path=True) çıktı.
- (Risk) Alt asistan devamında `child = AgentResult(answer="")` ile ilk otomatik yazmanın işareti kaybolabilir.
- (Risk) Bütün yazma araçları yedekte (`r.spare`) ya da yalnızca `search_tools` ile açılıyorsa yazma yolu sayılmaz (docs/19'da belgeli).
- Görsel doğrulama: `fabricated_write` etiketinin değerlendirme ekranında ekran görüntüsü, yerelde tetiklenen koşu olunca.
