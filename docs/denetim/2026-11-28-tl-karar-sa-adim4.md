# TL kararları — SA adım 4: dosya boyutu ve dumanda çıkan ürün bulgusu

Tarih: 2026-11-28

1. Dosya boyutu. Soru: "SA adım 4 (ölçüm betiği) yazıldı; yerel dumanda iki yol da çalıştı, yazma kartı şefe geldi.
   Ama evals/patterns/run_eval.py 677 satır oldu (önce de 466'ydı; anayasa sınırı 400, evals için otomatik test yok).
   Ne yapalım?" (seçenekler: "Böl, plana ekle (Önerilen)", "Böyle commit'le"). TL'nin sözü (aynen): "Böl, plana ekle
   (Önerilen)". Karar: ekip yolları `evals/patterns/team_eval.py` ve `evals/team_bench.py`'ye; plan sürüm 4
   (`engine_bench.py` de 304 → 447 olduğu için aynı kural ona da uygulanır).
2. Ürün bulgusu. Soru: "Dumanda bir ürün bulgusu çıktı (ai-quality'nin tespiti): arama kipi 'always' olan, hem doküman
   koleksiyonu hem bağlı sistem aracı bulunan bir asistan, ön arama boş dönünce modeli hiç çağırmadan sabit
   'Dokümanlarda bu soruya cevap bulamadım' cevabı veriyor; bağlantı araçlarına geçilmiyor. (Ölçümde uzmanlar 'auto'
   kipine alındı.) Ne yapalım?" (seçenekler: "Ayrı iş olarak planla (Önerilen)", "SA'ya ekle", "İleride").
   TL'nin sözü (aynen): "Ayrı iş olarak planla (Önerilen)". Karar: SA bittikten sonra agent-engineer için küçük kapılı
   plan; önce testle doğrulanır.
