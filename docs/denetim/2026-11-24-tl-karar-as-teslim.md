# TL kararı — AS teslim kapısı UYGUN DEĞİL (2026-11-24)

Kaynak: `docs/denetim/2026-11-24-as-teslim.md` (bulgu 1: `backend/tests/test_agent_docs.py` kendi ihlalli örnek
dizelerini kırık skill atfı sayıyor; dosya izlenince tam takım kırmızı). TL, yöneticinin soru kartında seçti:
"Plan kapsamında düzelt (Önerilen)" — test-engineer örnek dizeleri parçalı kurar (plan değişmez), tam takım yeşil
koşulur, reviewer test dosyasını inceler, teslim kapısı yeniden yapılır (`-2`).
