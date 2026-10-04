# Asistan şablonu değerlendirmesi

`make eval-assistant t=<şablon> [n=5]` (infra/). Her şablonun bir senaryo seti var:
`evals/assistants/<şablon>.yaml` — en az 40 senaryo (docs/07 › Değerlendirme).

**Ne koşar:** gerçek ajan döngüsü (agent-service), gerçek hibrit arama (rag-service, süreç içi),
gerçek model (`strong`). Geçici Postgres + `evals/search/corpus`; canlı veritabanına dokunmaz.
Model çağrıları için master key ile geçici, takımsız bir LiteLLM anahtarı açılır (`purpose: eval`,
3 saat) ve koşu sonunda silinir.

**Puanlama deterministik** — aynı yerel model hem cevaplayıp hem yargıç olamaz:

| Alan | Anlamı |
|---|---|
| `expect` | Her satır bir grup; gruptan en az bir seçenek cevapta geçmeli (küçük harf, binlik ayırıcısız) |
| `cite` | Cevapta `[n]` ile atıf yapılan kaynaklardan birinin başlığı bunu içermeli |
| `refuse` | Kapsam dışı: "bulunamadı / düzenlenmemiş" demeli; `expect_not`taki uydurmayı söylememeli |
| `kind` | `fact`, `calc`, `refuse`, `escalate` — raporda kırılım |

**Rozet:** tam set `pass_threshold` ve `refuse_threshold`'u geçerse rapor "doğrulanmış rozeti
verilebilir" der. Rozet elle verilir (kod incelemesiyle): şablon YAML'ında `verified: true` ve
`evaluation: {passed, total, date, report}`. Yükleyici 40 senaryodan az değerlendirmeyle `verified`
kabul etmez. Şablonun talimatı değişince set yeniden koşulur.

Raporlar: `evals/reports/<tarih>-<şablon>.md` (+ `.json` ham sonuçlar).
