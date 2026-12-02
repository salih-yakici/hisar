PLAN SÜRÜMÜ: `3b74e026f44a3d5b50a02ca6f44b3dc81c18b858` — `docs/planlar/AKK.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Sürüm 5'in etki haritasını HEAD'de (3b74e026) yeniden ölçtüm; AKT'nin eklediği satırlar dahil eksik tüketici yok. Adım 7'nin kalanı AKT'nin verdict yapısının üstüne ekleme olarak oturuyor ve onunla çakışmıyor. Geçmiş commit'lerde iki sapma var, ikisi de karar etkilemiyor. Birincisi 5a'da: kurulum hatasında motor artık kapanıyor; bölmenin en yalın davranış koruyan biçiminin zorunlu sonucu olduğu için kabul edilebilir, gerekçesi aşağıda. İkincisi adım sırası; plana kaydedilmiş.

BULGULAR (önem sırasıyla):
Yok.

Ölçümler ve değerlendirme:

1. Etki haritası (AKT sonrası satırlar, `git grep` ile HEAD'de ölçüldü):
   - Log olayı satırı (eski 133):
     - `RouteLog` iki olayı ayrı alanlara okuyor (`evals/patterns/run_retrieval.py:110–129`): `ROUTE_EVENT` → `last`, `GUARD_EVENT` → `guard`.
     - `GUARD_EVENT = "agent.grounding_route"` (`evals/retrieval_scoring.py:16`); ürün logu `retrieval_router.py:106`.
     - Başka tüketiciler: `retrieval_report.py:11,48,53`, `scenarios_retrieval.yaml:54`, `test_eval_retrieval_guard.py:46,51,102`.
     - Hepsi AKT'ye ait ve değişmiyor. Satır doğru.
   - Beş şablon satırı (eski 140): `run_retrieval.py:90–92` (şablondan talimat ve sürüm okur) ve `:159–162` (başlıkta sürüm basar). Atıf doğru.
   - K5 satırı (eski 147): `verdicts` `retrieval_scoring.py:141–174`; sohbet döngüsü :149–155 yalnızca auto / routed üzerinde dönüyor; `_guard_verdict(acc["guard_no_max"], scoped)` :173'te. `accept` `scenarios_retrieval.yaml:47–54`. Atıflar doğru.
     - Verdict tüketicileri: `test_eval_retrieval.py:206–244` ve `test_eval_retrieval_guard.py:78` sonuçlara etikete göre erişiyor (`{label: ok}`, `next(… if v[0] == LABEL)`); `retrieval_report.py:125` listeyi olduğu gibi basıyor. Yeni bir `always: sohbette sabit bulunamadı ≤ 0%` satırı bunların hiçbirini kırmaz.
   - K3 bağlama testi satırı:
     - Planın adını verdiği yardımcılar var: `guard_state` (`test_retrieval_router.py:134`), `router` (:48), `Gateway` (:28), `ASK` (:52). Emsal test `test_eval_retrieval.py:175`.
     - `RetrievalRouter.needs_documents` (`retrieval_router.py:92–107`) koşul tutunca `decide` çağırıp `agent.grounding_route` logunu yazıyor. `guard_state()` bu koşulu kuruyor: always, `prefetched`, tek ön arama adımı, kaynak yok.
     - Beklenen sonuç (`handler.guard == {"search": False, "reason": "model"}`, `handler.last is None`) `RouteLog.emit` ile tutarlı. Ürün log adı değişirse test kırmızıya döner; AKT hat sonundaki DÜŞÜK-3 böylece kapanır.

2. Adım 7 kalanı AKT ile çakışmıyor:
   - (a) K5, sohbet döngüsüne always için yalnızca `not_found` ölçütünü ekliyor; `searched` ölçütü always'e bilinçli olarak uygulanmıyor. Etiket var olan `f"{mode}: {label}"` biçiminde. `_guard_verdict`, `guard_no_max` ve `test_eval_retrieval_guard.py` değişmiyor.
   - İki ölçüt birbirini tamamlıyor:
     - `guard_no_max`: fact / follow / trap turlarında bekçi HAYIR = 0.
     - K5: sohbet turlarında sabit "bulunamadı" = 0.
     - Bekçi sohbette HAYIR demeli, bilgi turlarında dememeli.
   - Sahiplik: `evals/` ai-quality'nin. Kök test dosyasına (`backend/tests/test_eval_retrieval.py`) kendi değişikliğinin testini yazması, adım 7'nin önceki kısmıyla aynı emsal.
   - Hedefli komut AKT'nin test dosyasını da içeriyor.

3. 5a sapması (commit 9c325537), §4.2.12 değerlendirmesi:
   - Diff tek dosya (`git show --stat`: `wiring/eval_setup.py` +15/−4); test değişmedi.
   - Fark yalnızca bir hata yolunda: `_opened` kaynakları açarken iç `try`'dan önce hata alırsa (`load_defaults`, `durable.make_client`, `redis_from_url`, `S3Bucket`), dış `finally` artık `engine.dispose()` çalıştırıyor. Önceden motor sızıyordu. İstisnanın kendisi aynen yayılıyor.
   - Normal yolda ve gövde içi hatada kapatma sırası (kova, Redis, DBOS, en sonda motor) ve "kurum yoksa `None`" dönüşü değişmedi.
   - Kabul gerekçesi: plan 3. turda "motor en sonda kapanır" sırasının korunmasını şart koşmuştu. Bu sırayı korurken eski sızıntıyı da korumak, motorun kapatılıp kapatılmayacağını taşıyan bir bayrak ya da elle `__aenter__` gerektirirdi. Yani yalnızca bir kusuru taşımak için yeni kod yazmak olurdu; bu da §1.1 madde 3 ve §4.2.2 sınırına girer. Fark bu yüzden bölmenin en yalın davranış koruyan biçiminin zorunlu sonucu sayılır, ayrıca yazılmış bir düzeltme sayılmaz.
   - Commit iletisinde ve plan › Yapılanlar'da açıkça yazılı. TL bunu sürüm 5 onayıyla gördü.
   - Teslim kapısında `--color-moved` ile taşınan gövdenin değişmediği gösterilecek (adım 5a notu).
   - Küçük bir ek fark: `get_ops_settings()` çağrısı motor kurulumundan ve kurum aramasından sonraya kaydı. Bu bir ayar okuması, davranış etkisi yok.

4. Adım sırası: plan 1 → 2 → 3 → … → 7 diyordu; gerçekleşen 1 → 3 → 2 → 6 → 4 → 5a → 5b → 7. Sıra gerekçesindeki bağımlılıklar tuttu: 1, 2 ve 3'ten önce; docs/03 için 1 → 4 → 5; docs/07 için 3 → 5; 5b, 7'den önce. 6 (Makefile öneki) 5b'den önce geldi, ama `eval-mode`'u tüketen 7 en sonda. İlgili commit'lerde `Yönetici kararı:` satırı yok. Sürüm 5 Yapılanlar tablosu sırayı gerekçesiyle kaydediyor ve TL onayladı; karar etkilemez.

ÖNERİLER (karar etkilemez):
- K6 tablosundaki hr-policy satırı "blok güncellenir (platform-engineer, ai-quality onayı)" diyor; şart tablosu ise "dosya değişikliği yok" diyor. Ölçüm teslimden sonra sunucuda yapılacağı için `catalog/hr-policy.yaml` rozet / `evaluation` güncellemesi bu aşamanın teslim kapsamında değil. Güncelleme ayrı bir plan olur (Tasarım §6: "düzeltme ayrı plan"). Teslimde bu satır eksik iş sayılmamalı. Bir sonraki plan sürümünde cümle bu anlamda netleştirilebilir.
- Adım 7 kalanının commit iletisi `Denetim:` satırında bu kaydı ve `@ 3b74e026` SHA'sını göstermeli. Önceki adımlar sürüm 4 kaydına bağlı kalır; `tl_approval.py` her commit'i kendi atıf SHA'sından o commit'e kadar denetliyor.

Koşulan ölçümler:
- Plan ve geçmiş: `git diff 77fb6c4e 3b74e026 -- docs/planlar/AKK.md`; `git log 77fb6c4e..3b74e026`.
- Etki haritası araması: `git grep` ile `grounding_route`, `GUARD_EVENT`, `ROUTE_EVENT`, `chat_not_found_max`, `guard_no_max`, `_guard_verdict` ve `verdicts(` arandı.
- Okunanlar:
  - `retrieval_scoring.py:127–174`
  - `run_retrieval.py:88–93, 108–129, 157–163`
  - `scenarios_retrieval.yaml:47–54`
  - `retrieval_router.py:92–107`
  - `test_retrieval_router.py:28–52, 130–145`
  - `test_eval_retrieval.py:174–244`
  - `test_eval_retrieval_guard.py:78–93`
- 5a: `git show 9c325537` (diff ve stat); `docs/denetim/2026-12-02-akk-ai-quality-katalog.md`.
- Kod yazılmadı, git durumu değişmedi.

İlgili dosyalar:
/Users/salihyakici/Documents/hisar/docs/planlar/AKK.md
/Users/salihyakici/Documents/hisar/evals/retrieval_scoring.py
/Users/salihyakici/Documents/hisar/evals/patterns/run_retrieval.py
/Users/salihyakici/Documents/hisar/evals/patterns/scenarios_retrieval.yaml
/Users/salihyakici/Documents/hisar/backend/modules/harness/services/retrieval_router.py
/Users/salihyakici/Documents/hisar/backend/tests/test_eval_retrieval.py
/Users/salihyakici/Documents/hisar/backend/tests/test_eval_retrieval_guard.py
/Users/salihyakici/Documents/hisar/backend/tests/modules/harness/test_retrieval_router.py
/Users/salihyakici/Documents/hisar/backend/apps/ops_api/wiring/eval_setup.py
/Users/salihyakici/Documents/hisar/docs/denetim/2026-12-02-akk-ai-quality-katalog.md
