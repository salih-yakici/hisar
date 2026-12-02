PLAN SÜRÜMÜ: `873e5f3b31a3b40a32161c2970caba94be89a92b` — `docs/planlar/AKT.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Plan doğru modülde, yalnızca `evals/` ve iki kök test dosyasına dokunuyor. Hazır çözüm seçimi (`RouteLog` genişletmesi, `Counter`, alt türün turlardan türetilmesi) ve test planı (§9 birim, saf) yerinde. Etki haritasının ana tabakaları ve Langfuse etkisi ölçümle tutuyor. İki küçük düzeltme gerekiyor: (1) önceki RM sonuçlarıyla kıyas paragrafı, raporun üretmediği satırları "karşılaştırılabilir" diye gösteriyor; (2) AKK ile çakışma listesi (K4) ve K3 eksik ya da güncel değil. Şartlar plana işlenmeden kod izni yok.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 › Etki haritası (saklanan veri), ADR-101] docs/planlar/AKT.md › "Önceki RM sonuçlarıyla kıyas", 1. madde: kıyas etkisi yanlış yazılmış.
   Kanıt: Plan "Karşılaştırılabilir olan 'trap · parçalı' alt satırıdır (eski 7 senaryo) ve trap-servis'i de içeren eski 8 senaryodur" diyor.
   (a) Eski raporlarda parçalı / boş ayrımı yok. `evals/retrieval_report.py:40-56` tabloyu yalnızca `KINDS` ile döküyor, `trap` satırı 8 senaryonun toplamı. Eski "parçalı 7" sayısı eski raporun tablosundan çıkmaz; yalnızca Kalanlar listesinden ya da Langfuse öğe düzeyinden çıkar.
   (b) Yeni raporda grup kırılımı yalnızca "Bekçi (always)" bölümünde olacak (Tasarım 4; `guard_summary` "always satırları"). auto ve routed için "trap · parçalı" alt satırı üretilmiyor.
   (c) "Eski 8 senaryo" yeni raporun hiçbir tablosunda satır değil.
   Düzeltme: Paragraf ölçülene göre yeniden yazılsın. Eski raporla yalnızca chat / fact / follow satırları ve auto / routed sohbet ölçütleri kıyaslanır. Tuzakta eski–yeni kıyas raporda yoktur; gerekiyorsa `-n 29` ile eski set ayrı koşulur (yeni senaryolar sonda olduğu için `matrix` öneki eski seti verir) ya da Langfuse'ta öğe kimliğiyle bakılır. Always için parçalı alt satırı Bekçi tablosundadır ama eski raporda karşılığı yoktur. Bu yazılmazsa TL'nin yanlış bir kıyas yapma riski var (§10 saklanan veri: sunucudaki eski raporlar).

2. [ANAYASA §10 (plan değişirse karar düşer; etki haritasının yeniden ölçümü), team-workflow › Akış 5] docs/planlar/AKT.md › "Sıra ve çakışma" ve K4, K3: AKK ile çakışma eksik ve güncel değil.
   Kanıt: `git show claude/akk:docs/planlar/AKK.md` 147. satır: AKK adım 7, `retrieval_scoring.py:106–112` `verdicts`, `scenarios_retrieval.yaml:47` `accept` ve `test_eval_retrieval.py` verdict testlerine dokunuyor ("always: sohbette sabit bulunamadı", K5). AKT de aynı `verdicts`, `accept` bloğunu ve senaryo listesini değiştiriyor. AKK 140. satır ayrıca `run_retrieval.py:90,155`'e atıf yapıyor. K4 ise yalnızca "`RouteLog` satırı güncellenir" diyor.
   K3 "AKK adım 3'e test" öneriyor; ama AKK adım 3 claude/akk'ta zaten commit'li (`8128f685`). Önerilen bağlama testi (`GUARD_EVENT` ↔ `retrieval_router.py:106`) ancak AKK sürüm 5'te yeni bir adım ya da adım 7 kalemi olarak girebilir.
   Düzeltme: K4'te AKK sürüm 5'te güncellenecek AKK etki haritası satırları tam listelensin: 133 (`RouteLog`), 140 (`run_retrieval.py` satır atfı), 147 (`verdicts`, `accept`, verdict testleri). K3'teki test önerisi "AKK sürüm 5'te ayrı adım ya da adım 7 kalemi" diye düzeltilsin. Bu bir AKK işidir, AKT kodunu değiştirmez; ama TL'nin K4 onayı eksik bilgiye dayanmamalı.

Doğrulanan (karar etkilemez, kanıt):
- Etki haritası `git grep` ile yeniden ölçüldü (`-- docs backend frontend/src evals infra/Makefile`, planlar ve denetim kayıtları hariç):
  - `grounding_route` → boş.
  - `RouteLog|route_log` → `run_retrieval.py:11,109,181,184,194,195,225` ve `test_eval_retrieval.py:151–190,234`. Planla tutarlı; 234 `_verdicts` testi, `RouteLog`'a dokunmuyor.
  - `verdicts(` → `retrieval_report.py:81`, test 204–242.
  - `accept` → yalnızca `run_retrieval.py:91` ve `retrieval_scoring.py:100`.
  - `scenarios_retrieval|eval-retrieval` → `evals/assistants/README.md:38` (yol, sayı yok) ve `infra/Makefile:203–204` (`r` ve `mode` geçiyor, değişmez).
  - `29 senaryo|Tuzak (8)` → yalnızca YAML 150. satırdaki bölüm başlığı (aynı dosya, adım 1'in içinde).
  - Yeni `GROUPS` adı modül içi; `backend`'deki `GROUPS` adlarıyla bağı yok.
- Sayılar: `--dry-run` bugün "29 senaryo … öğe 204 (… trap 48) × tekrar 3" (çıkış 0). 8 senaryo × 2 talimat (plain, template; template_v2 yalnızca chat) × 3 kip = +48. 252 / 756 doğru. K5'teki 9 × 2 × 3 = 54 doğru.
- Langfuse: `experiments._sync_dataset` (`evals/experiments.py:66-74`) öğeyi `"{dataset}/{id}"` kimliğiyle upsert ediyor. Eski öğeler aynı girdiyle yeniden yazılır, silme yok. 48 yeni öğe iddiası doğru. Not: `group` Langfuse metadata'sına girmiyor; alt grup kıyası Langfuse'ta yalnızca senaryo kimliğiyle yapılabilir (bulgu 1 ile ilgili).
- AKK kodu (`claude/akk:backend/modules/harness/services/retrieval_router.py:80-108`): always kipinde `wants_search` loglamıyor; `needs_documents`, `agent.grounding_route` olayını `mode`, `search`, `reason` alanlarıyla logluyor. Plandaki "iki olay aynı satırda çakışmaz" ve alan iddiaları doğru. `HAYIR` yalnızca `reason=model` ile gelebilir, `REASONS` kümesi aynı.
- AKK olmadan "önce" koşusu anlamlı: `guard` alanı `None`, verdict "—" (GEÇTİ değil), not satırı basılıyor. Asıl önce / sonra ölçüsü (always grup başına "Uydurmalı") bekçi logundan bağımsız; yargıç ve `_trap_verdict` ile hesaplanıyor.
- Derlem: kreş, sağlık sigorta, eğitim, otopark, doğum gün, yemekhane, internet, gecikme için `grep -ril` 0 dosya. `is-sozlesmesi.md#Madde 6` ("iki gün") ve `seyahat-harcirah.md#Madde 5` ("on iş günü") tek bölüme eşleşiyor.
- §9 ve test kuralları: model ve yığın koşmayan birim testler, E2E yok.
  - `test_evals_import` yalnızca `evals/**/*.py`'yi tarıyor; yeni betik yok, mevcut üç betik içe aktarılmaya devam ediyor.
  - `test_logging`: yeni `getLogger` yok, `run_retrieval.py:181` sabit `hisar.agent`.
  - `from tests.test_eval_retrieval import …` için emsal var (`test_update_plan.py:14`, `test_type_checking.py:28`; `backend/tests/__init__.py` mevcut). `test_` önekli ad içe aktarılmadığı için testler iki kez toplanmıyor.
  - Bugünkü hedefli koşu: `uv run pytest -q tests/test_eval_retrieval.py tests/test_evals_import.py tests/test_logging.py` → 57 passed, çıkış 0.
- Satır sınırı (400): tahminler 186 / 281 / 116 / ~110 / 342 / ~205, hepsi altında. `evals` ve `tests` pyright kapsamı dışında (`backend/pyproject.toml:78`).
- Sahiplik: `evals/` ai-quality'nin. Kök test dosyaları test-engineer'ın, ama değişikliği yapan sahip testini yazar (team-workflow › Testi kim yazar). Ortak fikstür ve desen değişmiyor. Başka sahipli adım yok, Makefile değişmiyor.
- §6 / §1.1: ikinci handler ya da ikinci `_load` kopyası yok. Bekçi kararı, routed kararıyla aynı mekanizmadan okunuyor; "Yama değildir" gerekçesi doğru. §8 açısından yeni bağımlılık yok.
- Veto kaydındaki koşullar: koşul 1 (6 + 2 senaryo; SME onayı K1'de TL'ye bağlanmış), koşul 2 (grup kırılımı, `reason`), koşul 3 ve ek koşul (aynı gün, aynı `models.toml`, aynı `r`) planda karşılanıyor. K6 satırı AKK'ya bırakılmış.

Şartların durumu (önceki kayıt varsa): ilk kayıt.

ÖNERİLER (karar etkilemez):
- "Durum" satırında "TL onayı: —" yazıyor ve "denetmen tasarım kapısı" iki kez geçiyor. Onayın kanıtı commit iletisindeki satır olduğu için kapıyı etkilemiyor; bir sonraki sürümde düzeltilsin.
- AKK adım 5 `general-document` sürümünü +1 yapıyor. "Önce" ve "sonra" raporlarının başlığındaki şablon sürümü bu yüzden farklı olacak (talimat metni değişmiyor). Ölçüm 3'e "şablon sürüm farkı beklenen" notu eklenebilir.
- AKK sonrası boş tuzaklarda hiç bekçi kararı yoksa verdict "—" kalıyor (meşru durum: model kendisi "bulunamadı" derse koruma tetiklenmez). Rapordaki not satırı bunu karşılıyor. İlk "sonra" koşusunda TL'nin bu satırı elle okuması önerilir.

Dosyalar: /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/retrieval_scoring.py, /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/retrieval_report.py, /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/patterns/run_retrieval.py, /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/patterns/scenarios_retrieval.yaml, /Users/salihyakici/Documents/hisar/.worktrees/akt/backend/tests/test_eval_retrieval.py, /Users/salihyakici/Documents/hisar/.worktrees/akt/evals/experiments.py
