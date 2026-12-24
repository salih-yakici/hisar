# PY ekleri — harfiyen metinler (plan `docs/planlar/PY.md` sürüm 2)

Taslaktır. Yürürlük TL onaylı commit'le olur. ADR numarasını yönetici atar; main 0f321a45'te sıradaki numara
ADR-108'dir. Aynı dalgadaki GY ve SM de numara alırsa sıra yöneticidedir. **Yürürlük notu (2026-12-19):** E1
`docs/adr/README.md`'ye ADR-109 olarak girdi (ADR-108 SM'nin; yönetici sırası); aşağıdaki taslak metin tarihçedir.
TL kararları (K1 alternatif, K2 ve K3
öneri; 2026-12-18) metne işlendi.

## E1 — Yeni ADR (`docs/adr/README.md` sonuna, `---` ile)

```markdown
## ADR-108 — Planla-yürüt: canlı plan, sıralı alt görev yürütmesi (PY A0.1, 2026-12-18)

**Durum:** kabul (TL 2026-12-18, ürün planı "Sunum, grafik ve kişisel alan" kararları K4, K5, K10, K12, K13). Plan
`docs/planlar/PY.md`. ADR-083'ü (alt görev) genişletir. AM2'deki `write_todos` not defterinin yerine geçer.

**Bağlam.** Kurum çalışanı tek mesajla çok adımlı iş istiyor. Bugünkü plan aracı (`TodoListMiddleware`) yalnızca
yapılacaklar listesi tutuyor: yürütmüyor, adımın becerisini, bağımlılığını ve zorunluluğunu taşıyamıyor. Bu
sınırlama `langchain/agents/middleware/todo.py` içindeki `Todo` tipinden geliyor. Asistanlar işi kendi
talimatlarında `sub_task` sırası yazarak bölüyor (ör. zafiyet şablonu). Bu yolda sıra, zorunlu adım ve bütçe
modelin uymasına kalıyor.

**Karar.**
1. **Plan modu (asistan ayarı):** `off | when_needed | always`. Yeni asistanda varsayılan `when_needed`. Eski
   `planning: true` tanımı `when_needed` okunur. Ses kanalında plan yoktur.
2. **Ön ayıklama:** Ayrı sınıflandırıcı çağrısı yoktur. `when_needed` modunda plan kararını modelin ilk çağrısı
   verir (plan aracı ya da doğrudan cevap). Plansız iş, kurumun `plan_escalate_after_calls` değerine varınca plana
   yükseltilir. `always` modunda ilk çağrı plan aracıdır. Yükseltme ve `always` ara katmanın model çağrısını sarma
   kancasıyla yapılır, `tool_choice` zorlaması kullanılmaz.
3. **Plan nesnesi:** Harness alanında tiplidir. Plan amaç, adımlar, varsayımlar, durum ve harcamadan oluşur. Her
   adım kimlik, içerik, beceri, beklenen çıktı, bağımlılık, zorunluluk, durum ve sonuç taşır. Plan koşu boyunca
   LangGraph durumundadır. Kalıcı tablo yoktur: tur ötesi kalıcılık ve kaldığı yerden devam A0.3'te bu ADR'ye ek olarak gelir.
4. **Yürütme:** Planlayıcı ve gözden geçirici `strong` rolüyle, asistanın koruma seçimi ve müşteri anahtarıyla
   çalışır. Yürütücü iç içe LangGraph `StateGraph`'tır. Her adım ADR-083'ün alt görev yolundan geçer: temiz bağlam,
   skill kapsamı ∩ asistan araçları. Plan yetkiyi genişletmez. A0.1 adımları sırayla yürütür. Bağımlılık alanı
   doğrulanır ve A0.2'de `Send` ile paralel yürütmeye açılır. Plan aracı alt görevde yoktur (derinlik 1).
5. **Onay:** Varsayılan olarak plan onayı yoktur (K5). Plan gösterilir ve hemen yürütülür. Kullanıcı durdurabilir ya da yeni mesajla
   yönlendirebilir. Yazma araçlarının onayı (ADR-040, ADR-044, ADR-046) değişmez. Adım onaya düşerse koşu bugünkü
   gibi durur; onaydan sonra biten adımlar yeniden koşmaz (iç içe grafik checkpoint'i). AM3'ün isteğe bağlı "Planı önce
   bana sor" ayarı (`plan_approval`, varsayılan kapalı) `when_needed` ve `always` modlarında kalır: planlayıcıdan
   sonra, ilk adımdan önce bugünkü kart açılır. Düzenlenen planda zorunlu adım düşürülemez. Genel sohbette yoktur.
6. **Netleştirme:** Kısa ya da belirsiz istekte plandan önce tek seferde en çok 3 soru sorulur, her birinin önerilen
   varsayılanı vardır. Bulunabilen bilgi sorulmaz. Soru turu bitiren cevaptır ve adımlarda `clarify` görünür. "devam"
   varsayılanları seçer. Bir konuşmada art arda yalnızca bir kez sorulur. Kullanıcısız kanalda soru sorulmaz.
   Varsayımlar cevapta ve plan kartında yazılır.
7. **İş akışı:** Asistan tanımı satır satır düz metin bir iş akışı taşır ve bazı satırlar zorunludur. Planlayıcı
   akışı iskelet alır ve genişletir. Zorunlu adımı kod denetler: düşürülemez, atlanamaz. Başarısız zorunlu adım
   planı durdurur. Görsel akış tasarımcısı yoktur (ADR-006).
8. **Bütçe:** `plan_steps_per_run`, `plan_timeout_s` ve `plan_token_budget` kurum kısıtıdır (`infra/limits.toml` +
   panel). Plan için 0 kabul edilmez. Bütçe aşılınca plan durur, yapılanı ve kalanı yazar, devam edip etmeyeceğini
   sorar. Adım başına sınırlar (`delegate_timeout_s`, `agent_tool_calls_per_run`, `run_token_budget`) sürer.
9. **Görünürlük:** Dış adım adı `write_todos` ve `todos[].content/status` korunur. Yeni alanlar ekleme olarak gelir
   (docs/03 › Dış sözleşme değişiklikleri). Plan yapısı koşu kaydına araç olayı olarak içeriksiz girer. İçerik
   loglanmaz. Mühürlü ajanda adım ayıklanır.
10. **Kanallar:** genel sohbet (kurum anahtarı ADR-037 değişikliğiyle, GY), asistan sohbeti, önizleme, değerlendirme,
    `/v1/runs`, otonom görev.

**Reddedilenler.**
- deepagents (K4): ikinci ajan çerçevesi olur, mevcut alt görev ve onay yolunu yeniden yazar.
- `TodoListMiddleware`'i genişletmek: tipi sabittir. Çevresinden dolaşmak yama olur.
- Araç içinde düz döngü: onaydan devamda biten adımlar yeniden koşar.
- Ayrı ön sınıflandırıcı çağrısı (K13): her isteğe gecikme ekler. Yalnızca ölçüm gerektirirse yeniden açılır.
- Netleştirmeyi `interrupt` kartıyla yapmak: kullanıcısız kanallarda açılamaz ve değerlendirmenin `asks_clarify`
  ölçümüyle uyuşmaz.
- Plan onayını varsayılan yapmak (K5, TL). Mevcut isteğe bağlı plan onayını kaldırmak (TL 2026-12-18): dış API
  daraltması olurdu.

**Sonuçlar.** Plan açık asistanlar durdurulabilir koşu sayılır (checkpointer). En uzun koşu süresine (`max_run_s`)
plan süresi eklenir. Değerlendirmede `max_steps` plan adımlarını da sayar.
```
