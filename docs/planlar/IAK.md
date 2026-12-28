# IAK — Değerlendir: iki ayarı karşılaştır

**Durum: sürüm 3, TL onaylı (2026-12-28: "3 anlamadım ilk 2 madde uygun"; 2. madde bu sürüm ve maketiydi). Aşama 1 sürüm 2 ile değişmeden teslim edildi.** Sürüm 2 onaylıydı ("başla uygundur.", ad22ddbd) ve tasarım kapısı UYGUN dedi. Dal `claude/iak2`; adım 2a kodu 735e6a3e. Kayıt: `docs/denetim/2026-12-28-iak.md`.

## Sayfa 1 — TL için

**Neden yeni sürüm?** Onayladığın yan yana sonuç ekranında "Değişen ayar: Düşünme" yazıyor. Planda bu bilginin sunucudan nasıl geleceği yoktu. Bu sürüm yalnız Aşama 2'yi (tek düğmeyle yan yana koşu) tamamlar; Aşama 1 değişmez.

**Aşama 2'de ne değişiyor**
1. **Sonuçta yalnız değişen ayarın adı yazar:** "Değişen ayar: Düşünme". Makette yanında duran "(Kapalı → Yüksek)" sonuçtan kalkar; talimat gibi uzun ya da gizli içerik sonuca taşınmasın. Koşuyu kurarken, formu zaten gören kişiye kısa değerler gösterilir; talimat ve listelerde orada da yalnız ad.
2. **Yayın penceresindeki fark listesi tamamlanır.** Kurma ekranı aynı listeyi kullanacak, ama liste eksik: bugün korumayı kapatsan bile "Fark yok" diyor. Koruma, alt görev, bellek, ses ve görüşme sonucu ayarları eklenir.
3. **Yalnız bir skill'in içeriği değiştiyse yan yana koşu başlamaz.** Ekran bunu açık söyler: "Skill içeriğindeki değişiklik burada ayar sayılmaz."
4. **Planda yazmayan küçük ekranlar:** kurarken tahmini süre, token ve kalan hak; Geçmiş'te bir karşılaştırma için "eski" ve "yeni" etiketli iki satır; rolü yetmeyene açık hata.

**Kabul:** yan yana sonuçta değişen ayarların tamamı adıyla yazar, içerik ve değer yazmaz · koşu bitince ekran kendi iki kolunu açar · asistanın ayarlarını göremeyen kişiye bu satır çıkmaz · sürüm 2'nin kabulü aynen geçerli.
**Riskli alanlar:** güvenlik (ayar adlarını kim görür) · modüller arası sözleşme. Yeni veri ve dış API yok.
**Kapsam dışı:** Aşama 1'e ayar adı eklemek; skill içeriğini ayrı ayar saymak; araç hakkı.
**Adım → sahip:** maket (yönetici) · platform-engineer (ayar adları) · frontend-engineer (ekran). **Risk:** düşük.

**Soru**
- **S1 — Yukarıdaki dört maddeyi onaylıyor musun?** Öneri: evet. Alternatif: 3'te skill içeriği de ayrı ayar sayılsın; daha doğru, ama saklanan koşu kaydına yeni bilgi ve ek bağlantı ister, Aşama 2'yi büyütür.

## Teknik ek

### Bugün (ölçüldü, c99bc763)

- **Koşu:** `EvaluationService.start`; asistan başına tek etkin koşu, `eval_runs_per_day` 10, `eval_cases_per_assistant` 100, `eval_repeats_max` 5. Set koşu anında kopyalanır (`eval_runs.cases`).
- **Karşılaştırma yalnız ön yüzde** (`report.ts`): `previousDone` seçilemez; `changes()` tekrarlı koşuda soru başına yalnız son denemeyi tutar.
- **Süre:** `EvalRunner` saati `_retrying`'den önce başlatır; dakikalık sınır beklemesi `duration_ms`'e girer.
- **Hata:** asistan ya da yargıç cevap veremezse `verdict=error`, `passed=false`. İkisi kayıttan ayrılır: asistan hatasında cevap boş ve bütün kontroller null (`_error_result`), yargıç hatasında cevap ve kontroller dolu.
- **Yayın kapısı:** `latest_done` (studio yayın servisinde dört kullanım) son biten koşuyu alır. `task_gate` parmak iziyle okur.
- **Kuyruk:** kurum başına tek koşu, sorular sırayla.
- **Yazma güvenliği:** bağlı sistem ve tarayıcı yazması kuru, okuması kayıtlı yanıttan; kayıt yoksa canlıya düşmez. Tarayıcı normal koşuda dışarı çıkmaz, "Kayıtlı yanıt yok" döner (sürüm 1'deki "tarayıcının okuması canlı" yanlıştı). Canlı kalan: belge araması, web araması. Kodun internete çıkması DAK ile kapanır.
- **Form taslağında yazma araçları yok** (`agent_runner.py:218`, `slug != DRAFT_SLUG`). Sahte istemciyle denedim (depo dışında):

| Yol | Yazma aracı modele verildi | Dışarı çağrı |
|---|---|---|
| Kayıtlı taslak, değerlendirme | Evet, kuru | 0 |
| Form taslağı, bugün | Hayır | 0 |
| Form taslağı, koşul kaldırılınca | Evet, kuru | 0 |

- **Yargıç:** `domain/judge.py`; insanla örtüşmesine dair kayıt bulamadım. Sunucuda cevaplayanla aynı model (`infra/models.toml`). %75 bu yargıcın değil, `evals/judging.py`'nin.

### Form taslağında yazma: neden böyle, çözüm ne

- **Gerekçe (git):** satır ADR-040'la geldi (0a800a1e). Yorumu: "API / gömme / değerlendirme / taslakta onay verecek doğrulanmış kişi yok → yazma aracı hiç verilmez". O gün değerlendirme de kapalıydı.
- **Sonra:** ADR-044 değerlendirmeyi "kuru" yaptı, çünkü "yazmalı asistan üretimden önce denenemiyordu". Taslak koşulu satırda kaldı; ADR'de ayrıca gerekçesi yok. Eski gerekçe düzeltmeyi **yasaklamıyor**: kuru çalıştırmada onay gerekmez.
- **Karar:** taslak istisnası yalnız değerlendirme kanalında kalkar. Formdaki "Dene" sohbeti portal kanalındadır; orada istisna **kalır**, yoksa yazma gerçek onay akışına girerdi.
- **Elenen:** farkı ekranda yazmak. İki kol farklı araçla koşar, karar yine yanlış olurdu.
- **Puana etkisi:** yazma aracı beklenen ya da "onay ister" davranışı aranan sorular formla bugün geçemez, artık geçebilir. İstemdeki "bu kanalda değişiklik yapılamaz" cümlesi de kalkar; yazma isteyen öteki soruların cevabı değişebilir, puan iki yöne de oynar. Yazma bağlantısı ve tarayıcısı olmayan asistan etkilenmez.
- **Eski koşular:** parmak izi aynı kalır, davranış değişir ve bu satırdan anlaşılamaz. Bu yüzden DAK ile aynı sunucu güncellemesinde girer; ölçüm tabanı bir kez kırılır, sürüm notuna yazılır.

### Karar yöntemi (ai-quality onaylar)

1. **Eşleşme:** soru metni; kimlik ve etiket dışındaki bütün soru kaydı (beklentiler ve `mocks` dahil) aynı olmalı. Değişmiş soru dışarıda kalır.
2. **Eşit deneme:** soru başına, iki kolda da geçerli olan aynı sıra numaralı (`attempt`) denemeler. Puan, süre ve tokenda aynı kural. Tekrarlar farklıysa ekran "ortak 1 tekrar kullanıldı" yazar.
3. **Hata:** asistan hatası o deneme çiftini bütün ölçütlerden, yargıç hatası yalnız yargıçlı satırdan düşürür. Ortak denemesi kalmayan soru dışarıda. Çiftlerin %10'undan çoğu düşerse o ölçütte karar yok (önerilen değer; değişmiş soru sayılmaz). Cevap alınamayan deneme sayısı kol kol yazılır.
4. **Test:** soru başına oran karşılaştırılır, eşitler atılır, iki yönlü kesin işaret testi (`math.comb`), p < 0,05. Birim sorudur.
5. **Yön denetimi:** kazanan yön ile gösterilen iki değerin yönü çelişirse "fark belirsiz".
6. **En az %5:** süre ve tokenda test karar verse de soru başına oranın ortancası %5'ten az değişmişse "fark çok küçük" (önerilen değer).
7. **Süre:** karar yalnız iki koşu yan yana koştuysa.
8. **Aynı parmak izi:** karar yok. Not: "belgeler, model ya da platform değiştiyse fark ondan da gelebilir."
9. **En az 6 farklı soru:** 6'ya 0'da p = 0,031, 5'e 0'da 0,063. Uyarılar ölçüt başına, o ölçüte giren soru sayısıyla hesaplanır (40 sorunun 4'ü kesin kontrollüyse puan kararı çıkmaz).

**Ölçütler**
- **Kesin kontroller:** `must_include_ok`, `source_ok`, `refuse_ok`, `tools_ok`, `behavior_ok`, `budget_ok`; tanımlı olanların hepsi geçerse deneme geçer. `passed` ve `verdict` kullanılmaz. Kapsam kopyadaki sorudan belirlenir; yalnız beklenen cevabı ya da kayıtlı yanıtı olan soru girmez.
- **Genel puan:** bugünkü `passed`, iki değer ve "yargıç doğrulanmadı". Hiçbir soru yargıç kullanmıyorsa satır çıkmaz.
- **Süre, token:** soru başına ortanca. Eşikler (0,05, %5, %10) yöntemin parçasıdır, kurum ayarı değildir; müşteri gevşetemez.

**Ne kadar soru gerekir** (kaba; taban %70, öğe oynaklığı 0,4–0,7, eşit tekrar; ai-quality 30 soru ve üstünü bağımsız benzetimle doğruladı):

| Soru × tekrar | Fark yokken yanlış karar | +10 / +20 puanı yakalar |
|---|---|---|
| 10 × 3 | <%1 | %2–3 / %8–13 |
| 30 × 1 | <%2 | %9–11 / %42–47 |
| 30 × 3 | %1–3 | %29–38 / %83–86 |
| 50 × 3 | %2–3 | %48–66 / %98–99 |
| 100 × 3 | %3–4 | %83–94 / ~%100 |

Bugünkü "önceki koşuya göre ±N" rozeti: aynı ayarda, 30 soru ve **tek tekrarda** %44–58 olasılıkla 5 puan ve üstü oynar; 3 tekrarda %19–34.

### Yargıç ölçümü ve kararın açılması

- **Ölçüm (1c):** sentetik setten 100 cevap, iki ayardan 50'şer; yaklaşık yarısı yanlış ya da eksik. İnsan, yargıcın kararını ve ayarı görmeden etiketler; en az 30'unu ikinci insan da. Kısmi cevap "geçmedi". Eşik 85/100; yanlış geçirme ve yanlış bırakma iki ayar için ayrı raporlanır. Müşteri verisi kullanılmaz.
- **Açma ayrı küçük iştir** (kendi planı). Açık olma durumu **yargıç modeli + istem sürümüne** bağlıdır; biri değişince kendiliğinden kapanır. Bunun için koşunun hangi yargıçla puanlandığı da saklanmalıdır; bugün saklanmıyor. O işe kadar Aşama 1 ve 2'de yargıçlı karar hep kapalıdır.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Koşu, tekrar, kopya, yargıç | `evaluation` modülü | Aynen; ikinci koşucu yok |
| Karar | SciPy (yığında yok); `evals/agreement.py` (ürün kodu değil); `math.comb` | `math.comb`; saf fonksiyon, `evaluation/domain` |
| Yan yana koşu | iki ayrı iş (süre yoğunluktan etkilenir); yeni tablo; iki bağlı `eval_runs` satırı | İki bağlı satır, tek iş |
| Form / kayıtlı eşitliği | ekranda uyarı; ADR-044'ün kuru kararı | Kuru kararı forma da uygulanır |

Yeni bağımlılık ve yama yok.

### Aşama 1 — karşılaştırma

- **Sözleşme:** `Evaluations.compare(actor, assistant_id, base_run, other_run) → Comparison`: aynı parmak izi mi, birlikte mi koştu, ortak tekrar, dışarıda kalan soru sayısı (nedeniyle), kol başına cevapsız deneme; ölçüt başına soru sayısı, iki değer, iki yöndeki soru sayısı, karar (`better`, `worse`, `unclear`, `too_small`, `not_decided`) ve kararsızsa nedeni; soru başına iki oran.
- **Uç:** `GET /assistants/{id}/eval/compare?base=&other=` (portal), `EVALUATION_VIEW`; `access_map_assistants.py`'ye eklenir. İki koşu ayrı ayrı `tenant_id` süzgeciyle okunur ve asistan aitliği ikisinde de denetlenir. Başka kurum, başka asistan ve olmayan koşu aynı 404; hangisi olduğu söylenmez. Bitmemiş koşu ve `base == other` açık hata koduyla döner (yeni kod docs/03 ve `errors.ts`'e).
- **Ön yüz:** rozet ve soru karşılaştırması bu uçtan; `changes()` kalkar, ön yüzde ikinci hesap kalmaz. Karşılaştırmaya giriş bugünkü gibi asistanı düzenleyebilene açılan panelde.
- **Düzeltme:** `duration_ms` yalnız cevap alınan denemenin süresi olur.
- Göç yok; modül sınırı değişmez.

### Aşama 2 — yan yana koşu

- **Göç:** `eval_runs.base_for_run_id uuid NULL`, **taban kolun** satırında; form kolunu gösterir. `(tenant_id, base_for_run_id) → eval_runs (tenant_id, id)`, `ON DELETE NO ACTION` (asistan ve kurum silmede iki satır aynı komutla gider). Aynı asistana ait olmayı servis denetler. Sürüm 1'deki yönün tersi: `latest_done`, asistan istatistiği ve "kaydedilmemiş" rozeti kendi satırına bakarak taban kolu ayırır.
- **Başlatma:** taban kayıtlı, test ya da yayındaki sürüm. İki satır ve tek iş aynı işlemde; `kullanılan + 2 <= sınır`. Parmak izleri aynıysa başlamaz.
- **Taban tanımı:** yalnız **kayıtlı taslak** kopyalanır (`draft` sütunu; loga, denetim kaydına ve uç yanıtına girmez). Test ve yayın `@vN` ile, kendi skill kopyasıyla koşar.
- **Yetki:** kopya taslak yolundan geçtiği için `CHAT_DRAFT` ve `require_guard_off_allowed` iki kol için **başlatırken** denetlenir; koşu ortasında düşmez.
- **Ekran ve istatistik:** taban kol "Kaydedilmemiş ayarlar" yazmaz; asistan istatistiğine girmez.
- **Koşma:** önce hangi kolun sorulacağı soru + tekrar sırasına göre değişir. Ölümcül hata iki kolu birden bitirir; kurtarma yazılmış satırları atlar.
- **İptal:** hangi kolun kimliğiyle gelirse gelsin asistan aitliği denetlenir, iki satır sabit sırayla kilitlenir ve birlikte biter.
- **Yayın kapısı:** `latest_done` taban kolu saymaz; `latest_done_matching` değişmez.
- **Tahmin:** son biten koşulardaki soru başına ortanca süre ve token × soru × tekrar × 2, yargıç süresi koşunun toplamından eklenir. Yargıç tokeni kaydedilmiyor, ekran yazar. Geçmiş yoksa tahmin yok.
- **Canlı kullanıcı:** aynı anda yine tek soru; dakikalık sınır portal sohbetiyle ortak.
- **Bilinen sınır:** kurumun yalnız bu asistanın adına yazılmış araç kuralı, form kolunda uygulanmaz (`ToolRules` kısa ada bakar, form `draft` adıyla koşar; kod okuması). Yazma yine kuru. Bugün de var; düzeltmesi modüller arası sözleşme ister, ayrı iştir.

### Sürüm 3 eki — değişen ayarlar ve 2a'da planda olmayanlar

**Bugün (ölçüldü, 735e6a3e)**
- `definition_changes` (`studio/domain/four_eyes.py`) alan farkını buluyor, ama değer taşıyor, 40 satırda kesiyor ve koleksiyon **sırası** değişince de fark yazıyor; parmak izi sıraya bakmıyor (denedim: aynı parmak izi, fark "2 → 2"). Onay özeti için yazılmış, olduğu gibi kullanılamaz.
- Form kolunun ve kayıtlı taslağın tanımı `eval_runs.draft`'ta; test / yayın kolunda yalnız sürüm numarası var. `AssistantFacts` sürümün tanımını vermiyor.
- `diffDefinitions` (`features/assistants/lifecycle.ts`) sekiz alanı görmüyor. Çalıştırdım: `guard_enabled`, `semantic_guard`, `guard_profile`, `subtasks`, `user_memory`, `assistant_memory`, `outcome`, `voice` tek tek değişince `empty: true`. Yayın, üretime alma ve şablon güncelleme pencereleri bunu kullanıyor.
- **Yanlış çift:** iki kol aynı işlemde yazıldığı için `created_at` değerleri eşit; `previousDone` kesin küçük arıyor. Çalıştırdım: yan yana koşudan sonra ekran "yeni" kolu kendi tabanıyla değil **daha eski bir koşuyla** açıyor. Rozet de aynı işlevi kullanıyor.

**Sözleşme (yalnız ekleme)**

| Yer | Ek | Kural |
|---|---|---|
| `studio/contract` | `changed_fields(before, after, before_collections, after_collections) -> list[str]` | Alan **adları**; koleksiyonlar sırasız karşılaştırılır (`collections`); etkin yazma kümesi `definition_changes` ile ortak koddan. Kesme yok. `definition_changes`'in çıktısı değişmez |
| `evaluation/contract` | `AssistantFacts.version_definition(assistant_id, version) -> (Definition, koleksiyonlar) \| None` | Uygulama `studio/adapters/assistant_facts.py`; başka kurum ve olmayan sürüm None |
| `evaluation/contract` | `Comparison.changed_settings: list[str] \| None` | Uçta `list[str] \| None = None`; daraltılmayacak, çünkü null "gösterilmez" demek |

- **Ne zaman dolu:** yalnız yan yana koşuda ve kişinin asistandaki kademesi `Level.VIEW` ve üstüyse (`access_level`). Aksi hâlde null; neden ayrıca söylenmez. Aşama 1'in ayrı koşularında null: kayıtlı taslakla yapılan eski koşunun tanımı saklanmıyor, yarım bilgi verilmez.
- Tanım hiçbir yanıta, loga ya da denetim kaydına girmez. Boş liste gelirse satır çıkmaz (etkin küme aynı, saklanış farklı).
- **Ad → Türkçe karşılık:** tek sözlük `frontend/src/lib`'de; anahtarları üretilen `DefinitionIO` alanları + `collections`. Yeni tanım alanı eklenip karşılığı yazılmazsa derleme kırılır. `diff-view.tsx`'in etiketleri buraya taşınır. Aynı karşılığa düşen adlar bir kez yazılır.

**Kurma ekranı:** `diffDefinitions` kullanılır (taban: kayıtlı taslak ya da sürüm ayrıntısı; `VIEW` ister, formu düzenleyende var). Rota katmanı `EvalPanel`'e verir; özellikler birbirini içe aktarmaz. Değer yalnız tek değerli ayarlarda (model, düşünme, sıcaklık, açık / kapalı); talimat, araç, skill, alt asistan, iş akışı, koleksiyon, ses ve sonuç şemasında yalnız ad. Eksik sekiz alan eklenir.
Elenen: farkı kurma ekranı için de sunucudan istemek; yeni uç demek, işlev zaten var.

**Skill içeriği: neden ileti düzeltmesi**

| Seçenek | Ne ister | Karar |
|---|---|---|
| İletiyi düzelt, sonuçta not | Bir hata metni, bir ekran cümlesi | **Öneri** |
| Skill özetini farka kat | `skill_updates` kuralı hazır, ama değerlendirme işlemine kurum skill deposu ve platform kataloğu bağlanır; form kolunun saklanan kopyasına özet eklenir (yoksa skill sonra değişince eski sonuç yanlış okunur); başlatma ve `same_settings` kuralı değişir; güvenlik yeniden bakar | İstenirse ayrı iş |

Yan etkisi de vardır: taban test / yayın sürümüyken başka bir ayarla **birlikte** skill içeriği de değişmişse liste skill'i yazmaz. Bu yüzden o iki tabanda sonuç satırının altında "Skill içeriğindeki değişiklik burada yazmaz." notu durur. Kayıtlı taslak tabanında iki kol aynı canlı skill'i kullanır, not gerekmez.

**2a'da olup planda yazmayanlar**

| Ek | Ekranda |
|---|---|
| `GET …/eval/estimate?repeats=` (`EVALUATION_VIEW`): soru sayısı, süre, token, kalan hak; son 5 biten koşudan, yan yana koşu tek sayılır | Kurma: "Tahmini süre", "Tahmini token", "Günlük haktan 2 (kalan N)". Tekrar değişince yenilenir. Biten koşu yoksa "Tahmin yok: bu asistanda biten değerlendirme yok". Kalan 2'den azsa düğme kapalı. Uç hata verirse tahmin yazmaz, başlatma açık |
| `POST …/eval/runs` gövdesinde `base` (`draft`, `test`, `production`) | "Eski" seçimi; sürümü olmayan ortam listede yok |
| `eval_same_settings` 422 | "İki taraf aynı ayarda; formda bir ayarı değiştir. Skill içeriğindeki değişiklik burada ayar sayılmaz." |
| `eval_role_insufficient` 403 | "Karşılaştırma arka planda rolünün yetkisiyle koşar; rolün bu asistanı denemeye yetmiyor. Kurum yöneticinden iste." |
| `EvalRun.base_for_run_id` | Geçmiş'te art arda iki satır: "Yan yana · yeni" (form) ve "Yan yana · eski" (taban, sürümüyle). Yeni satırın "Kaydedilmemiş ayarlar" rozeti kalır, eskide yok. Son 20 satırda iki yer tutar |

- **Doğru çift:** "yeni" kol seçiliyken eski taraf kendi tabanıdır (`base_for_run_id`); yoksa bugünkü kural. Sonuçlar, rozet ve Karşılaştır aynı işlevi kullanır.
- **İlerleme:** iki kolun cevap sayısı toplanır; Durdur ikisini birden durdurur.

### Ekran durumları ve maket

Onaylı maket: `iak-v3.html`, SHA-256 `501ab58b2c83800b9a0887913b16c15390f3cee3c5514f84af3fc512803bbcf1` (depo dışında).

Yetki: uç `evaluation.view`; ekran, başlatma ve durdurma bugünkü gibi. **D** değişecek, **E** eklenecek, **=** aynı, **O** çizilmez, bugünkü ortak bileşenle.

| Maket | Durum | Ne yazar |
|---|---|---|
| D | Fark var | Aşama 1'de süre: iki değer, "koşular farklı zamanda yapıldı". Soru satırları renksiz "eski 1/3, yeni 3/3". Kesin kontrol açıklaması: "Yazdığın ifade, kaynak, araç, davranış ve sınır kuralları; anlam değerlendirilmez." Altta "Asıl ölçüt puandır" |
| D | Fark belirsiz | Süre satırı aynı. 3.100 / 3.150 token örneği "fark belirsiz" kalabilir |
| E | Fark çok küçük | Token satırı: "Fark çok küçük", ör. 3.100 / 3.160; 38 soruda yeni, 2 soruda eski daha çok |
| D | Sonuçlar'daki rozet | "Kesin kontrollerde: fark belirsiz"; ipucu: "Bu, iki ayarın aynı olduğu anlamına gelmez" |
| D | Hesaba girmeyen soru | Ayrıca "Cevap alınamadı: eski 0, yeni 4" ve "ortak 1 tekrar kullanıldı" örneği |
| D | Aynı ayar | Hiçbir satırda karar yok; belge / model / platform notu |
| = | Tek koşu var | — |
| D (sürüm 3) | Yan yana sonuç (Aşama 2) | Süre satırında karar var. "Değişen ayar: **Düşünme**", değer yok; altında "Skill içeriğindeki değişiklik burada yazmaz." (taban yayındaki sürüm) |
| E (sürüm 3) | Geçmiş, iki satır | "Yan yana · yeni" ve "Yan yana · eski" |
| E (sürüm 3) | Kurma, tahmin yok | "Tahmin yok: bu asistanda biten değerlendirme yok" |
| E (sürüm 3) | Kurma, iki taraf aynı | Yeni ileti, düğme kapalı |
| = | Kurma, "(Kapalı → Yüksek)" | Kısa değer kalır; talimatta yalnız ad |
| D | Koşuyu kur | Web araması açıksa "aramalar gerçek yapılır, aylık haktan düşer"; tarayıcı varsa "sayfa açılmaz, kayıtlı yanıt kullanılır" |
| D | Uyarılı kurulum | 12 soru: "Bu sette büyük farklar bile çoğu zaman görülmez." |
| E | Kesin kontrol az | "Bu sette 4 soruda kesin kontrol var; karar için en az 6 gerekir." |
| = | Başlatılamaz (hak), Sürüyor | İnternete çıkan kod engeli yok |
| O | Set yok, yetersiz rol, başka koşu sürüyor, iptal, koşu hatası, %10'dan çok hata, kesin kontrol hiç yok, yükleniyor, uç hatası | Boş durum, uyarı ve hata bileşenleri; satırda kısa neden |

### Etki haritası, adımlar ve testler

| Adım | Sahip | Kapsam | Tüketici | Test |
|---|---|---|---|---|
| 0a | yönetici | Maket (yukarıdaki D ve E satırları) | — | — |
| 0b | agent-engineer | Form taslağında değerlendirme yazması kuru; docs/07 | evaluation koşusu, "Dene" sohbeti (değişmemeli) | Değerlendirmede kuru ve 0 dış çağrı; "Dene"de yazma aracı hâlâ yok; tarayıcı yazması kuru |
| 1a | platform-engineer | karar fonksiyonu, `compare`, uç, süre düzeltmesi, docs/03 | `access_map_assistants.py`, `errors.ts`, üretilen tipler | Aşağıdaki liste |
| 1b | frontend-engineer | seçim, sonuç, rozet; `report.ts`, `eval-panel`, `run-results`; karar etiketleri | asistan sayfası | vitest: ekran durumları |
| 1c | ai-quality | yöntem onayı; 100 cevaplık yargıç ölçümü (sunucuda, TL koşturur) | — | — |
| 2a | platform-engineer | göç, `start`, `EvalRunner`, iptal, `latest_done`, tahmin; docs/02, docs/03, docs/11 (2 hak) | studio yayın kuralları, `studio/adapters/assistant_facts.py`, `assistant_insights_service.py`, `task_gate`, sahte depolar | Göç ileri / geri; asistan ve kurum silme; çapraz kiracı FK; iptal iki kol; yayın kapısı; hak 2 düşer; yetkisi yetmeyen başlatamaz; `test_assistant_facts.py`, `test_assistant_records.py` |
| 2a-ek | platform-engineer | `changed_fields`, `version_definition`, `changed_settings`, `eval_same_settings` iletisi; docs/03; üretilen tipler | `four_eyes.py` ve `publishing.py` (çıktı değişmez), `FakeAssistants`, `assistant_facts.py`, uç şeması | Aşağıdaki liste |
| 2b | frontend-engineer | kurma, ilerleme, yan yana sonuç, Geçmiş, doğru çift, ayar sözlüğü, `diffDefinitions`'ın sekiz alanı, iki hata metni | `diff-view`, yayın / üretime alma / şablon güncelleme pencereleri, `checks-badge`, `compare-panel`, `assistant-page` | vitest: ekran durumları; aşağıdaki liste |

**1a testleri.** Hesap: farklı tekrar (1'e 3) aynı davranışta %5'i aşmaz · yalnız yargıç hatası olan soru · tek denemesi hatalı soru · yön çelişkisi · aynı parmak izi · değişmiş `mocks` · kesin kontrolü 6'dan az büyük set · %5 altı fark · 5 ve 6 farklı soru. Uç: iki parametre için ayrı ayrı başka kurum ve başka asistan, yetkisiz üye, bitmemiş koşu, aynı koşu.

**2a-ek testleri.** `changed_fields`: her tanım alanı tek tek adıyla çıkar · koleksiyon sırası fark değil · 40'tan çok fark kesilmez · parmak izi aynıysa liste boş. `definition_changes` testleri değişmeden geçer. `version_definition`: sözleşme testinde sürüm, olmayan sürüm, başka kurum (`test_assistant_facts.py`, sahte ve Postgres). `compare`: üç tabanda doğru adlar · ayrı koşularda null · yalnız kullanan kişide null, `VIEW`'de dolu · yanıtta talimat metni ve değer yok.

**2b testleri.** Yan yana koşudan sonra varsayılan çift ve rozet kendi iki kolu · bilinen her alanın karşılığı · sekiz alan için fark artık boş değil · talimatın metni kurma ve sonuç ekranında yok · `changed_settings` null ya da boşken satır yok · tahminsiz, hak yetmez, aynı ayar. · süre satırı kendi metnini yazar: "Yeni daha yavaş", "… soruda eski daha yavaş" (Aşama 1 kalite teslim bulgusu; puanın "daha iyi" metni kullanılmaz).

Sıra: 2a-ek → 2b. Şemada yalnız ekleme var; kaynak adım önce, ön yüz sonra. Sonda tek tam koşu, E2E yok. **ADR-024 ekleri** aşağıda; TL onayı bu planla birlikte istenir, 1a ve 2a'nın commit'lerine girer. 0b için ADR değişmez; ADR-044'ün kararı uygulanır.

**Ayrı bulgu (kapsam dışı):** `hisar_ro` kullanıcısı değerlendirme tablolarını okuyabiliyor görünüyor (güvenlik görüşü, veritabanında denenmedi); ayrı küçük iş.

### İzleme

| İstek / şart | Madde |
|---|---|
| Ölçüm ürünün özelliği olsun | Aşama 1, 2 |
| "sadece ölçme olsun yazma olmasın" | DAK; 0b kuru yazma |
| Denetmen bulgu 1 ve küçük 1–7 | Karar yöntemi 1, 7; yargıç ölçümü; Aşama 2; etki haritası; ADR eki. Eski koşu süre notu kalktı |
| ai-quality 1–13 | Karar yöntemi 1–9, ölçütler, maket tablosu, yargıç ölçümü |
| security 1–6 | Aşama 1 ucu; DAK; 0b; Aşama 2 |
| Onaylı maketteki "Değişen ayar" | Sürüm 3 eki |

### ADR-024 ekleri (taslak)

1. **Karar yöntemi (Aşama 1):** "İki koşu soru başına eşleştirilir ve iki yönlü kesin işaret testiyle karşılaştırılır (p < 0,05). İki koldan eşit sayıda ortak deneme alınır. Fark ayırt edilemiyorsa ürün 'fark belirsiz' der. Süre için karar yalnız yan yana koşuda yazılır. Yargıca dayanan puanda, yargıcın insanla örtüşmesi ölçülene kadar karar yazılmaz. Eşikler kurum ayarı değildir."
2. **Bağlı koşu (Aşama 2):** "Yan yana karşılaştırma iki bağlı `eval_runs` satırı ve tek iştir, günlük haktan 2 düşer; taban kol yayın kapısında sayılmaz."
