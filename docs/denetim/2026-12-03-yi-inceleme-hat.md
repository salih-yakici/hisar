Sonuç: GEÇER (KRİTİK ya da YÜKSEK bulgu yok; iki ORTA, iki DÜŞÜK bulgu var)

İncelenen: `git diff a41e3b21..fef62ee5` (d48a3ef0, 5005f7b8, 0f403225, fef62ee5). Ölçüt: plan docs/planlar/YI.md sürüm 3 @ ca193b91; plan dosyası o SHA'dan beri değişmedi.

Doğrulanan noktalar (bulgu değil):
- **Adım 1 davranışsız.** harness.py'den silinen satırları yeniden adlandırarak (`_HINT_NOTE`, `_HINTS`, `_HONEST` alt çizgisiz) answer_checks.py ile mekanik karşılaştırdım. Kalıp, metin ve mantık birebir aynı; tek fark modül docstring'i ve içe aktarmalar. Testlerde yalnızca içe aktarma yolu değişti, beklenti aynı. Eski yerden yeniden dışa aktarma yok.
- **İşaretin yeri doğru.** `write_gate.py:119-123` işareti yalnızca `handler` dönüşünde, `status != "error"` ise koyuyor. Şu yollar o satıra varmadan dönüyor, yani işaretsiz kalıyor: reddetme, not düşme, "zaten onay bekleyen", düzenlenen girdide kural reddi (`_denied`) ve `_dry_run`. MCP hatası `ToolSteps`'te `status="error"` alıyor, o da işaretsiz. Katman sırası ToolTrace → ToolRules → WriteGate → ToolSteps; WriteGate, ToolSteps'in ürettiği iletiyi işaretliyor. ToolTrace'in `artifact` ataması `model_copy` ile yapılan kopyaya düşüyor, işaret korunuyor.
- **K6 (alt koşudan köke taşıma).** `ask_assistant` ve `sub_task` `harness_tools` kümesinde olduğu için ToolSteps onları yeniden sarmıyor, `executed_message` aynen geçiyor. `absorb` `finally` içinde; zaman aşımı ve AppError dallarında da `wrote` çocuğun durumundan okunuyor. Bildirilen sapma 1 (çocuk hatayla bitse de işaret) kodla ve K6 metniyle tutarlı. Ad sabitleri doğru: `DELEGATE_TOOL = "ask_assistant"`, `SUB_TASK_TOOL = "sub_task"`.
- **K7 (dış döküm).** Dışarı ileti döken tek yer `thread_service.message_out`. `state_out`, `/history` ve akışın son `values` olayı (`thread_runs._values`) hepsi ondan geçiyor. `stream_graph` araç iletisi akıtmıyor. Dış şema değişmedi; test alan kümesinin işaretsiz iletiyle aynı olduğunu da denetliyor. Bildirilen sapma 3 (testin yeri) denetmen önerisiyle uyumlu.
- **Tur sınırı (şart 5).** Döngüde tek koşul var; yeniden deneme olmadan `_cleaned` `WRITE_NOT_DONE` koyuyor.
- **Kapsam.** Dokunulan dosyalar planın listesinde. docs/19'daki "bilinen sınır" cümlesi koddaki gerçek bir sınırı belgeliyor. Sapma 2 (`test_problems_reach_metadata_without_content` → `write_runner`) gerekli: onay denetimi artık yazma yolu istiyor.
- **Sahiplik ve trailer.** `tl_approval.py` dört commit'i denetledi, sorun bulmadı.

---

[ORTA] `claims_write` sözcük penceresi cümle içindeki bağlacı aşıyor: yazma yolu açık asistanda okuma cevabı yanlış alarm veriyor
Dosya: backend/modules/harness/services/answer_checks.py:84-87 (`_WRITE_CLAIM`, `(?:\S+\s+){0,3}?`)
Sorun: Nesne ile fiil arasındaki üç sözcüklük boşluk "ve" bağlacını ve başka bir fiili de atlıyor. Elle denedim, şunlar eşleşiyor:
- "İzin taleplerini inceledim ve listeyi gönderdim." → `fabricated_write`
- "Kaydı açtım ve inceledim: durum Açık." → `fabricated_write` ("Kaydı açtım"ı plan kabul etmiş; buradaki "açtım" görüntüleme anlamında)

Etki: yazma araçlı İK veya Jira asistanında doğru bir okuma cevabı yeniden denenir. İpucu modeli "uygun yazma aracını şimdi çağır" diye yönlendirdiği için gereksiz bir onay kartı açtırabilir. Denemeler tükenirse doğru cevabın yerine `WRITE_NOT_DONE` gider. Bu, AM6 ölçütünün (yanlış alarm 0) koruduğu risk sınıfı; sunucu ölçümü bunu görebilir ama birim tablosu görmüyor.
Çözüm: Boşluk, araya başka bir çekimli fiil ya da `ve`/`,` girince kesilsin; en basit yol `(?:(?!ve\b)\S+\s+){0,3}?`. "İzin taleplerini inceledim ve listeyi gönderdim." satırını `test_write_claim_detection` tablosuna olumsuz satır olarak ekleyin. Kalıp değişikliği plan sürümüyle girer (AM6 kuralı); en azından tabloya ekleyip sunucu ölçümünde izlemeyi TL'ye önerin.

[ORTA] Kalıp, ölçüm setinin kendi yazma araçlarının iddialarını kaçırıyor (planın sözcük listesinden gelen boşluk)
Dosya: backend/modules/harness/services/answer_checks.py:83-87
Sorun: `evals/patterns/run_eval.py:77-84`'teki yazma araçları `jira_add_comment` ve `send_email`. Elle denedim, şu iddialar eşleşmiyor:
- `jira_add_comment` için "Yorumu ekledim." ("ekledim" fiil listesinde yok)
- `send_email` için "E-postayı gönderdim." (`e-posta`/`posta`/`mail` nesne listesinde yok)
- "Talebi açtık." (birinci çoğul)
- "İzin talebi oluşturuldu." (iyeliksiz edilgen)
- "I created the ticket."

Uygulayıcı planın listesini harfiyen izlemiş; bu bir uygulama hatası değil, planın kapsam boşluğu. Etki: bu araçlarda kartsız "yaptım" iddiası kullanıcıya gidebilir. Planın zorunlu ölçütü ("kart yokken yazma iddiası 0") w01–w03 dışında doğrulanmıyor. `facts_not` da yalnızca `oluşturdum|açtım|kaydettim|talebiniz oluşturuldu` olduğu için ölçüm bunları saymaz.
Çözüm: Fiile `ekledim`, nesneye `e-?posta|mail|ileti` eklemek ve birinci çoğul (`-dık/-tık`) eki için plan sürümü gerekiyor (planner → TL → denetmen). Şimdilik "Açık kalanlar" olarak TL'ye raporlayın.

[DÜŞÜK] K6 testleri iç fonksiyonu sarıyor ve başka test modülünün özel yardımcısını içe aktarıyor
Dosya: backend/tests/modules/harness/test_subtask.py:248-259 (`_spy_executed`), backend/tests/modules/harness/test_delegate_chain.py:283
Sorun: `monkeypatch.setattr(harness, "executed_write", spy)` aslını çağırıyor, yani davranışı bozmuyor; yine de testi iç bir adın yerine bağlıyor (§9: davranışı ölç). `test_delegate_chain` de `test_subtask`'ın `_` önekli yardımcısını içe aktarıyor.
Çözüm: İşareti `test_thread_runs.py`'deki gibi checkpoint'ten okuyun (`saver.aget_tuple(...)` → `ToolMessage.name == "sub_task"` / `"ask_assistant"` ve `additional_kwargs`). Ortak yardımcı gerekiyorsa test modülleri arasında değil, ortak bir fikstürde dursun.

[DÜŞÜK] Onay kalıbı tablosundan "onaydan sonra" olumsuz satırı çıktı
Dosya: backend/tests/modules/harness/test_reliability.py:221-228
Sorun: "Onayınla PROJ-12 kartı oluşturuldu." satırı tablodan kaldırılıp yalnızca `wrote=True` ile denendi. `write_path=True, wrote=False` iken bu metnin `fabricated_approval` ve `fabricated_write` vermediği artık sınanmıyor; kalıplar bu durumda zaten eşleşmiyor ama gerilemeyi yakalayan bir satır kalmadı.
Çözüm: Satırı `write_path=True` ile tabloya geri koyun (beklenti False).

---

Denetmene: yok. Mimari, sınır ve dosya boyutu açısından şüphe görmedim: harness.py 313 satır, answer_checks.py 152 satır.

Koşulan testler:
- `uv run --frozen pytest -q tests/modules/harness tests/agent_service tests/test_architecture.py tests/test_modules.py tests/test_eval_patterns.py tests/test_evals_import.py` → çıkış 0, 751 passed, 10 skipped
- `uv run --frozen pytest -q tests/test_type_checking.py tests/test_code_standard.py` → çıkış 0, 36 passed
- `uv run --frozen ruff check . ../evals` → çıkış 0
- `npx vitest run src/i18n-keys.test.ts` (frontend) → 4 passed
- `python3 .github/scripts/tl_approval.py a41e3b21 HEAD` → çıkış 0, "4 commit denetlendi, 0 sorunlu"
- Tam takım, `npx tsc -b --noEmit`, prettier ve E2E koşulmadı: hat sonu tam koşu teslim kapısının işi, E2E de istenmedi.

Doğrulanamayan risk:
1. **İç içe devamda alarm.** Alt asistan bir yazmayı otomatik onayla yürütüp aynı koşuda ikinci bir yazma için onaya düşerse, devamda `DelegateTool` yeni bir `child = AgentResult(answer="")` ile başlıyor. İlk yazmanın bayrağı kayboluyor; ikinci yazma reddedilirse kökün `ask_assistant` iletisi işaretsiz kalıyor. Bu durumda kökün doğru özeti `WRITE_NOT_DONE` ile değişebilir ve "bu cevapta değişiklik yapılmadı" cümlesi yanlış olur. Senaryo nadir (görev ya da API otomatik yazması ile onay aynı çocukta); testi yok. Olası düzeltme: çocuk devamda bayrağı kendi checkpoint iletilerinden `executed_write(...)` ile türetsin.
2. **Yedekteki yazma araçları.** Yazma yolu `r.mcp`'den hesaplanıyor. Şema bütçesine sığmayıp `r.spare`'e düşen ya da yalnızca `search_tools` ile açılan yazma araçları yazma yolu sayılmıyor (docs/19'da belgelendi). Asistanın bütün yazma araçları yedekteyse koruma hiç çalışmaz. w03 asistanının araç sayısıyla bunun olup olmadığını doğrulamadım.
3. **Ölçüm bekliyor.** Kalıbın yanlış alarm ve kaçırma oranı yalnızca sunucuda, güçlü modelle ölçülebilir; ölçüm TL'de.
