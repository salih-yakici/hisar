PLAN SÜRÜMÜ: `deb3540622d74c64b513b57e8036f69d884d85d4` — `docs/planlar/CIH.md` (sürüm 5)
KARAR: UYGUN
ÖZET: 4. turun tek şartı karşılandı. Sürüm 4 ile sürüm 5 arasındaki plan farkı iki şey: A1 madde 3 satırında `.claude` artık ters tırnaksız, bir de durum satırı güncellendi. A1 metni eşitlik testinin ayrıştırıcısından geçince ADR-103 listesi `DOCS_TESTS` ile birebir aynı çıkıyor. Yeni bir sorun yok.
BULGULAR (önem sırasıyla):
Yok.
Şartların durumu (önceki kayıt `docs/denetim/2026-12-04-cih-tasarim-4.md`): Şart 1 (A1 metnindeki ters tırnaklı `.claude` eşitlik testini kırıyordu) karşılandı.
- Doğrulama yöntemi: `git show deb35406:docs/planlar/CIH.md` çıktısından A1 madde 3 satırını aldım. Bu satırı `backend/tests/test_ci_parts.py::_adr103_lists`'teki iki ifadeyle ayrıştırdım: `^ +- (Belge[^:]*): (.*?)(?=^ +- |^\s*$)` ve ``re.findall(r"`([^`]+)`", body)``.
- Sonuç: "Belge testleri" listesi `[test_agent_docs.py, test_modules.py, test_update_plan.py, test_tl_approval_check.py, test_ci_parts.py, test_english_code.py]` çıkıyor (hepsi `backend/tests/` altında). Bu, adım 4'ün tarif ettiği `DOCS_TESTS` ile aynı: mevcut beş öğe ve sonuna ADR-103 madde 3 sırasıyla eklenen `test_english_code.py`. Eşitlik `True`.
- Ek 1 paragrafı `- Belge…` biçiminde bir madde değil, ayrıştırıcı onu okumuyor.
- Sürüm 4'teki öteki ölçümler değişmedi; liste tam: belge okuyan testler, matrix = PARTS testi ve `scope` hata yolu testi.
TESLİM NOTLARI: yok
ÖNERİLER (karar etkilemez): yok
