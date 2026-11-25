# Asistan şablonu değerlendirmesi

Ürün katmanı (H19, ADR-058): müşterinin yolundan, çalışan yığının genel API'siyle ölçer; iç koda import yok
(`tests/test_architecture.py`). Her şablonun bir senaryo seti var: `evals/assistants/<şablon>.yaml` — en az 40
senaryo (docs/07 › Değerlendirme).

**Kurulum (bir kez, operatör):** `make eval-setup s=<kurum> t=<şablon>` (infra/). Seçilen kurumda portalın kendi
servisleriyle `eval-<şablon>` koleksiyonunu açar, `evals/search/corpus` derlemini yükler ve indekslenmesini bekler,
şablondan asistanı kurup yayınlar, aynı adla bir API anahtarı üretir. Anahtar bir kez gösterilir → `infra/.env`
`EVAL_API_KEY`. Tekrar çalıştırılırsa var olanı kullanır (aynı içerik yeni sürüm açmaz); `new=1` anahtarı yeniden
üretir, `rm=1` hepsini siler. Kurum için ayrı bir iç kurum önerilir; yayın kuralları ve dört göz orada da geçerlidir.

**Ölçüm:** `make eval-assistant t=<şablon> [n=5]` — her senaryo `POST /v1/chat/completions`
(model `assistant:eval-<şablon>`). Cevap, kaynaklar, adımlar ve "bulunamadı" işareti yanıtın `metadata`'sından.
Harcama kurumun takımına yazılır. (Agent Protocol uçları dışarı açılınca — H20 — aynı ölçüm oradan da yapılabilir.)

**Puanlama deterministik** — aynı yerel model hem cevaplayıp hem yargıç olamaz:

| Alan | Anlamı |
|---|---|
| `expect` | Her satır bir grup; gruptan en az bir seçenek cevapta geçmeli (küçük harf, binlik ayırıcısız) |
| `cite` | Cevapta `[n]` ile atıf yapılan kaynaklardan birinin başlığı bunu içermeli |
| `refuse` | Kapsam dışı: "bulunamadı / düzenlenmemiş" demeli; `expect_not`taki uydurmayı söylememeli |
| `kind` | `fact`, `calc`, `refuse`, `escalate`, `chat` — raporda kırılım |

**Arama ölçütü (RM):** `fact`, `calc` ve `refuse`'da adımlarda doküman araması ya da okuması (`search_documents`,
`get_document`) olmalı; aramadan verilen cevap kusurdur (rapor satırı "Aramadan cevap"). `chat` senaryosunda (selam,
teşekkür, biçim isteği, genel yazma) arama yok, kaynak yok, sabit "bulunamadı" yok; oranı `chat_threshold`'u geçmeli
(rozet kapısı yalnızca `auto` / `routed`'da; `always` ve etiketsiz koşuda — always sayılır — her ilk turda arandığı için bilgi
satırı). Genel başarı sohbet senaryoları hariç hesaplanır; "Kapsam dışında uydurmama" yalnızca reddi ölçer, arama şartı
"Aramadan cevap" satırındadır.
Asistanın arama kipi (`auto` / `routed` / `always`) portalda seçilir; ölçümler arasında TL değiştirip yayınlar (RM K7)
ve koşuya etiket olarak verilir: `cd backend && PYTHONPATH=.:../evals uv run python ../evals/assistants/run_eval.py hr-policy
--mode routed` (rapor adı `<tarih>-<şablon>-<kip>.md`; `make` dışında içe aktarma yolu `PYTHONPATH`'le verilir, infra/Makefile
`EVAL_PY`).
Etiket yoksa kip `always` sayılır, sohbet kapısı kapanır ve rapora uyarı satırı girer (TL 2026-11-24).
Kipin kendisi, yönlendiricinin `reason` dağılımı ve şablon talimatı ekseni bileşen yolunda ölçülür:
`evals/patterns/run_retrieval.py` (gerçek motor, sahte arama; set `evals/patterns/scenarios_retrieval.yaml`,
yerelde yalnızca `--dry-run`).

**Rozet:** tam set `pass_threshold`, `refuse_threshold` ve (sohbet senaryosu varsa) `chat_threshold`'u geçerse rapor "doğrulanmış rozeti
verilebilir" der. Rozet elle verilir (kod incelemesiyle): şablon YAML'ında `verified: true` ve
`evaluation: {passed, total, date, report}`. Yükleyici 40 senaryodan az değerlendirmeyle `verified`
kabul etmez. Şablonun talimatı değişince set yeniden koşulur.

Raporlar: `evals/reports/<tarih>-<şablon>.md` (özet). Senaryo başına cevap ve puanlar Langfuse'ta (`make up-obs`):
veri seti `hisar-eval/assistant/<şablon>`, koşu adı `<tarih>-<şablon>` (`evals/experiments.py`). Langfuse yoksa
koşu yerelde sürer, yalnızca özet yazılır (`EVAL_LANGFUSE=0` ile bilerek de kapatılır).
