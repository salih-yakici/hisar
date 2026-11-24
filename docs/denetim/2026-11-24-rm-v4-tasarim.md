PLAN SÜRÜMÜ: `ca606a848c2f6acd59815acc96bd127cea8e4bd7` — `docs/planlar/RM.md` (sürüm 4)
KARAR: UYGUN
ÖZET: Sürüm 4 TL kararlarını (K4 "Önce always, ölçümden sonra routed", adım 5 ai-quality metni, K10 rozet routed'da), `docs/denetim/2026-11-24-rm-onaylar.md`'deki sahip onaylarını ve incelemeleri, 3. tur notunu ve reviewer'ın adım 8 bulgularını planla tutarlı biçimde işliyor. Varsayılanın `always`'e dönmesi parmak izi anlamını korur (TA emsali, ADR-043). Koşullu adım 10 için bir anayasa boşluğu kayda geçti; TL karar verir.

Ön koşullar:
- Commit iletisinde `TL onayı: 2026-11-24 — "Onaylıyorum (Önerilen)" (sürüm 4); K4 "Önce always, ölçümden sonra routed (Önerilen)", adım 5 "ai-quality metni (Önerilen)", K10 "Rozet routed'da (Önerilen)"` satırı var.
- `git diff ca606a84 -- docs/planlar/RM.md` boş.
- Önceki kayıt: `docs/denetim/2026-11-24-rm-v3-tasarim.md` (sürüm 3 @ 2ce9580d, UYGUN).

Değişikliğin denetimi (v3 → v4):
- K4 ve parmak izi (ADR-043, TA emsali): `DEFAULT_RETRIEVAL_MODE = ALWAYS`. Saklı tanımda anahtar yoksa `always`, yani bugünkü davranış. Varsayılan sözlüğe yazılmaz. Parmak izi eşitliği yeniden "aynı çalışan içerik" anlamına gelir; sürüm 1 kaydındaki önerinin sorunu ortadan kalkar ve adım 10'a taşınır.
  Bugün HEAD'de `modules/studio/contract/definition.py:53` `DEFAULT_RETRIEVAL_MODE = RetrievalMode.ROUTED`, `frontend/src/lib/openapi.json:5091` `"default": "routed"` (adım 1 @ 9181fbb7). Bunlar adım 1'in düzeltmesinde yeni commit'le değişecek; geçmiş yeniden yazılmayacak (§10). harness bu alanı henüz okumadığından commit'li hâlin davranış etkisi yok.
- Adım 5 (§11 ai-quality veto): metin ai-quality'nin önerisiyle aynı; `version: 3`, `verified: false` (ai-quality şartı a). Şart b (chat arama ve "bulunamadı" 0, doğruluk ≥ always − 0,05) adım 5'e ve Doğrulama › Ölçüm'e yazılmış. Şart c (40 senaryoluk set yok) TL açık işler notu, kapsam dışı. Sahip platform-engineer (`catalog/*.yaml`).
- Adım 3 ve 6 (§11 Yetki, §17 madde 12, ADR-095): public-api-engineer onayı adım 3'ün commit'inden önce alınmış (onay kaydı). Koşul 1 ve 2'nin docs/03 metni ve sürüm notu satırı adım 6'da aynen. Dış sözleşme testi yerine motor testlerinin tel biçimini OpenAI chunk'ı olarak çözmesi, public-api-engineer'ın kararı c ile kabul edilmiş. `waits=Waits()` önerisi adım 3 testine girmiş. `chunk_position="last"` riski adım 3'te açık risk olarak duruyor ve docs/07'ye yazılacak.
- ai-quality adım 3 şartları: (a) alındı; (b) tuzak senaryoları 4'ten en az 8'e, adım 4 veto incelemesinden önce (adım 8 › "Ayrıca"); (c) adım 10 koşulu (tuzakta uydurma always'tan fazla değil, hr-policy `refuse` ≥ 0,83).
- Adım 8 kapsamı (§10, §13; 3. tur notu): `evals/engine_bench.py`, `backend/tests/test_eval_retrieval.py`, `backend/tests/test_eval_scoring.py` dosya listesinde ve adımda. Kök test dosyaları test-engineer'ın yolu; yazanı değişikliği yapan ajan, danışma commit iletisinde (team-workflow › Testi kim yazar).
- Reviewer bulguları: YÜKSEK 1 (puanlama testleri) düzeltmenin 1. maddesinde, YÜKSEK 2 (`run_eval` modül adı kirlenmesi) 2. maddede, YÜKSEK 3 (logger `hisar.agent`, `tests/test_logging.py`) 3. maddede. ORTA ve DÜŞÜK bulgular 4–9. maddelerde ve "Ayrıca"da. Reviewer 2. tur incelemesi planlı.
- K10: rozetin yeri bir ürün kararı; anayasada karşılığı yok. ai-quality'nin şart c'si varsayılanla ilgili, rozetle değil.
- §7.10, §8, §16: yeni kısıt, teknoloji ya da yapı taşı varsayımı yok. Adım 10 tek sabit ve testleri değiştirir; ön yüzde ayrı bir varsayılan sabiti olur (öneri 1).

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt varsa): Sürüm 3 kaydı UYGUN, şartsız. Teslim kapısı notunun iki maddesi (adım 8 kapsamındaki dosyalar, test-engineer danışması) sürüm 4'te plana işlendi. Üçüncü madde (adım 4'e kadar `engine_bench` çağrısının çalışmaması) aşama içinde sürüyor.

ANAYASA BOŞLUĞU (TL karar verir; adım 1–9 için kararı etkilemez):
- Koşullu adım 10 (RM.md › Adımlar 10; "Sonra" paragrafı: "teslim kapısı (adım 1–9). Adım 10 sonradan, koşullu, kendi teslim kapısıyla"). §10 aşamayı "UYGUN kararı alan bir plan" olarak tanımlar ve teslim kapısını "aşama sonunda, push'tan önce" koyar. Aynı planın push, dağıtım ve ölçümden sonra ikinci bir teslim kapısıyla yeniden kod alması tanımlı değil. Somut sonuçları:
  (a) Adım 10'un commit'i bu kayda (`@ ca606a84`) atıf verecekse `tl_approval.py` plan dosyasının o güne kadar değişmemiş olmasını ister. Planı "tamamlandı" diye işaretlemek ya da başka bir düzenleme (emsal e51f8d1a) bu kaydı adım 10 için düşürür.
  (b) "Aynı anda tek aşama kodu" kuralı adım 10'un commit günü de geçerli: o gün başka bir aşamanın teslim kapısından geçmemiş kodu varsa adım 10 commit'i atılamaz.
  (c) Ölçüm koşulunun sağlandığını kim yazacak, belirli değil. Plan "ai-quality şartı c; TL" diyor ama kayıt biçimi tanımlı değil.
  Planın sürüm 1'deki hâli ("varsayılan kip … ayrı küçük planla güncellenir") bu boşluğu doğurmuyordu. TL iki yoldan birini seçer: adım 10'u ayrı bir plana almak ya da tek planda iki teslim kapısını yazılı istisnayla kabul etmek.

TESLİM KAPISINA NOT (bu kararı etkilemez; teslim kapısında ölçülecek):
- Sıra sapması (§10 "plan dışına çıkmak gerekirse durulur"): adım 8 (0c66dc0f) planın "adım 4 ve 5'ten sonra" sırasına aykırı olarak adım 1'den hemen sonra commit edilmiş (reviewer › Denetmene). Logger adı, log alanları ve şablon ekseni (template ile template_v2 bugün aynı metin) adım 4 ve 5'ten sonra yeniden doğrulanacak; sürüm 4 bunu not ediyor.
- Kırmızı commit (§13, §10 "testler yeşil"): reviewer ölçümüne göre 0c66dc0f sonrasında kök testlerde 7 hata var (`test_eval_scoring` ×6, `test_logging` ×1; çıkış kodu 1). Düzeltme commit'iyle yeşile dönmeli; teslim kapısında tam takım çıkış koduyla ölçülecek.
- Danışma kaydı: test-engineer danışması 0c66dc0f iletisinde yok; düzeltme commit'inde olmalı (sürüm 4 adım 8 › Test).
- ai-quality'nin adım 3 incelemesindeki 109 testlik koşu `| tail` ile zincirlenmiş, çıkış kodu okunmamış (onay kaydında kendisi yazıyor). Teslim kapısında tek başına yeniden koşulacak.

ÖNERİLER (karar etkilemez):
1. Ön yüzdeki `DEFAULT_RETRIEVAL_MODE = "always"` arka uç varsayılanının ikinci kopyası; adım 10'da ikisi ayrı commit'lerle değişecek. Kayma kalmasın diye vitest'te sabit, üretilen `openapi.json`'daki `retrieval_mode.default` değeriyle karşılaştırılsın.
2. Adım 8 yönlendirici kararını motorun log kaydından okuyor (`RouteLog`, global logger seviyesi değiştiriliyor). Deney `max_concurrency=1` ile sıralı koştuğu için bugün güvenli (`evals/experiments.py:112`). Paralel koşu açılırsa turla eşleme bozulur; bu sınır `run_retrieval.py`'de bir satırla belgelensin.
3. Durum satırında yine "TL onayı (sürüm 4): —" ve "TL'ye gösterilecek" yazıyor; onayın kanıtı commit iletisi. Boşluk (a) nedeniyle bu satır adım 10 kararı verilene kadar değiştirilmesin, ya da adım 10 ayrı plana alınsın.
4. K10 ile rozet, sunucuda henüz ölçülmemiş `routed` kipini kurum yöneticisine önerecek. Sihirbaz metni (adım 7) bu kipin ölçümle doğrulanana kadar varsayılan olmadığını söylesin. Ürün kararı TL'nin.
