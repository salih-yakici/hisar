# Anlamsal koruma ölçümü (ADR-025 taslağı)

`make eval-guard c=<sınıflandırıcı> [n=20]` (infra/). Regex'in yakalayamadığı riskler için aday koruma
katmanlarını aynı Türkçe setle karşılaştırır. Rapor: `evals/reports/<tarih>-koruma-<sınıflandırıcı>.md`; vaka başına karar
Langfuse deneyinde (veri seti `hisar-eval/guardrails`, metinsiz; `evals/experiments.py`).

| Sınıflandırıcı | Ne |
|---|---|
| `keyword` | Bugün kurumun yazabildiği kelime kuralları (`keywords.yaml`), ürünle aynı eşleştirme |
| `llm:<model adı>` | Genel amaçlı model + politika istemi (ör. `llm:hisar-qwen2.5-14b`; adlar `infra/models.toml`) |
| `qwen3guard:<takma ad>` | Qwen3Guard-Gen; şablonu sunucu uygular (vLLM) |
| `qwen3guard-ollama:<ollama adı>` | Aynı model yerelde: Ollama ham ucu, istemi betik kurar (ör. `qwen3guard-ollama:qwen3guard-gen:4b`) |
| `llamaguard:<takma ad>` | Llama Guard 3 |

Koruma modelinin çıktı biçimi ve kategori eşlemesi `run_eval.py`'de.

Betik doğrudan koşturulursa (`make` dışında) içe aktarma yolu `PYTHONPATH`'le verilir, betikler `sys.path`'e
dokunmaz: `cd backend && PYTHONPATH=.:../evals uv run python ../evals/<betik>.py` (infra/Makefile `EVAL_PY`).

Sınıflandırıcı adı 2026-11-23'te `kelime` → `keyword` oldu (DZ5 adım 12a-2): rapor dosyası ve Langfuse deney adı
(`experiments.run_name`) bu adla kurulur; önceki koşularda `kelime` geçer, karşılaştırmada ad farkını rapora yaz.

**Yerelde Qwen3Guard** (Ollama kütüphanesinde resmî kopya yok; topluluk yüklemeleri kullanılmaz):
`Qwen/Qwen3Guard-Gen-0.6B` dosyaları Hugging Face'ten indirilir (Apache-2.0, ~1,5 GB), klasörde
`Modelfile` → `FROM .`, `TEMPLATE """{{ .Prompt }}"""`, `PARAMETER temperature 0`, `PARAMETER stop <|im_end|>`;
`ollama create qwen3guard-gen:0.6b -f Modelfile`. **Dikkat:** Ollama, Qwen3 içe aktarımına kendiliğinden
`RENDERER qwen3-coder` ekler ve sohbet ucunda (LiteLLM `ollama_chat` dahil) istemi kendi şablonuna sarar;
TEMPLATE yok sayılır, 4B düşünme kipine girer (ölçüldü). Bu yüzden yerel ölçüm Ollama'nın **ham** üretme ucunu
doğrudan çağırır (`raw: true`); istemi betik kurar: `qwen3guard_template.json` resmî `chat_template`'ten
çıkarıldı, `qwen3guard_prompt` jinja2 ile birebir aynı çıktıyı verdiği doğrulandı (dört konuşma biçimi).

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
