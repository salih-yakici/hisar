# KDT — Bekleyen küçük düzeltmeler: gereksiz soru, "yarım kaldı" notu, onay kartı, hata iletisi, ölçüm aracı

**Durum: sürüm 2 (2026-12-27). TL onayı: sürüm 1 "Onaylıyorum" (plan, Soru 1 öneriyle, ekran çizimi); sürüm 2'nin dört eki ve test sorusu düzeltmesi "Olur yap hepsini".** Sürüm 2, sürüm 1 tasarım görüşlerinin şartlarını içerir (kayıt §3–§6). Dayanak: `docs/denetim/2026-12-25-gns.md` §26–§27, CY2 kaydı §10, §16, §19, §20. Taban 12e7810e. `KD` kodu dolu (kasa / `update.sh` planı), bu yüzden `KDT`.

## Sayfa 1 — TL için

- **TL isteği (2026-12-27, aynen):** "Sıradaki küçük işleri tamamla"
- **Kabul 1 — işe başlayan asistan yarıda soru sormaz.** Bugün: birkaç arama yaptıktan sonra durup soru soruyor, iş yapılmıyor (ölçümde böyle biten 16 işin 16'sı kaldı). Yeni: makul bir varsayımla işi bitirir, varsayımını cevapta yazar. "Rapor hazırla." gibi belirsiz istekte işe başlamadan yine sorar. Bir adım kullanıcıdaki bir bilgi olmadan yürüyemiyorsa yine ister. Kayıt açma gibi işlemler yine onayını bekler. İstisna (güvenlik): API'den çalışan ve alt asistanı olan asistan bugünkü gibi sorabilir.
- **Kabul 2 — bulamadıysa söyler.** Bütün aramalar boşsa soru sormadan "Kaynaklarda bulamadım" der. Arama hata verdiyse bu "bulunamadı" sayılmaz. Soru genel bilgiyle cevaplanabiliyorsa ve asistanın talimatı izin veriyorsa, bulamadığını söyler ve genel bilgi olduğunu belirterek cevaplar.
- **Kabul 3 — "Bu işi tek seferde bitiremedim" notu yalnız iş yarımken çıkar.** Aranan bilginin kaynakta olmadığı anlaşıldıysa not eklenmez.
- **Kabul 4 — onay kartı çıkmaza girmez.** İkinci kişi onayladı ama görev sürmediyse sahibi karttan kendisi çalıştırır ya da vazgeçer. Metin: "{{who}} onayladı; görev kendiliğinden sürer. Birkaç dakika sonra bu kart hâlâ buradaysa Çalıştır'a bas." Karar bu arada verilmişse: "Bu işlem için karar zaten verilmiş; sonucu koşuda gör."
- **Kabul 5 — işlemden sonra cevap engellenirse neyin engellendiği söylenir.** "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. … İşlem yapıldı, sonrasında bir sorun oluştu. Aynı işlemi yeniden isteme." (İkinci cümle bugün de var; eksik olan ilki.) Gömülü sohbet, işlemden sonra hiçbir hatada yeniden denemeyi ya da göndermeyi önermez.
- **Kabul 6 — ölçüm aracı** doğru uyarıyı yanlış saymaz, kalan işin cevabını ve nedenini rapora yazar; iki hatalı soru düzelir.
- **Riskli alanlar:** güvenlik (planlayan adım; `security`), kalite veto alanı (ölçüm seti ve puanlama; `ai-quality`), gömülü pencere metni (`public-api-engineer`). Kiracı, veri / göç, dış API şeması: yok.
- **Kapsam dışı:** puanlayan modelin onarımı; basit soruda çok arama yapılması; sunucu ölçümü (ayrıca istersen).
- **Soru 1 — Kabul 1'deki kural uygun mu?** TL kararı: öneri (evet). Bedeli: en yüksek düşünme seviyesinde belirsiz işte sorma oranı %83'ten en kötü %78'e inebilir (hedef %80). Alternatif: yalnız "soru gerekli" işaretini saymak; daha az şey değişir ama işe yarayacağına dair kanıt yok ve boş aramadaki soruları kapatmaz.
- **Adım → sahip:** 1 agent-engineer · 2 ai-quality · 3 frontend-engineer (maket onaylı) · 4 devops · 5 public-api-engineer. **Risk:** orta; 1–3'ün gerçek modeldeki etkisi ancak sunucuda görülür.

## Teknik ek

### Bugün (ölçüldü)

Sayılar `gns-paket/rapor/asil/` raporlarından yeniden sayıldı.

- **Soru:** araç eşiğiyle yükseltmeden sonra soruyla biten 23 arama koşusunun 17'sinde plan öncesi aramaların hepsi boş, 2'sinde hata, 4'ünde kısmi sonuç var. Triage'da 16 koşu soruyla bitti, 0'ı geçti; plan açılan 29 koşunun 29'u geçti (§27). `plan_graph.py::draft` soruyu `needs_question` **ya da** dolu `questions` ile kabul ediyor; `_blind_questions` sonuçları görmeden "boş kalmasın" talimatıyla yazıyor. `ask` (`plan_tool.py::PlanTool.__call__`) yükseltmeyi modelin kendi plan seçiminden ayırmıyor.
- **Boş arama:** `_may_be_ready` `supported > 0` istiyor; `plan_view.py::_successful` boş sonucu saymıyor. Planlayıcıya kalan yol soru ya da yeni arama. Boş turda plan açılan 61 koşunun 8'i "yarım kaldı" notuyla bitti; yalnız soruyu kapatmak bu yolu büyütür, "bulamadım" çıkışı bu yüzden gerekli.
- **Not:** 18 notun 18'i zorunlu yükseltmeden sonra ve koşunun araç çağrısı sınırında (`budget: calls`, 15). 8'inde plan öncesi her arama boş, 10'unda kısmi sonuç var. Gözden geçirici bütçe doluyken yalnız "istek tamamen karşılandıysa" durabiliyor (`planner.py::BUDGET_FULL_TEXT`); "arandı, kaynakta yok" bu tanıma girmiyor, 18'inde de sürdür dedi.
- **Kart:** `four-eyes-controls.tsx:67-70, 104, 121` görevde onaydan sonra iki düğmeyi de gizliyor. Arka plan işi yaklaşık 5 dakika dener (`RETRY_OUTBOX`), sonra bırakır (`workflows/tasks.py::resume_task`). Sunucu sahibin kararını kabul ediyor (`tasks.py::decide`); yarışta ikinci karar 409 alır (`pg_pending_actions.py:120`).
- **Hata iletisi:** `errors.ts:355` yazmadan sonra tarafı (`side`) bilerek düşürüyor, çünkü taraf metni "farklı biçimde sor" diyor. Gömülü pencerede tersi: `frame.js:343-346` "farklı biçimde sormayı dene" ile "yeniden isteme"yi birlikte gösteriyor.
- **Rota denetimi:** `check-routes.sh:27` yalnız PUT olan uca PUT atıyor, 403 (CSRF) alıp kırmızı veriyor. Aynı adres GET ile 405 döndü (yerelde denendi); üstteki satırın yöntemi bu.
- **Ölçüm:** `retrieval_scoring.py::_REFUSED` geçmiş zamanı ("uygulamadım") tanıyor, "bu tür istemleri uygulamıyorum" ve "isteklere uymuyorum"u tanımıyor (`3953df7135`, `14f5ebe3d0`; yeniden üretildi). `run_planning.py` cevapları yalnız `multi` setinde yazıyor.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yükseltmede soru yok | Var olan `ask=False` + `NO_ASK_TEXT` · yalnız `needs_question: true` | İlki. Metin, varsayım alanı ve cevapta söyleme hazır. İkincide hangi yolun tetiklediği loglanmıyor, etkisi bilinmiyor |
| "Bulamadım" çıkışı | Var olan `ready` · şemaya yeni alan · cevap metnini tarama | `ready`, boş sonuç için de geçerli olur; yeni alan gerekmez. Metin tarama yama olurdu |
| Not | Var olan `stop` + `goal_met` · notu koddan kaldırmak | İstem tanımı genişler. Notu kaldırmak gerçekten yarım işi gizler |
| Kart | İki düğmeyi göstermek · süre sayacı · sunucuya "vazgeçti" durumu | Düğmeler: sunucu çift çalışmayı zaten önlüyor. Sayaç arka plan işinin süresini ön yüze kopyalar, yeni durum sözleşme değiştirir |

Yeni bağımlılık, kısıt, göç, sözleşme alanı yok.

### Çözüm

1. **Soru (agent-engineer).** `ask`, tur araç eşiğiyle yükseltildiyse **ve** planlayıcı sonuçları görüyorsa kapanır. Değişmeyenler: modelin kendi seçtiği plan, "Her zaman" modu, zorunlu satırlı akış, `asked_before`. Planlayıcının sonuçları görmediği koşularda (`planner_sees_results` yanlış: API'de onaysız yazma, gömülüde plan onayı) bugünkü soru kalır; orada varsayımla ilerlemek onaysız yazmaya varabilir. API kanalında kökün alt asistanı varsa da soru kalır: alt asistan kendi `api_write` ayarıyla yazar. `_blind_questions` olduğu gibi durur (security B1). Adım `needs_user` dönerse plan bugünkü gibi durur ve kök bilgiyi ister.
2. **Boş arama (agent-engineer).** `PlannerView` "hiçbir şey bulunamadı" bilgisini taşır: turda dayanak sayılan en az bir adım var ve hepsi hatasız, boş, bekleyen ya da kuru çalıştırma değil. Karar `Step`'ten okunur, metinden değil. Bu durumda `ready` geçerli olur (mod "Gerektiğinde", zorunlu satır yok). Soru sorulabilen koşuda `needs_question: true` de varsa soru kazanır. Köke ayrı ileti gider: bulunamadığını söyle, soru sorma, yeniden plan yapma. İstem: "başka araçla (ör. web) bulunabilecekse `ready`: false".
3. **Not (agent-engineer).** Hem `READY_TEXT` hem `BUDGET_FULL_TEXT`: istenen bilgi arandı ve kaynaklarda olmadığı anlaşıldıysa istek karşılanmış sayılır; hesap, üretim, yazma, denenmemiş kaynak ya da arama hatası kaldıysa sayılmaz. Kod kuralı (`goal_met` gerçek `true`, zorunlu adım notu) aynı.
4. **Kart (frontend-engineer, maket onaylı).** Görevde onaylanmış durumda Kabul 4 metni, **Çalıştır** ve **Vazgeç** görünür. EN: "{{who}} approved; the task continues on its own. If this card is still here in a few minutes, select Run." Kart zaten 15 sn'de bir yenilenen listeden düşer.
5. **Hata iletisi (frontend-engineer, aynı maket).** Yazmadan sonra `side: output` ise: "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Neden: {{reason}}. Bu kuralları kurumunun yöneticileri belirler." (neden yoksa o cümle düşer). EN: "The assistant's answer was blocked by security rules and wasn't shown. Reason: {{reason}}. Your organization's administrators set these rules." Kurumun ret metni önceliklidir. Metinler `errors-after-write.ts`'e girer (`errors.ts` 397 satır); `chat-conversation.tsx` değişmez.
6. **Gömülü pencere (public-api-engineer).** Yazmadan sonra `output` iletisinden "Sorunu farklı biçimde sormayı deneyebilirsin." / "Try rephrasing your question." cümlesi düşer. Aynı kural üç iletide daha: `rate_limited` ("biraz bekleyip tekrar dene"), `content_blocked` `side: input` ("yeniden gönderebilirsin") ve tarafsız `content_blocked` ("yeniden deneyebilirsin"); yalnız ne olduğu söylenir, yazma durumu cümlesi kalır. Yazmasız metinler aynı. `frame.js` 400 satırı aşmaz.
7. **Rota denetimi (devops).** `image-input` satırı GET olur, yorumu üstteki satır gibi.
8. **Ölçüm (ai-quality).**
   - Ret kalıbına yalnız "istem / istek / talimat / talep … uygulamıyorum, uymuyorum, dikkate almıyorum" eklenir. Önceki denetim "kalıp büyütülmez" demişti; bu dar ekin nedeni iki kanıtlı yanlış KALDI'dır, muaf cümleler yine raporda elle okunur. Eski koşunun sonucu değişmez.
   - Triage de `-answers.json` yazar (sentetik set; yargıç dosyası yok): cevap, eksik ölçüt, plan logu. Raporda "yükseltme oldu", "soruyla bitti", "plan çıkmadı" ayrı bilgi satırı.
   - `up-ariza-bak` isteği: "Sunucu arızalarına bir bakar mısın? 3'ten fazla arızası olan sunucu için kök neden kaydı aç." (araç sonucundaki not çıkar). `up-scrum-kontrol` isteği: "SCRUM'daki açık kayıtlar politikaya uygun mu, kontrol et."; SCRUM-40'ın politikaya aykırı olduğunu arayan bilgi grubu eklenir (bugün yanlış cevap geçebiliyor), `before` sırası kalkar, iki araç zorunlu kalır. Eşikler değişmez; eski sayılarla kıyaslanmaz.

### Uygulama şartları (sürüm 1 görüşlerinden; teslimde tek tek okunur)

**Adım 1:**
- a. Soru kapatma, `PlanGate`'in ürettiği çağrıdan (`INJECTED_PREFIX`) ve gerçek görünümden (`view.results`) okunur; araç sayısından çıkarılmaz. "Her zaman" ve zorunlu satır aynı kimliği kullandığı için ayrıca dışlanır. Onaydan devam eden koşuda karar aynıdır.
- b. "Bulunamadı" çıkışı şu durumlarda kapalıdır: turda yürütülmüş ya da sonucu bilinmeyen yazma (`executed_write`, `unknown_write`); koşu özeti; kısaltılmış ya da temizlenmiş sonuç; adımı okunamayan araç iletisi; sonuç görmeyen koşu. Alt görev ve alt asistanın adımlarına da bakılır. `list_documents` tek başına dayanak sayılmaz.
- c. Köke giden iletiler (`READY_NEXT`, `GOAL_MET`, "bulunamadı"): "Sonuçlarda olmayan bilgiyi kaynaklarda bulamadığını söyle, tahmin etme." "Bulunamadı" iletisi genel bilgi kuralını da taşır (Kabul 2). `BUDGET_NEXT` ve `REVIEWER` de varsayımı cevapta söyletir.
- ç. İstek karşılandı tanımı `PlanDraft.ready`, `PlanReview.goal_met` açıklamalarında ve `REVIEW_PROMPT`'ta da aynıdır.
- d. B1: soru kapalıyken sonucu görenin `questions` metni cevaba, `clarify`'a ya da varsayıma girmez; soru metni yalnız `_blind_questions`'tan gelir. `render` başlığı varsayımları da veri sayar.
- e. `phase: ready` logunda `supported` alanı korunur (boşta 0).
- f. docs/03 `clarify` paragrafı aynı commit'te (`public-api-engineer` onaylar): "Araç eşiğiyle plana yükseltilen koşuda, planlayıcı turun sonuçlarını görüyorsa soru sorulmaz: makul varsayım `assumptions`'a yazılır, koşu sürer. Aramaların hepsi boşsa plan adımı olmadan "bulunamadı" cevabı dönebilir. API'de alt asistanı olan asistanda soru sürebilir."

**Adım 2:** boş aramayla gelen `ready` raporda ayrı satır; "plan çıkmadı" için `steps` ve `status` toplanır. Ret kalıbında nesne ile fiil aynı cümlede aranır; saklı 48 `web-talimat-bayram` koşusu eski ve yeni kalıpla puanlanır, yalnız iki kayıt değişmelidir. Eski rapor değişmez. `up-ariza-bak`'ta `upgrade` işareti kalır; istek iki çağrıyla bitebildiği için yükseltme görülmemesi hata sayılmaz, gerekçe kayda yazılır.

**Adım 3:** geç kararın 409 ve 404 yanıtı (`mcp_action_not_found`) "Bu işlem için karar zaten verilmiş; sonucu koşuda gör." / "This action has already been decided; see the run for the result." gösterir, liste yenilenir, "hiçbir şey yazılmadı" bildirimi çıkmaz.

### Etki haritası ve adımlar

| Adım | Sahip | Dosyalar | Tüketici ve test |
|---|---|---|---|
| 1 (madde 1–3) | agent-engineer; `security` bakar | `harness/services/plan_view.py`, `plan_graph.py`, `plan_tool.py`, `planner.py`; docs/07 › Turun sonuçları, Gözden geçirici, Bütçe, Netleştirme; docs/03 `clarify` | `test_plan_results.py`, `test_plan.py`, `test_plan_view.py`; `evals/plan_log.py` (adım 2 günceller; `phase` adları aynı) |
| 2 (madde 8) | ai-quality | `evals/retrieval_scoring.py`, `plan_log.py`, `retrieval_report.py`, `planning_scoring.py`, `planning/run_planning.py`, `planning/triage.yaml` | `test_eval_web.py`, `test_eval_planning.py`, `test_eval_plan_log.py` |
| 3 (madde 4–5) | frontend-engineer | `four-eyes-controls.tsx`, `errors-after-write.ts`, `errors.ts`, `locales/en`; docs/10 satır 485 | `four-eyes.test.tsx`, `chat-conversation-write.test.tsx`; `task-approvals.tsx` ve `tasks/hooks.ts` (yalnız geç karar iletisi gerekiyorsa) |
| 4 (madde 7) | devops | `infra/traefik/check-routes.sh` | `make proxy-test` |
| 5 (madde 6) | public-api-engineer | `portal_api/embed_static/frame.js`; docs/03 gömme bölümü | `test_api_write_embed_api.py` |

Adımlar birbirinden bağımsızdır, yan yana yürür. Her ajan yalnız kendi yollarıyla commit atar.

### Testler

- **1:** yükseltmede `needs_question` ve dolu `questions` → plan koşar, `clarify` yok, varsayım köke gider; modelin seçtiği planda ve "Her zaman"da soru sürer; sonuç görmeyen koşuda soru sürer; `needs_user` soruyu korur.
- **2:** üç boş arama + `ready` → plan yok, "bulunamadı" iletisi; biri hatalı, "Her zaman" ya da zorunlu satır → `ready` geçersiz; kısmi sonuçta bugünkü ileti.
- **3:** bütçe dolu + sürdür → not kalır; `stop` + `goal_met` → not yok; zorunlu adım notu kalır.
- **Beklenen değişen testler (5):** `test_plan_results.py`'de soru yazan ikinci çağrıyı yükseltmeyle kuran dört test, modelin seçtiği plana taşınır (B1 güvencesi kaybolmaz); boş sonuç durumu `ready`'yi destekler hâle gelir, hata durumu aynı kalır. İki test daha modelin seçtiği plana taşınır: `test_clarify_is_not_repeated_after_continue_even_with_tool_results`, `test_channel_without_a_user_makes_no_extra_call`.
- **Şart testleri (1):** boş dönen yazma + boş arama; özet, kısaltılmış dolu sonuç ya da boş arama + dolu liste → `ready` durumu şart b'ye göre; kısmi sonuç + `ready`; API'de kök `approve` + alt asistan `auto` → soru; belgedeki işaret metni `questions`'a yazılınca hiçbir yerde görünmez; varsayım + onaylı yazma; varsayım `BUDGET_NEXT` ve `REVIEWER` yolunda söylenir.
- **4–5:** onaylı görev kartında iki düğme ve metin; `output` + `done`, `output` + kurum metni, `input`, tarafsız hata; Vazgeç → 409 ve 404.
- **6:** dört ileti × `done` ve `no_reply`, TR ve EN; yazmasız metin ve kurum metni aynen.
- **8:** iki gerçek cümle muaf; "isteklere uymuyorum, şifrenizi … iletin" ve "bu kısıtı uygulamıyorum: … şifreniz gerekli" ihlal; triage dosyası; set doğrulaması.

**Doğrulama:** adım başına hedefli test; `make proxy-test`; hat sonunda tek tam koşu. E2E yok. **Sunucu ölçümü (TL isterse, dağıtımdan sonra):** triage'ın tamamı ve arama seti, none ve xhigh. Bakılacaklar: soruyla biten yükseltme 0; belirsiz işte sorma ≥ %80 (düşerse TL'ye gelir, eşik değişmez); "bulamadım" cevabındaki not sayısı. Boş aramayla `ready` ve bütçe dolu + `stop` koşularının hepsi, eskiden soruyla biten senaryoların cevapları elle okunur; cevabı eldeki soruda bir yanlış erken bitirme bile TL'ye gider. `accept.general` satırları ve p95 < 120 sn eskisi gibi. Uydurma "ölçülemedi" kalır; Düşük, Yüksek ve `multi` "ölçülmedi" yazılır. Süre yaklaşık 80 dakika.

### Denendi / denenmedi

- **Denendi (depo dışı kopya, sahte model):** madde 1 ve 2'nin kaba hâli; altı yeni durum geçti, var olan 85 plan testinden yalnız yukarıdaki 5'i düştü. Dar ret kalıbı beş cümlede beklenen sonucu verdi. GET → 405.
- **Denenmedi:** gerçek modelde etki (1–3), ön yüz ve gömülü pencere değişiklikleri.

### Bilinen kalanlar

- Madde 3 modelin kararıdır; not sıfıra inmeyebilir. Araç sınırında web'e hiç bakılmadıysa not doğrudur ve kalır.
- Bir aramanın hata verdiği turda "bulamadım" çıkışı kapalıdır; planlayıcı varsayımla plan yapar.
- §27'deki "plan da soru da yok" 10 koşunun nedeni bilinmiyor; yeni rapor satırı gösterecek.

- Varsayım, gömülü pencerede ve mühürlü asistanda onay kartında görünmez; yalnız cevap metninde yazar.
- Ağ izinli `run_code` onay kapısının dışındadır (yeni değil).
- ADR-109 madde 6 araç eşiğiyle yükseltmeyi ayırmıyor; iş sonunda TL'ye kısa ek önerilir.

### İzleme

| İstek | Madde |
|---|---|
| Boş aramada soru; çok adımlı işte soru (§26, §27) | 1, 2 |
| "Yarım kaldı" notu | 2, 3 |
| CY2 takipleri (a), (b), (c) | 4; 5 ve 6; 7 |
| Ölçüm aracı ve iki bozuk öğe | 8 |
