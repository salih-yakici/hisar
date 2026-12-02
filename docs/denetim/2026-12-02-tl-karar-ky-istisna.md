# TL kararı — KY A1t: test_eval_patterns.py A1 ile aynı commit'te

Tarih: 2026-12-02

Bağlam: A1 uygulayıcısı (agent-engineer) etki haritasında olmayan bir tüketici buldu ve durdu (ADR-101):
`backend/tests/test_eval_patterns.py:208` `assert "sub_task" in root and "bench__jira_create_issue" not in root` eski
davranışı (kökte yazma aracı yok) sabitliyor. A1 ile A1t birbirine bağlı: biri olmadan öteki kırmızı. Dosya
test-engineer'ın (backend/tests kökü); aynı commit ancak TL'nin tek seferlik sahiplik istisnasıyla (ADR-098 ek 5
madde 4). Plan sürüm 3 A1t adımını yazdı.

TL'ye soru: "Ana değişiklik (A1) ile eski davranışı sabitleyen test satırı (test_eval_patterns.py:208) birbirine
bağlı: biri olmadan öteki kırmızı. Test dosyası test-engineer'ın; ikisinin aynı commit'e girmesi için senin tek
seferlik sahiplik istisnan gerekiyor. Ne yapalım?" (seçenekler: "İstisna ver, tek commit (Önerilen)", "İstisna yok,
üç adım").

TL'nin sözü (aynen): "İstisna ver, tek commit (Önerilen)".

Karar: A1t (test-engineer yazar: satır 208 → `assert {"sub_task", "bench__jira_create_issue"} <= root`) A1 commit'ine
girer; commit'e `TL istisnası:` satırı bu kayıtla eklenir. İstisna yalnızca sahiplik içindir; kapsam plan sürüm 3'te.
