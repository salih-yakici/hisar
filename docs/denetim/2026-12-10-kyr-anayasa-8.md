# KYR adım 8 — anayasa değişikliği incelemesi (ADR-104 Ek 6), denetmen kararı (aynen)

PLAN SÜRÜMÜ: `6f64b7cd4e967b7d53423c15a495c85889870cf0` — `docs/planlar/KYR.md` (sürüm 4); incelenen commit `e4ebb308741249eeb1733eae861cab710dfd8cfb` (ADR-104 Ek 6, anayasa değişikliği incelemesi, §10)
KARAR: UYGUN
ÖZET: Ek 6, plan › Anayasa / ADR etkisi'ndeki taslakla satır satır aynı. Tek fark, madde 5(a)'daki izin adının `platform.assistants.manage` yerine `studio.assistants.manage` yazılması; bu, tasarım kaydının TESLİM NOTU 1'i ve yönetici kararı kaydıyla belgeli. Ek'te §10'un istediği dört bölüm var: karar, gerekçe, reddedilenler, geri dönüş koşulu. Anayasada, ADR-104'ün öteki maddelerinde ve eklerinde, `CLAUDE.md`'de ve `.claude` altında çelişki bulmadım. Kapıyı daraltan, muafiyet ya da yorum boşluğu açan bir ifade de yok.
BULGULAR (önem sırasıyla):
- Yok.

Taslakla birebirlik (ölçüm):
- Taslak `git show 6f64b7cd:docs/planlar/KYR.md` satır 860–930'dan alındı. Baştaki iki boşluk girintisi ve dış tırnaklar çıkarıldı. Commit'te eklenen satırlarla `diff` alındı. Çıktıda tek fark var: `29c29` `platform.assistants.manage` → `studio.assistants.manage`.
- İzin adı doğru: `backend/hisar_core/permissions.py:47` `ASSISTANTS_MANAGE = "studio.assistants.manage"`, `:37` `GUARDRAILS_FLOOR = "platform.guardrails.floor"`.
- `git grep -n "platform.assistants.manage"` aramasının sonucu boş (`docs/planlar` ve `docs/denetim` hariç). TESLİM NOTU 1'in ADR kısmı karşılandı. docs/03, docs/05 ve ön yüz kısmı teslim kapısında yeniden ölçülecek.
- Plan 6f64b7cd'den beri değişmedi: `git diff 6f64b7cd HEAD -- docs/planlar/KYR.md` boş. Ek 6, Ek 5'ten (KSD2, main'e yetiştirme 0dad3a7d) sonra dosyanın sonuna eklenmiş. Numara sırası doğru.
- Commit yalnızca `docs/adr/README.md` (+72) ve yönetici kararı kaydını (+7) değiştiriyor. `python3 .github/scripts/tl_approval.py e4ebb308^ e4ebb308` sonucu "1 commit denetlendi, 0 sorunlu", çıkış kodu 0. Ajan dışı yol olduğu için `Denetim:` satırı istenmez (§10). `TL onayı:` satırı var.

Çelişki ve kapı atlatma:
- ADR-104 madde 4'te tabanın "kapatılamaz" olduğu yazıyor. Madde 5'in daralttığı yer burası. Daralma adıyla anılıyor, TL sözüyle yazılmış ve tek istisnayla sınırlı: kurum anahtarı ve `platform.guardrails.floor`. "Profil ve asistan seçimi tabanı yine gevşetemez; madde 4'ün geri kalanı aynen geçerlidir" cümlesi madde 4'ün geri kalanını koruyor. Madde 4'ün metni değişmemiş; Ek 4 ve Ek 5 emsali de böyle.
- Anayasa §7 madde 13'te dış modelde zorunlu maskeleme "kurumun isteğe bağlı koruma kuralından bağımsız" diye yazıyor. Ek 6 madde 5 kurum anahtarının bunu kapsamadığını açıkça söylüyor ve ADR-104 › §7.13(d) notuna bağlıyor; çelişki yok.
- ADR-104 madde 7'de saklama maskesi (`TenantMasking`) süreç içinde çalışıyor. Madde 5 bunun anahtardan etkilenmediğini yazıyor; tutarlı. Madde 9'daki takımsız çağrı kuralı ve madde 6 / 8'deki yargıç anahtarının korumadan çıkışı "değişmez" diye anılmış.
- Ek 4 (a) ile ilişki madde 3'te açıkça yazılmış. Yargı seçimi (`judge` / `skip`) değişmiyor; bellek yalnızca verilmiş kararı tutuyor ve ıska güvenli yönde. Ek 4'ün reddettiği "neyin yargılanacağını metin özetiyle seçmek" yeniden açılmıyor.
- Anayasa §7 madde 7 ve §4.3.6 (içerik loglanmaz): madde 4, LiteLLM loguna düşen metnin kurumun yapılandırma metni (ret cümlesi) olduğunu ve kullanıcı içeriği olmadığını yazıyor. Bu durum için geri dönüş koşulu da tanımlı. Madde 2'ye göre yönlendirme koruyucusunun gördüğü sistem iletisi loglanmıyor.
- `git grep -n "kapatılamaz taban\|protection_off\|guard_enabled" -- docs/ANAYASA.md CLAUDE.md .claude` boş. Anayasada ve rol dosyalarında güncellenmesi gereken metin yok. Alan belgeleri (docs/03, docs/05) plan adımlarında güncelleniyor; bu ADR'nin işi değil.
- Süreç kapısı (§10, §11, §1.1) yok, muafiyet yok, taban ya da kural kapsamı değişikliği yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-12-10-kyr-tasarim-3.md`): TESLİM NOTU 1, ADR kısmı → karşılandı (kanıt yukarıda). Kalan kısımlar (docs/03, docs/05, ön yüz metinleri, `git grep` boş) teslim kapısında doğrulanacak.
TESLİM NOTLARI: yok. Tasarım kaydı 3'teki TESLİM NOTU 1 geçerliliğini koruyor.
ÖNERİLER (karar etkilemez):
- Ek 6'nın başlığında Ek 4 ve Ek 5'teki gibi plan SHA'sı ve tasarım kaydı yok (`sürüm 4 @ 6f64b7cd`, `docs/denetim/2026-12-10-kyr-tasarim-3.md`). Taslak aynen işlendiği için değiştirilmedi. Sonraki bir ekte bu bilgi bir atıf satırıyla tamamlanabilir.
- Madde 5'teki "§7.13 madde 13" ifadesi gereksiz tekrar içeriyor: anayasa ve ADR-104 bu maddeyi "§7.13" ya da "§7 madde 13" diye anıyor. Anlam belirsiz değil.

Koşulan testler: koşulmadı (belge incelemesi). Ölçülenler: `git show e4ebb308`, taslak ile eklenen metin arasında `diff`, `git diff 6f64b7cd HEAD -- docs/planlar/KYR.md`, `backend/hisar_core/permissions.py`, ADR-104 gövdesi ve Ek 1–5, ANAYASA §4.3 ve §7 madde 7 / 13, yukarıdaki `git grep` aramaları, `tl_approval.py` (çıkış 0).
Doğrulanamayan risk: yok.
