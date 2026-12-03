PLAN SÜRÜMÜ: `dd28f04007b55390a2c5a82cf81c9228b86f2596` — `docs/planlar/SS.md` (sürüm 1) + `docs/planlar/SS-anayasa.md` (taslak sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Kapılar yerinde kalıyor. Tasarım kapısı, hat sonu reviewer, tam koşu, teslim, TL onaylı commit/push, `tl_approval.py` (`:30` regex aynı), veto, sahiplik ve yama yasağı değişmiyor. Ancak yeni (C) listesi ve yasaklar, ADR-098 ek 5 (c)'deki dört kalemi düşürüyor. Davranış değişikliğinde çağıran tüketiciyi ne plan ne uygulama araması kapsıyor. §9, §13 ve teslim kapısındaki "kapsam planla aynı" cümleleri yeni (A) / (B) yoluyla çelişiyor. Dördü de kısa metin eklemesiyle kapanır (taslak sürüm 2).

BULGULAR (önem sırasıyla):

1. [ANAYASA §12 › anayasa incelemesi madde 1 (kapı daralması); ADR-098 ek 5 madde 1 (c)] SS-anayasa.md:57–68 (ADR-102 madde 2 (C) ve yasaklar), :182–183 (ANAYASA 3b), :394–402 (team-workflow 6b) — eski (c) listesindeki dört kalem yeni metinden düşmüş, yerine bir şey konmamış:
   - (i) "Kullanıcıya görünen davranış" yalnızca 3b'de kalmış; ADR (C) ve team-workflow (C) listelerinde yok. (B) ise yalnızca "kullanıcıya görünen metin"i kapsıyor.
   - (ii) "Test planı (daraltma da)" düşmüş. (A) "test beklentisi" değişikliğine izin veriyor, ama yasak listesinde yalnızca "test silme ya da atlatma" var. Beklentiyi zayıflatmak (assert kaldırma ya da gevşetme, skip / xfail, toleransı genişletme) ve planlanan testin seviyesini düşürmek açıkça kapalı değil. Kod kontrolünün en kolay delineceği yer burası (§1.1 belirti bastırma).
   - (iii) "Veto alanı (`security`, `ai-quality`)" artık yalnızca "onay commit başına kalır" diye geçiyor. Eval betiği (A)'da, "ölçüm yönteminin ayrıntısı" (B)'de; ama eşik ya da set değişikliğinin (C)'de olduğu yazılmamış. BG'deki özet ölçüm yöntemi (Ş15) kabul ölçütünün tabanını belirliyordu.
   - (iv) "Planın sabitlediği ad ve yol" düşmüş. Bu, (A)'daki "plan metniyle gerçekleşen arasındaki davranışsız fark" kalemiyle çakışıyor.

   "Belirsizse (C)" kuralı bunları yalnızca yoruma bağlı kapatıyor. Kapalı listenin amacı açık yazımdır.
   Düzeltme: üç listeye de aynı kalemleri ekle: kullanıcıya görünen davranış (metin (B)'dir), veto alanında eşik / set / ölçüm tabanı, planın sabitlediği ad ve yol. Yasak listesine "test beklentisini zayıflatmak ya da planlanan testi daraltmak (seviye, kapsam)" ekle. (B)'deki "ölçüm yönteminin ayrıntısı"nı "kabul ölçütünü ve veto alanındaki eşiği / seti değiştirmeyen ölçüm ayrıntısı" diye daralt.

2. [ANAYASA §10 › Etki haritası; ADR-101 madde 1] SS-anayasa.md:79–80 (ADR madde 4), :275–278 (ANAYASA 3f), :348–350 (team-workflow 6a), :417 (6c) — davranış değişikliğinde planda yalnızca sözleşme / dış yüzey / şema / veri / başka modül tüketicileri yazılıyor. Uygulamadaki zorunlu `git grep` ise yalnızca "test, eval, belge" tüketicilerini arıyor.
   - Kanıt: (A) listesi (:43–44) "içe aktarma, çağıran" diyor, ama hiçbir metin bu tüketicilerin uygulamada aranmasını zorunlu kılmıyor.
   - Etki: aynı modül ya da aynı süreç içinde değişen davranışa yaslanan çağıran kod hiçbir aşamada aranmıyor. Yalnızca testi varsa kırılır. Kod kontrolü burada açılıyor.
   - Düzeltme: dört yerde de zorunlu uygulama aramasını "çağıran / içe aktaran, test, eval ve belge tüketicileri" diye yaz.

3. [ANAYASA §10 › Etki haritası (eksik tüketici); §9; §13] Taslak üç cümleyi saymamış. Üçü de yeni (A) / (B) yoluyla çelişiyor:
   - `docs/ANAYASA.md:663` (§9 tablosu): "etki haritasındaki (§10) her tüketicinin testleri". Uygulamada bulunan tüketicinin testleri koşu setine girmiyor.
   - `docs/ANAYASA.md:867–870` (§13): "kapsam planla aynı (§10)" ve "etki haritasındaki (§10) her tüketici güncel".
   - `.claude/agents/auditor.md` teslim kapısı madde 1: "Kapsam, UYGUN kararı verilen plan sürümüyle aynı mı?"

   Bu metinlerle teslim kapısı, (A) / (B) commit'lerini kapsam fazlası saymak zorunda kalır.
   Kanıt: `git grep -n -i "etki haritas\|kapsam planla" 561cfe74 -- docs/ANAYASA.md .claude`. Taslakta bu satırlar için eski / yeni metin yok.
   Düzeltme: üçüne "ve kayıtlı uygulama kararları / (B) TL kararı kayıtları / `Tüketici:` satırları" ekle. SS.md › Etki haritası tablosuna da bu satırları yaz.

4. [ANAYASA §10 › ŞARTLI UYGUN; ADR-102 madde 3 sınırı] SS-anayasa.md:70–72, :217–220, :582–584 — "UYGUN, teslim notlu" ile "ŞARTLI UYGUN" arasındaki sınır iki yerde yoruma açık:
   - "plan içi tutarsızlık"
   - "planın yeniden okunmasını gerektirmeyen"

   Tutarsızlık hangi davranışın yazılacağını belirliyorsa uygulayan ajan bir seçim yapar. Bu, denetmen kararını yorumlamak demektir; (A) / (B) / (C)'nin hepsinde yasak.
   Düzeltme: ölçütü şöyle yaz: "notun karşılanması tek yol bırakır; planın davranış, kabul ölçütü, test seviyesi ya da etki haritasının zorunlu tür cümlesini değiştirmez; değiştiriyorsa (C) → ŞARTLI UYGUN".
   Ayrıca ADR-102 › Geri dönüş'te madde 3 için koşul yok. Şu koşulu ekle: teslimde karşılanmamış ya da (C) türünde çıkan bir not varsa o not türü teslim notundan çıkar.

Eski metin denetimi (soru 3): taslaktaki 27 "Eski" bloğunu HEAD 561cfe74'teki hedef dosyalarla karşılaştırdım:
- 24'ü harfiyen alt dizge olarak duruyor.
- 3'ü satır ortasında bitiyor: 3f ilk cümle (`ANAYASA.md:725–727`, "ölçümle yazar:" sonrası " arama komutu …" aynı satırda), 8a (`auditor.md:77–78`) ve 8c (`auditor.md:133–134`). Metin doğru ama kesitli; öneri 1'e bakın.
- 7a'nın eski bloğu yalnızca satır numarasıyla verilmiş (`planner.md:54–67`). Çit `text`; `test_agent_docs.py:46` COMMAND_LANGS ile denetim dışı.
- Yeni metinlerde `<` içermeyen yeni ters tırnaklı yol yok, yani `test_agent_docs` riski yok.

"ŞARTLI UYGUN kod izni değildir" geçen yerlerin hepsi korunuyor (CLAUDE.md:31, frontend-engineer.md:27, team-workflow:83, auditor.md:154, tl_approval.py:90). BG sayımı doğrulandı: `git rev-list d11c0db4..561cfe74` 33 commit, 6'sı plan / kayıt dışı.

Yürürlük ve ölçüm (soru 4): tanımlı. Yürürlük, A1'den sonra TL onayı alan plan sürümleri için başlıyor. Ölçüm üç planda yapılacak ve metrikleri yazılı. (A) ve madde 4 için geri dönüş var; madde 3 için yok (bulgu 4).

Şartların durumu (önceki kayıt varsa): ilk tur, yok.

ÖNERİLER (karar etkilemez):
- Satır ortasında biten üç eski blok (3f, 8a, 8c) için "satırın kalanı korunur, yeniden satır kırılır" notu düşülsün; A1 "harfiyen" uygulanırken belirsizlik kalmasın.
- 7b'nin yeni metninde satır kırılımı bozuk (":480 başka sahipli tüketici ayrı" ve sonraki satır yeniden akıtılmalı).
- "Başka modül" tüketicisini "başka modül ya da süreç (`apps/`), başka sahipli tüketici" diye netleştirin.
- `ANAYASA.md:849`'daki "eksiksiz yazılması" ifadesi "ADR-102 madde 4 eşiğine göre eksiksiz" olarak güncellensin.
- `docs/adr/README.md:5076` (ADR-101 gövdesi: "Yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a)") da madde 1 işaretinin kapsamında anılsın.
- (B) yolunda tasarım kapısı yok; teslimde denetlenecek bu kayıtların iş sonu tablosuna ayrı sütun olarak girmesi izlenebilirliği artırır.

İlgili dosyalar:
- /Users/salihyakici/Documents/hisar/docs/planlar/SS.md
- /Users/salihyakici/Documents/hisar/docs/planlar/SS-anayasa.md
- /Users/salihyakici/Documents/hisar/docs/ANAYASA.md (:663, :697–740, :849, :856, :867–870)
- /Users/salihyakici/Documents/hisar/.claude/agents/auditor.md (teslim kapısı madde 1, 10, 12)
- /Users/salihyakici/Documents/hisar/docs/adr/README.md (:4907–4925 ADR-098 ek 5, :5076)
- /Users/salihyakici/Documents/hisar/.github/scripts/tl_approval.py (:30, değişmiyor)
