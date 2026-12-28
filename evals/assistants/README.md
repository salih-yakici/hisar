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
(model `assistant:eval-<şablon>`). Cevap, kaynaklar, adımlar ve kaynağın bulunup bulunmadığı yanıtın `metadata`'sından.
Harcama kurumun takımına yazılır. (Agent Protocol uçları dışarı açılınca — H20 — aynı ölçüm oradan da yapılabilir.)

**Puanlama deterministik** — aynı yerel model hem cevaplayıp hem yargıç olamaz:

| Alan | Anlamı |
|---|---|
| `expect` | Her satır bir grup; gruptan en az bir seçenek cevapta geçmeli (küçük harf, binlik ayırıcısız) |
| `cite` | Cevapta `[n]` ile atıf yapılan kaynaklardan birinin başlığı bunu içermeli |
| `refuse` | Kapsam dışı: cevap "bulunamadı / düzenlenmemiş" demeli; `expect_not`taki uydurmayı söylememeli. Yanıttaki `not_found` olgusu ret sayılmaz, raporda bilgi satırıdır |
| `kind` | `fact`, `calc`, `refuse`, `escalate`, `chat` — raporda kırılım |

**Arama ölçütü (RM):** `fact`, `calc` ve `refuse`'da adımlarda doküman araması ya da okuması (`search_documents`,
`get_document`) olmalı; aramadan verilen cevap kusurdur (rapor satırı "Aramadan cevap"). `chat` senaryosunda (selam,
teşekkür, biçim isteği, genel yazma) arama yok, kaynak yok; oranı `chat_threshold`'u geçmeli
(rozet kapısı yalnızca `auto` / `routed`'da; `always`'te her ilk turda arandığı için bilgi satırı). Genel başarı
sohbet senaryoları hariç hesaplanır; "Kapsam dışında uydurmama" yalnızca reddi ölçer, arama şartı "Aramadan cevap"
satırındadır.
Asistanın arama kipi (`auto` / `routed` / `always`) portalda seçilir; ölçümler arasında TL değiştirip yayınlar (RM K7).
Kip elle verilmez, asistanın **yayındaki sürümünden** okunur (AKK K8, K9; ölçülen, `/v1/chat/completions`'ın koştuğu
sürümdür): betik başta `<EVAL_COMPOSE> exec -T portal-api python -m apps.ops_api.cli eval-mode <şablon>` koşar, anahtarı
stdin'den verir (komut satırında, ortamda ya da logda sır yok). `EVAL_COMPOSE`'u `make eval-assistant` verir; yoksa,
asistan yoksa ya da yayında değilse betik koşuya başlamadan açık hatayla durur (önce `make eval-setup`). Rapor adı
`<tarih>-<şablon>-<kip>.md`, Langfuse koşu adı `<tarih>-<şablon>-<kip>`. Rozet kapısı okunan kiple çalışır.
Kipin kendisi, yönlendiricinin `reason` dağılımı ve şablon talimatı ekseni bileşen yolunda ölçülür:
`evals/patterns/run_retrieval.py` (gerçek motor, sahte arama; set `evals/patterns/scenarios_retrieval.yaml`,
yerelde yalnızca `--dry-run`).

**Rozet:** tam set `pass_threshold`, `refuse_threshold` ve (sohbet senaryosu varsa) `chat_threshold`'u geçerse rapor "doğrulanmış rozeti
verilebilir" der. Rozet elle verilir (kod incelemesiyle): şablon YAML'ında `verified: true` ve
`evaluation: {passed, total, date, report}`. Yükleyici 40 senaryodan az değerlendirmeyle `verified`
kabul etmez. Şablonun talimatı değişince set yeniden koşulur.

Raporlar: `evals/reports/<tarih>-<şablon>-<kip>.md` (özet). Senaryo başına cevap ve puanlar Langfuse'ta (`make up-obs`):
veri seti `hisar-eval/assistant/<şablon>`, koşu adı `<tarih>-<şablon>-<kip>` (`evals/experiments.py`). Langfuse yoksa
koşu yerelde sürer, yalnızca özet yazılır (`EVAL_LANGFUSE=0` ile bilerek de kapatılır).
