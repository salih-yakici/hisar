Veto: YOK. Karar: ŞARTLI ONAY. Commit'i engelleyen bir şey yok. Şartlar ölçüm ve rozet tarafında, dosya içeriği değişmez.

Kapsam: `git diff -- catalog/` (commit'lenmemiş, beş YAML), plan `docs/planlar/AKK.md` sürüm 4 (kayıt `docs/denetim/2026-12-02-akk-tasarim-4.md`, UYGUN). Karşılaştırdıklarım: `evals/assistants/README.md`, `catalog/README.md`, `run_prepare.py` ön arama yolu, önceki veto kaydı `docs/denetim/2026-12-02-akk-ai-quality-veto.md`.

**Sürüm artışı: doğru**
- `main`'e göre her dosyada yalnızca `retrieval_mode: auto` ve `version` +1 var: contract-review 2→3, general-document 3→4, hr-policy 2→3, it-help-desk 1→2, vulnerability-impact-analysis 1→2. Dalda bu dosyalarda daha önce sürüm artışı yok.
- `git grep -ln search_documents -- 'catalog/*.yaml'` tam olarak bu beş dosyayı veriyor. satisfaction-survey bunlardan biri değil, doğru olarak dışarıda kaldı.
- catalog/README:5 ve :56 "içerik değişince sürüm artar" diyor. Kip değişikliği davranış içeriği, sürüm artışı gerekli ve doğru. Mevcut asistanlar yalnızca bildirim görüyor (K3).

**"Doğrulanmış" durumu: kaybedilen rozet yok**
- Beş şablon da `verified: false`. Bu değişiklik hiçbir rozeti düşürmüyor.
- hr-policy'de `evaluation: {passed: 37, total: 40, date: 2026-10-04}` duruyor. Bu ölçüm sürüm 2'de, always kipinde ve yerel modelle yapıldı. README:29'a göre rozet kapısı always koşusunda zaten kapalı. Yani bu blok sürüm 3 için kanıt değil. auto kipi, rozet yolunu ilk kez açan kip.

**Yayın kuralı ("set ve eşik olmadan şablon / arama değişikliği birleştirilmez", §11, §13)**
- Değişen şey arama kipi. Bunun seti ve eşiği var: `make eval-retrieval` (üç kip) ve eval-patterns single/delegate, K6. Sunucuda 27B ile ölçülen kanıt da bu yönde: single auto 27/30, always 22/30; delegate auto 30/30, always 27/30.
- Talimat metni değişmedi. Bu yüzden şablona özgü setin yeniden koşulması rozet kararından önce yeterli, birleştirme için şart değil.

**Şartlar**

[YÜKSEK] hr-policy sürüm 3 rozeti eski ölçüme dayanamaz (§11, README:29)
Dosya: `catalog/hr-policy.yaml:10-15`
Sorun: `evaluation` bloğu sürüm 2'nin always kipindeki yerel ölçümü. Sürüm 3 için `verified: true` yapılırsa ölçülmemiş bir davranışa rozet verilmiş olur.
Çözüm: Rozet `false` kalır. TL uygulama sonunda sunucuda `make eval-setup` ve ardından `make eval-assistant t=hr-policy` koşar. Kip `eval-mode`'dan `auto` okunmalı, rapor adı `-auto` ile bitmeli. `pass_threshold` 0.85 ve `refuse_threshold` 0.83 geçilirse platform-engineer bloğu günceller, onayı ben veririm. Şimdi dosya değişikliği gerekmiyor.

[ORTA] vulnerability-impact-analysis'in seti yok, auto kipi orkestratör davranışını değiştiriyor (§11 yayın şartı)
Dosya: `catalog/vulnerability-impact-analysis.yaml:22`
Sorun: always kipinde ön arama, bülten sorusuyla envanter parçalarını orkestratörün bağlamına koyuyordu. auto kipinde orkestratör aramaya kendi karar veriyor. Envanter karşılaştırması `sub_task` ("vulnerability-impact-analysis" skill) içinde yapılıyor. Bu şablon için ölçüm yok. En yakın kanıt delegate yolu auto 30/30, ama o başka bir şablon. Şablon demo şovunun zafiyet senaryosu, risk görünürlüğü yüksek.
Çözüm: Demo provası (sunucu, 27B) şablonun sürüm 2'sinden kurulan auto kipli asistanla yapılmalı. Envanterin aranıp aranmadığı koşu detayında `search_documents` adımıyla doğrulanmalı. Envanter aranmadan "etkilemez" kararı görülürse kurum o asistanda kipi always yapabilir: bu veri düzeyinde bir ayar, kod gerekmez. Bulgu bana ve agent-engineer'a devredilir.

[ORTA] Dört şablonun seti yok (önceden var olan açık, bu değişiklikle gelmedi)
Dosyalar: contract-review, general-document, it-help-desk, vulnerability-impact-analysis
Sorun: Kural "her katalog şablonunun seti vardır, en az 40 senaryo". Bugün yalnızca `evals/assistants/hr-policy.yaml` var.
Çözüm: Bu değişikliği engellemez, çünkü dördü de `verified: false` ve doğrulanmış diye sunulmuyor. İleride listesine girmeli: set ancak SME onaylı beklenen cevaplarla yazılır, ayrı plan gerekir.

[DÜŞÜK] Yerel 14B'de auto riski
Sorun: docs/07, 14B modelin aramadan "yılda 2,5 gün" uydurduğunu kayda geçirmiş. Yerel demo kurumunda şablondan kurulan yeni asistanlar artık auto kipiyle başlayacak.
Değerlendirme: Kabul edilebilir. Ürün sunucuda 27B ile koşuyor. Kart metni "Küçük modelde 'Her soruda ara' daha güvenlidir" diye uyarıyor (K4). Rol adı 14B ile 27B'yi ayıramaz (plan, bilinçli seçim K2). Yerelde kalite ölçülmez. Ek iş gerekmez.

**Önceki veto kaydının şartları geçerliliğini koruyor**
`2026-12-02-akk-ai-quality-veto.md` iki şart koydu: boş ön aramalı tuzak ve takip türü tuzak senaryoları, bekçi kararının tür kırılımı. K6 ölçümü "uydurma artmadı" kanıtı sayılmadan önce bunlar karşılanmalı. Bu katalog onayı o şartları kaldırmaz.

Koşulan testler: koşulmadı. İnceleme yalnızca YAML farkı üzerinde. `test_retrieval_mode.py` ve `test_assistants_api.py` beklentileri platform-engineer'ın adım 5b hedefli koşusunda.
Doğrulanamayan risk: Alt görevlerin (`sub_task`) arama davranışı orkestratörün kipinden etkileniyor mu, yani kip alt göreve geçiyor mu, bunu kodda izlemedim. Etkileniyorsa zafiyet şablonunda envanter araması tamamen modele kalır. Prova bunu gösterecek.

Dosyalar: /Users/salihyakici/Documents/hisar/catalog/hr-policy.yaml, /Users/salihyakici/Documents/hisar/catalog/vulnerability-impact-analysis.yaml, /Users/salihyakici/Documents/hisar/evals/assistants/README.md, /Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akk-ai-quality-veto.md, /Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
