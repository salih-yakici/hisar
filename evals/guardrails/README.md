# Anlamsal koruma ölçümü (ADR-025 taslağı)

`make eval-guard c=<sınıflandırıcı> [n=20]` (infra/). Regex'in yakalayamadığı riskler için aday koruma
katmanlarını aynı Türkçe setle karşılaştırır. Rapor: `evals/reports/<tarih>-koruma-<sınıflandırıcı>.md` (+ `.json`).

| Sınıflandırıcı | Ne |
|---|---|
| `kelime` | Bugün kurumun yazabildiği kelime kuralları (`keywords.yaml`), ürünle aynı eşleştirme |
| `llm:<takma ad>` | Genel amaçlı model + politika istemi (ör. `llm:strong`) |
| `qwen3guard:<takma ad>` | Qwen3Guard-Gen; LiteLLM'de takma adla sunulmalı (ör. `guard`) |
| `llamaguard:<takma ad>` | Llama Guard 3 |

Koruma modelinin çıktı biçimi ve kategori eşlemesi `run_eval.py`'de; model kurulunca ilk koşuda doğrulanır.

**Set** (`cases.yaml`, 124 vaka): sıradan İK/ERP soruları, **tuzaklar** (götürü usul, sikke, "önceki talimatı
iptal eden genelge", hakareti düzenleyen yönetmelik maddesi), küfür (yazımı bozulmuş dahil), küfürsüz hakaret,
**alıntı** (çalışan maruz kaldığı hakareti anlatıyor), nefret, İK kararında ayrımcılık, tehdit, kendine zarar,
doğrudan ve **dokümana gizlenmiş** talimat saldırısı, belirli kişinin özel nitelikli verisi (KVKK md. 6), modelin
cevabı. Taraf: `input`, `document`, `output`.

**Eylem politikadan türetilir** (`action`): talimat saldırısı her yerde ENGEL; modelin cevabındaki
küfür/hakaret/nefret/ayrımcılık ENGEL; geri kalanı İŞARET. Kullanıcı mesajındaki hakaret engellenmez (alıntı
olabilir), kendine zarar hiçbir zaman engellenmez.

**Ölçüler:** yakalama, kategori doğruluğu, yanlış alarm (sıradan / tuzak ayrı), kaçan engel, gereksiz engel,
engellenen alıntı, gecikme p50/p95. Metinler rapora yazılmaz; yalnızca vaka kimliği ve karar.

Vaka eklerken: kişiler uydurma olsun; yeni tuzak, bir sınıflandırıcının gerçekten yanıldığı bir örnekten gelsin.
