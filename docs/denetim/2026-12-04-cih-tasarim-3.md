PLAN SÜRÜMÜ: `09dd385a6d3fffe2ec4dd26891adaa03ff0f0cf9` — `docs/planlar/CIH.md` (sürüm 3)
KARAR: UYGUN
ÖZET: 2. turdaki tek bulgu karşılandı. `backend/tests/test_ci_parts.py` artık belge testi listesinde: ADR-103 madde 3'te, Tasarım bölümündeki `DOCS_TESTS` anlatımında ve adım 1'deki eşitlik testi anlatımında. Sürüm 2 ile sürüm 3 arasındaki fark yalnızca bu satırlar, durum ve sürüm satırları ve şart tablosundaki bir satır. Yeni bir sorun açılmadı.
BULGULAR (önem sırasıyla):
Yok.
Şartların durumu (önceki kayıt `docs/denetim/2026-12-04-cih-tasarim-2.md`): Bulgu 1 (eşitlik testi belge PR'ında koşmuyordu) karşılandı. Kanıt: `git diff 0eafd54c 09dd385a -- docs/planlar/CIH.md`. ADR-103 madde 3'teki "Belge testleri" listesine `backend/tests/test_ci_parts.py` eklendi. Tasarım bölümünde "`DOCS_TESTS` `test_ci_parts.py`'yi de içerir" cümlesi var. Adım 1'deki eşitlik testi hâlâ bu listeyi ADR metniyle karşılaştırıyor. Sonuç: ADR-103 listesini değiştiren bir belge PR'ında `docs` işi eşitlik testini koşar. Sürüm 1 ve 2'nin şartları ile "CI sonucu" (`result`) işi değişmedi; önceki ölçümler geçerli.
TESLİM NOTLARI: yok
ÖNERİLER (karar etkilemez):
- Durum satırında "denetmen tasarım kapısı (2. tur) bekliyor" ifadesi eskimiş kaldı. Bu karar `09dd385a` sürümüne bağlı olduğu için planı şimdi düzeltmek kararı düşürür. Bir sonraki plan sürümüne kadar dokunulmamalı.
