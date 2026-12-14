# Denetim — VS: ADR-035 eki incelemesi

Tarih: 2026-12-07 · Denetmen: auditor · Commit: e041029a · Plan: docs/planlar/VS.md @ 765d4fb3f7ebf431e3ff89072203100b308b94bf

PLAN SÜRÜMÜ: `765d4fb3f7ebf431e3ff89072203100b308b94bf` — `docs/planlar/VS.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Bu bir anayasa / ADR değişikliği incelemesi. Konu, commit `e041029ae712f3944414a427c5d1bd2b1053decf` ile ADR-035'e eklenen "Ek (VS, 2026-12-07)". Ek metni, planın "Anayasa / ADR etkisi" bölümündeki taslakla (VS.md @ 765d4fb3, satır 318–321) sözcüğü sözcüğüne aynı. Yalnızca iki fark var: başlık "ADR-035 eki" yerine ADR-035 bölümünün içinde "Ek" diye yazılmış, sonuna da plan ve kayıt yolunu veren cümle eklenmiş. Engelleyici bulgu yok.
BULGULAR (önem sırasıyla):
Engelleyici bulgu yok. Kendim yaptığım kontroller:
- §12, ADR değişmezliği: `git show e041029a -- docs/adr` çıktısında yalnızca `docs/adr/README.md` var, 5 satır eklenmiş ve 0 satır silinmiş. Ek, ADR-035 bölümünün sonunda, `## ADR-036` başlığından önce duruyor (satır 1427). ADR-035'in var olan metnine dokunulmamış.
- Taslakla aynılık: dört cümlenin hepsi aynı. "hisar-models", "Q4 uzak kodu, GD TN3", "ESTABLISHED", "cap_drop: [ALL]", "no-new-privileges", "dns: 127.0.0.1" ve "internal: true … seçilmedi" taslaktaki gibi geçiyor. Eklenen son cümle ("Plan `docs/planlar/VS.md`, kayıt `docs/denetim/2026-12-07-vs-tasarim.md`.") yalnızca kaynak gösteriyor. Kapsamı, muafiyeti ya da kapıyı değiştirmiyor; yoruma açık bir ifade de eklemiyor.
- Kapsam: `git diff 765d4fb3 e041029a --stat` çıktısında ADR ekinden başka yalnızca iki kayıt dosyası var (`docs/denetim/2026-12-07-vs-tasarim.md`, `docs/denetim/2026-12-07-tl-karar-vs-uretilen-compose.md`). Plan dosyası değişmemiş, kod yok.
- Tasarım kaydının 2. teslim notu (ek, adım 2'den önce, TL onay satırıyla ve anayasa değişikliği incelemesiyle commit'lenmeli): iletide `TL onayı: 2026-12-07 — "Onaylıyorum (Önerilen)"` satırı var. Adım 2'ye ait bir commit henüz yok, çünkü e041029a plan SHA'sından sonraki ilk içerik commit'i. `python3 .github/scripts/tl_approval.py e041029a^ e041029a` → çıkış 0 ("1 commit denetlendi, 0 sorunlu"). Bu inceleme notun inceleme kısmını karşılıyor. Notun tamamı, adım 2 commit'inin bu commit'in ardılı olmasıyla teslim kapısında kapanır.
- Çelişki (§10 Kapsam madde 2): ek, ADR-035'in madde 6'sını ("kurallar yalnızca dış arayüze uygulanır") daraltmıyor, genişletiyor. Var olan kuralı düşürmüyor. Anayasa metninde bir değişiklik yok, plan da bunu söylüyor ("Anayasa: yok").
- Yetenek iddiaları (loopback çözücünün host ad alanından iletilmesi, `internal: true` ayarının yayımlanan portu kapatması): tasarım kapısında birincil kaynakla doğrulanmıştı (Docker 26.0 sürüm notları, GHSA-mq39-4gv4-mvpx). Ek bu iddialara yeni bir şey katmıyor.
Şartların durumu (önceki kayıt varsa): tasarım kaydı UYGUN, şart yok. 2. teslim not bu commit'le karşılanıyor; adım 2'nin bu commit'ten sonra gelmesi teslimde doğrulanacak.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok (tasarım kaydının 1, 3, 4 ve 5. teslim notları açık; teslim kapısında doğrulanacak).
ÖNERİLER (karar etkilemez): yok.

Dosya: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-vs/docs/adr/README.md (satır 1427–1430)
