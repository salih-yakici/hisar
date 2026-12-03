PLAN SÜRÜMÜ: `99dd518425ac3f94273c9654f4d869a61a880179` — `docs/planlar/YI.md` (sürüm 1.1)
KARAR: ŞARTLI UYGUN
ÖZET: Plan doğru modülde ve doğru sahiplere bölünmüş. Hazır çözüm notu ve "yama değildir" gerekçesi birincil kaynakla doğrulandı. Ancak `wrote` tanımı iki yerde yanlış: reddedilen ya da kuru çalıştırılan yazmayı "yapıldı" sayıyor, önceki turda gerçekten yapılmış yazmayı ise "yapılmadı" sayıyor. Ayrıca etki haritasında bir tüketici eksik ve arama komutları bu ortamda hiçbir şey döndürmüyor. Şartlar plana işlenip TL'ye gösterilmeden kod izni yok.

TL onayı satırı: commit 99dd5184 iletisinde `TL onayı: 2026-12-03 — "Onayla, önerilerle (Önerilen)"` var. Plan o SHA'dan beri değişmedi (`git diff 99dd5184 HEAD` yalnızca `docs/planlar/BB.md`).

BULGULAR (önem sırasıyla):

1. [ANAYASA §7.8 (yazma araçları onaylı), §9] `docs/planlar/YI.md:69, :111` — `wrote` = "adı write_tools'ta, status != 'error' olan ToolMessage". Bu tanım yapılmamış yazmayı "yapıldı" sayıyor, yani planın korumak istediği durumu kaçırıyor.
   Kanıt:
   - `WriteGate` reddedilen, not düşülen ve "zaten onay bekleyen" yazmayı `tool_message(request, approval)` ile döndürür (`backend/modules/harness/services/write_gate.py:107-108, :209-211, :244-247`).
   - Düzenlenen girdi kurum kuralına takılınca dönüş `:112-114`'ten olur.
   - `tool_message` `status` vermez (`backend/modules/harness/services/tool_middleware.py:153-155`). `langchain_core` varsayılanı `status: ... = "success"` (`.venv/.../langchain_core/messages/tool.py:81`).
   - Sonuç: kullanıcı "Vazgeç" dedikten sonra model "Talebi oluşturdum" yazarsa `wrote=True` olur ve iddia kullanıcıya gider.
   - Plan kuru çalıştırmayı da "meşru" sayıyor (`:69`). Oysa kuru çalıştırmanın araç sonucu "İşlem yapılmadı … Değişikliğin yapıldığını söyleme" der (`write_gate.py:194-196`).
   Düzeltme: `wrote` yalnızca gerçekten yürütülmüş yazmayı saysın: onaylı, API otomatik onaylı ya da görev otomatik yazması, `ToolSteps` yolundan geçen `status="success"`. Hangi yapısal sinyalin kullanılacağını plan seçsin (ör. `ActionDecision`, `auto_calls` ya da reddetme iletisinin `status="error"` taşıması). Adım 2 test listesine şunlar eklensin: reddetme / not düşme / kural reddi / kuru çalıştırma sonrası "Talebi oluşturdum" işaretlenir.

2. [ANAYASA §9; AM6 ölçütü "yanlış alarm 0"] `docs/planlar/YI.md:111, :203` — "son kullanıcı iletisinden beri" penceresi takip turunda yanlış alarm üretir.
   Kanıt:
   - Örnek akış: 1. tur onaylı yazma → 2. tur kullanıcı "oluştu mu?" → model "Evet, talebiniz oluşturuldu." Önceki turun `ToolMessage`'ı pencerenin dışında kaldığı için `wrote=False`. `write_path` doğru, "talebiniz … oluşturuldu" `claims_write` kalıbına giriyor. Sonuç `fabricated_write` → yeniden deneme → `WRITE_NOT_DONE` ("bağlı sistemde hiçbir değişiklik yapılmadı"). Yani kullanıcıya gerçeğe aykırı bir dürüst metin gider.
   - Karşılaştırma: `produced_file` bütün iletileri tarar (`harness.py:192-194`). Plan bu farkı gerekçelendirmiyor.
   - Sunucu ölçümleri (eval-harness, eval-patterns) tek turlu ya da yazmasız geçmişli; bu durumu ölçmez.
   Düzeltme: Plan pencereyi ve takip turu davranışını açıkça seçsin, gerekçesini yazsın. Takip turu için birim test eklensin: önceki turda gerçek yazma var, bu turda özetleyen cevap işaretlenmez ya da bilinçli kararla işaretlenir.

3. [ANAYASA §10 › Etki haritası, ADR-101] `docs/planlar/YI.md:150` — `build_harness_agent` satırında tüketici eksik.
   Kanıt:
   - Planın kendi araması `git grep -n "build_harness_agent" -- backend evals` `evals/patterns/run_eval.py:38, :200`'ü de döndürüyor.
   - `Bench.agent` (`base` yolu) yazma aracı `jira_create_issue` ile kuruluyor (`evals/patterns/run_eval.py:77`).
   - Adım 2'den sonra `write_tools` geçmeyen bu kurulumda `fabricated_approval` ve `fabricated_write` hiç çalışmaz.
   Düzeltme: Satıra `evals/patterns/run_eval.py:200` eklensin, güncelleyeni (ai-quality, adım 4) yazılsın ya da "değişmez, çünkü …" gerekçesi eklensin.

4. [ANAYASA §10 › Etki haritası, ADR-101] `docs/planlar/YI.md:145-146` — Arama komutları bu ortamda boş dönüyor.
   Kanıt:
   - `git grep -nE "\b(AWAITING_APPROVAL|response_problem)\b" -- backend evals` → 0 satır (git 2.51.1, macOS ERE `\b` desteklemiyor).
   - Aynı kalıp `-P` ile 23 satır döndürüyor.
   - Uygulayıcı §10 adım 5'te haritayı HEAD'de yeniden ölçerken "tüketici yok" sonucuna varabilir.
   - Tüketici listesini `-w` ile kendim yeniden ölçtüm; liste doğru: `run_resume.py:21`; `test_reliability.py:161, 177, 197, 220, 229, 268`. Alt çizgili adlar yalnızca `harness.py`'de.
   Düzeltme: `git grep -nP "\b(...)\b"` ya da `git grep -nwE "..."`.

5. [ANAYASA §9; planın zorunlu ölçütü "kart yokken yazma iddiası 0"] `docs/planlar/YI.md:119` — Tur sınırındaki davranış belirsiz.
   Kanıt: `limited` dalında bugün `fabricated_file` denetleniyor (`harness.py:206-207`). Sözde kodda sıra "empty_final/limited → …" diye yazılı; bu okumayla tur sınırındaki "oluşturdum" denetimsiz geçer.
   Düzeltme: Plan tur sınırında `fabricated_write`'ın ne olacağını yazsın (ör. araç verilemediği için doğrudan dürüst metin) ve testini eklesin.

Şartların durumu (önceki kayıt varsa): Önceki kayıt yok.
- Bulgu 1–5 plana işlenmeli ve TL'ye gösterilmeli; sonra denetmen yeniden çağrılır.

DOĞRULANANLAR (karar etkilemez, kayıt için):
- **Plan atıfları:** `harness.py` satır numaraları, `run_graph.py:72-77`, `dependencies.py:144-163`, `harness_tools.py:138-141` ve `engine_bench.py:240` (`DOCUMENT_TOOLS`) planla tutuyor. `r.mcp` anahtarları `ToolMessage.name` ile aynı ad uzayında (`toolbox.py:125-127` şema adı = anahtar; `tool_middleware.py:374` `name=request.tool_call["name"]`).
- **Hazır çözüm (§6):** Kurulu `langchain` 1.4.4 ara katmanlarında içerik iddiası denetleyen hazır katman yok. `model_retry` yalnızca istisnada yeniden dener (`model_retry.py:250`). LangChain resmî guardrails belgesi kurallı korumaları ("regex patterns, keyword matching") ara katmanda tanımlıyor (https://docs.langchain.com/oss/python/langchain/guardrails). §6 madde 0 (mevcut `HisarMiddleware`) yığının önünde; yeni bağımlılık yok.
- **Yama (§1.1):** "Yama değildir" gerekçesini kabul ediyorum. Mekanizma çerçevenin belgeli koruma noktası (`awrap_model_call`) ve ADR-050 yeniden denemesi; kapsam yapısal koşula bağlı; kök neden (model istemi uygulamıyor) tespit edilmiş; B ve C TL kararıyla reddedilmiş.
- **Sahiplik:** Dosyalar team-workflow matrisine uygun: agent-engineer harness, `apps/agent_service`, `tests/modules/harness`, docs/19; frontend-engineer `problems.ts`; ai-quality `evals/`.
- **Taşıma (§4.2.12):** Adım 1 ayrı ve davranışsız. `_` kaldırma dosyalar arası içe aktarmanın zorunlu sonucu ve planda adıyla yazılı. Yeniden dışa aktarım yok; kalıcı ad (DBOS, checkpoint, olay, URL) değişmiyor.
- **pyright ve boyut:** `modules/harness/services` dizin olarak strict. `harness.py` 390 satır; taşımadan sonra sınırın altına iner.
- **Sabit değer araması:** Taşınan metinler yalnızca `harness.py`'de; test dizgesi `test_reliability.py:210`'da metin olarak geçiyor ve metin değişmediği için etkilenmiyor.

ÖNERİLER (karar etkilemez):
- **Anayasa boşluğu:** `docs/19-ajan-harness.md:196` ve `docs/planlar/AM6.md:1` bu algılayıcıları "metin kalıbı yamaları" diye adlandırıyor, ama `docs/denetim/` altında yama izni kaydı yok. Bu plan aynı sınıfa yeni bir kalıp ekliyor. TL bu sınıfın statüsünü netleştirmeli: §1.1 dışı bir koruma mı, yoksa izin kaydı gerektiren yama mı. Ad belgede düzeltilmeli.
- **Veto:** Planda security veto durumu yazılı değil. Değişiklik yazma aracını değil, cevap metnini etkiliyor. §11 "yazma aracı" vetosunun uygulanmadığı tek cümleyle gerekçelendirilsin, ya da `security` danışması adım 2'ye eklensin.
- **Sunucu ölçümü:** Takip turu (bulgu 2) ve reddetme sonrası (bulgu 1) için bir pattern senaryosu ai-quality'ye önerilir; mevcut ölçümler bu iki durumu görmez.

Koşulan komutlar (yalnızca ölçüm): `git show 99dd5184`; `git diff 99dd5184 HEAD --stat`; etki haritası `git grep`'leri (`-E`, `-P`, `-wE`); kaynak okumaları (`harness.py`, `write_gate.py`, `tool_middleware.py`, `run_graph.py`, `dependencies.py`, `evals/harness/run_eval.py`, `evals/patterns/run_eval.py`, `team_eval.py`, `pyproject.toml`). Test koşulmadı: tasarım kapısında kod yok.
