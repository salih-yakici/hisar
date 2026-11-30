PLAN SÜRÜMÜ: `6079ba7ed186548dab63800d51e196a4a2c833ab` — `docs/planlar/ET.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Dört kuralın hiçbiri §1, §1.1, B-kuralları, §6.1 ya da §7'nin önüne geçmiyor. Çelişki tablolarının (§4.1–4.4) "kapatıldı" satırları metinde gerçekten karşılık buluyor. Önerilen bütün yol ve atıflar mevcut. Yine de altı metin düzeltmesi gerekiyor: bir iç çelişki (sahiplik), TL'nin onayladığı iki kararın (K2'nin hafif yolu, K7'nin yürürlük kapsamı) metne geçmemesi, `git grep` yönteminin bulamadığı tüketici türleri, CLAUDE.md özetindeki öncelik sırası ve iki küçük belirsizlik.

BULGULAR (önem sırasıyla):

1. [ANAYASA §11 madde 1; ADR-098 ek 1, ek 4 madde 2 a, ek 5 madde 3 ve 5] ET.md:496 (§ 7.2 f) — İç çelişki var: sahiplik istisnaları yok sayılıyor.
   Sorun: Önerilen §10 metni "Başka sahipli tüketici iş bölümüne adım olarak girer (§11)" diyor ve istisna tanımıyor. Oysa aynı planın §4.2.12 metni (ET.md:419–421) taşıma commit'inin zorunlu sonuçları arasında "kaynağa bağlı dosyalar"ı, `.claude` yollarını ve taban taşımayı sayıyor. Bunlar kaynak sahibin commit'ine girer. `planner.md` taslağı (ET.md:579–580) de "(ya da kapalı listede bağlı dosya)" diyor. Somut örnekler: taşınan dosyanın `pyproject.toml` strict satırı, `backend/tests/baselines/*` girdisi, `.claude` yol atfı.
   Kanıt: Anayasa metni bunları "ayrı adım" yapıyor; ADR-098 ek 4 madde 2 a ve ek 5 madde 5 ise aynı commit'te istiyor.
   Düzeltme: 7.2 f'ye şu eklensin: "(kapalı listedeki kaynağa bağlı dosya — `team-workflow` › Kaynağa bağlı dosyalar —, ADR-098 ek 5 madde 5 `.claude` yolu ve TL istisnası hariç, §11)".

2. [ANAYASA §10 "Karar plan sürümüne bağlıdır"; TL kaydı `docs/denetim/2026-11-30-tl-karar-et-plan.md` K2 ve K7] ET.md:490–499 (§ 7.2 f) ve ET.md:349–353 (ADR-101 karar 1) — TL'nin onayladığı iki karar metne geçmemiş.
   Sorun (a): K2 önerisinde "Yalnızca dosya içinde kullanılan özel adlar tek arama satırıyla geçer" hafif yolu vardı (ET.md:720). Anayasa metni ise istisnasız "her ad için bütün tüketicileri" diyor. "Davranışı değişen ad" da kapsamda olduğu için hemen her hata düzeltmesi bu yükü taşır. Böylece metin, TL'nin onayladığından ağır bir kural olur ve TL'nin hız kaygısına ("iyice yavaşlamamalıyız") ters düşer.
   Sorun (b): K7'ye göre kural yalnızca A1'den sonra TL onayı alan plan sürümlerine uygulanır (ET.md:737–739). Bu cümle ne anayasa metninde ne ADR-101'de var. Etkisi: yürürlükten önce UYGUN almış bir planın teslim kapısında `auditor.md` teslim maddesi 12 (ET.md:608–611) haritasız plana uygulanır.
   Düzeltme: 7.2 f'ye ve ADR karar 1'e K2'nin hafif yolu (yalnızca tanımlandığı dosyada kullanılan ad için tek `git grep` satırı) eklensin. ADR-101'e "Yürürlük" satırı eklensin: kural A1'den sonra TL onayı alan plan sürümlerine uygulanır.

3. [ANAYASA §12 (denetmen yeniden ölçer), §10 (yürütülebilirlik)] ET.md:490–495 (§ 7.2 f), ET.md:599–601 (§ 7.4 e) — Tanımlanan arama yöntemi "bütün tüketiciler"i bulamıyor.
   Sorun: Yöntem adın, modül yolunun ve dosya yolu dizgesinin `git grep` ile aranması. Depoda bu yolla bulunamayan tüketiciler var:
   - Dizin ya da önek tarayanlar: `infra/host/affected.py` (`APP = ("backend/", …)`, `IGNORED`, `VAULT` önek listeleri; dosya başka bir öneke taşınırsa dağıtım planı değişir), `backend/tests/test_workflow_wiring.py:80–111` ve `backend/tests/test_rate_buckets.py:28` (dosya sisteminde gezip `importlib.import_module`), mimari kural yol desenleri, `pyproject` strict glob'ları.
   - Parçalarla kurulan yol: `backend/tests/test_env_secrets.py:13` (`INFRA_DIR / "openbao" / "bao_admin.py"`); "openbao/bao_admin.py" dizgesi aranırsa bulunmaz.
   - Saklanan veri: checkpoint ve DBOS satırları.
   Bu hâliyle denetmenin "eksik tüketici bulgudur" ölçütünün yöntemi tanımsız kalıyor. K3'teki "dur ve 2. adıma dön" kuralı da öngörülmeyen durmalar doğuruyor.
   Düzeltme: Dosya ya da modül taşımada arama kümesine şunlar eklensin: dosya adı (basename) araması ve kaynak ile hedef üst dizin önekinin araması (dizin tarayıcı ve önek listeleri). Metne şu cümle de girsin: "dinamik kurulan ad ve saklanan veri `git grep` ile ölçülemez; bunlar §4.2.12 kalıcı ad cümlesine ve §7.9 / ADR-096'ya göre planda yazılır." Aynı ek `auditor.md` 7.4 e'ye de işlensin.

4. [ANAYASA §1.1 madde 1, §6.1 Ç2, §1 hedef 4; TL şartı "daha önemli bir maddeyi ezmesin"] ET.md:550–552 (§ 7.3 CLAUDE.md) — Her oturuma yüklenen özet, öncelik sırasını kaynak metinden farklı veriyor.
   Sorun: Özet "önce kendi kodumuzda zaten olan (…; yığını yeniden yazmıyorsa), sonra kullandığımız yığının yeteneği" diyor. Bu, kendi kodumuzu yığının önüne koyan bir sıra olarak okunuyor. Önerilen §6 madde 0 ise tersini söylüyor ("§1.1 madde 1 ve §6.1 Ç2 bu adımdan önce gelir"). Özette çerçeve (Ç2) ve taban listesi sınırı da yok. Ayrıca madde 0'ın sınırını değerlendirmek için madde 1'in bilinmesi gerekiyor; "sırayla 0, 1" dizisi bu bağı göstermiyor.
   Ek tutarsızlık: §6 madde 3 değişmeden "ikisi de yoksa kendi kodumuz" diyor, özet ise "hiçbiri yoksa yeni kendi kodumuz" diyor.
   Düzeltme: Özetten öncelik sırası kalksın; örnek biçim: "yığının yeteneği ve kendi kodumuzda zaten olan (yığını / çerçeveyi yeniden yazmayan sözleşme, ortak yardımcı; ikinci kopya yok), sonra kütüphane, ancak hiçbiri yoksa yeni kendi kodumuz". §6 madde 3 "Ancak hiçbiri yoksa yeni kendi kodumuz" diye eşitlensin.

5. [ANAYASA §9; §1 hedef 5] ET.md:471 (§ 7.2 d) — Yeni §9 satırı belirsiz ve gereğinden geniş.
   Sorun (a): Yeni satır "yukarıdakiler" diyor. Bir üstteki satır "Sözleşmenin kendisi" ve kendisi de "yukarıdakiler + onu kullanan her modülün testleri" diyor. Zincirleme okunursa modül içi bir ad değişikliği bütün sözleşme kullanıcılarının testlerini gerektirir.
   Sorun (b): Tür denetimi (`tests/test_type_checking.py`, `tsc -b`) "davranışı değişti" durumunda da isteniyor. İmzası değişmeyen davranış değişikliğinde tür denetimi bir şey ölçmez, yalnızca süre ekler.
   Düzeltme: "ilk satır + etki haritasındaki her tüketicinin testleri" yazılsın. Tür denetimi yalnızca taşıma, yeniden adlandırma, silme ve imza değişikliğine bağlansın.

6. [ANAYASA §10 › Kurallar; `backend/tests/test_agent_docs.py:63` HISTORY] ET.md:494–495 — Tarihçe listesi eksik.
   Sorun: Metin tarihçe dizinlerini `docs/planlar/`, `docs/denetim/` ve `docs/adr/` olarak sayıyor. Depodaki tarihçe tanımında `evals/reports/` da var. `evals` betiği taşınırken eski raporlar tüketici sayılır ve gereksiz kalem doğar.
   Düzeltme: Listeye `evals/reports/` eklensin.

Şartların durumu (önceki kayıt varsa): Önceki kayıt yok.

Doğrulananlar (karar etkilemez, kayıt için):
- Atıfların hepsi mevcut. ANAYASA'da §6 madde 1 atfı (:201), §4.1 madde 1 (:265), §15 son paragraf (:1064–1065), §9 tablosu (:636–640), §10 adım 2 (:656–657) ve plan dışı maddesi (:698–699), §12 Neye bakar (:805–808), §13 (:826–828) yerinde. ADR-098 ek 5 madde 1 a / c ve madde 5 (`docs/adr/README.md:4886–4935`) de yerinde.
- Çapalar ve yollar mevcut: `planner.md:40–41`, plan iskeleti `:57`, İş bölümü `:84`; `auditor.md:56–57`, madde 11 `:71` ve `:116`; `reviewer.md:50`; `team-workflow` `:84`, `:94–96`, `Kabul:` `:116`; `review-format` "## Göç" `:93`; `backend-gates` `:33–35`, `:76`; `frontend-gates` "enum-trial" satırı ve `:41`. Yeni `.claude` metnindeki yol belirteçleri (`docs/denetim/2026-11-28-sa2-tasarim.md`, `.claude/skills/...`) `test_agent_docs` önek kümesinde ve depoda var. `tests/...` belirteçleri önek dışı olduğu için denetlenmiyor, ama dosyalar mevcut. Yeni npm / make komutu yok.
- Yetenek iddiası doğrulandı: kurulu `langgraph-checkpoint` 4.3.0 `jsonplus.py` `_msgpack_default` (:327 ve sonrası) `obj.__class__.__module__` / `__name__` saklıyor; `ext_hook` (:674–745) `importlib.import_module(tup[0])` ile geri yüklüyor. "Kalıcı ad taşıması davranışsız sayılmaz" sonucu doğru.
- ADR gereği (§10 › ADR gerekenler, "bu anayasanın değişmesi") karşılanıyor. ADR-101 taslağı karar, gerekçe, reddedilenler ve geri dönüş başlıklarını içeriyor.
- §17'ye taşınacak yeni açık konu yok.
- Yeni bağımlılık yok, §8 değişmiyor. Makine denetimi eklenmemesi gerekçeli (§4.5).

ÖNERİLER (karar etkilemez):
- Plan § 1.3'teki "geri okuma → `importlib.import_module(".".join(module))`" alıntısı JSON `lc:2` yolundan (`_revive_lc2`, :215) alınmış. msgpack yolu `importlib.import_module(tup[0])` kullanıyor; bir de izin listesi (`_check_allowed`) var. Sonuç değişmiyor; alıntı düzeltilebilir.
- §4.2.12'deki "Mevcut testler yalnızca içe aktarma yolu değişerek yeşil kalır" cümlesine "(ve gerekiyorsa test dosyasının yeri, §9 düzeni)" eklenebilir. Bölmede test dosyasını taşımak ihlal gibi okunmasın.
- Süreç yükü: harita üç kez ölçülüyor (planner, uygulayan ajan, denetmen) ve K3'te durma tam 2. adıma dönüş demek. ADR-101 geri dönüşündeki "yük orantısız" koşulunun TL tarafından ilk üç planda açıkça değerlendirilmesi önerilir.
- "taban listesindeyse (§15) … genişletilmez" ifadesi dosya düzeyinde okunabilir. Örnek: `pyright_standard.json` içinde `hisar_core/objectstore.py`. "taban listesindeki ihlalli öğe" denirse belirsizlik kalkar.

İlgili dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/ET.md, /Users/salihyakici/Documents/hisar/docs/ANAYASA.md, /Users/salihyakici/Documents/hisar/docs/adr/README.md, /Users/salihyakici/Documents/hisar/CLAUDE.md, /Users/salihyakici/Documents/hisar/docs/denetim/2026-11-30-tl-karar-et-plan.md, /Users/salihyakici/Documents/hisar/infra/host/affected.py, /Users/salihyakici/Documents/hisar/backend/tests/test_workflow_wiring.py, /Users/salihyakici/Documents/hisar/backend/tests/test_env_secrets.py, /Users/salihyakici/Documents/hisar/backend/tests/test_agent_docs.py