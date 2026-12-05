PLAN SÜRÜMÜ: `52c051f7ab7e0fbc1373ac080c23a35434843b12` — `docs/planlar/BGD.md` (sürüm 1)
KARAR: UYGUN
ÖZET: A (özetten sonra kalan kısım `keep=("tokens", N)` ile, N = eşik × yüzde), B (son `AIMessage`'tan sonraki bütün `ToolMessage`'lar kesilmez) ve asistan başına `context_keep_pct` ayarı anayasaya uygun. Çerçeve iddiaları kurulu langchain 1.4.4 kaynağında doğrulandı. Etki haritası `git grep` ile yeniden ölçüldü. Adım sırası her commit'te yeşil kalıyor. Bulunan eksikler aynı sahibin yolunda ve tek çözümlü olduğu için teslim notu olarak yazıldı; plan sürümü gerekmiyor.
BULGULAR (önem sırasıyla): yok. Plan sürümü gerektiren bulgu çıkmadı; aşağıdaki teslim notları ADR-102 madde 2 (A) türündedir.

Doğrulananlar (kanıt):
- TL onayı commit iletisinde var: `TL onayı: 2026-12-04 — "Eşiğin yüzdesi (Önerilen)", "Asistanınki geçerli (Önerilen)", "Yalnızca kalan kısım (Önerilen)"`.
- Çerçeve, `backend/.venv/.../langchain/agents/middleware/summarization.py` (uv.lock langchain 1.4.4):
  - `keep` tek bir `ContextSize` alır (satır 319).
  - `("fraction", f)` modelin profiline göre hesaplanır (`_find_token_based_cutoff` satır 686–689, `_get_profile_limits`).
  - `("tokens", N)` ikili aramayla çalışır; kesim `ToolMessage`'a düşerse `_find_safe_cutoff_point` geriye, eşleşen `AIMessage`'a gider (satır 806–840).
  - `N ≤ 0` değeri `ValueError` verir (`_validate_context_size`).
  - Özel `token_counter` hem tetikte hem kesimde kullanılır (init, `_partial_token_counter`).
  - `ClearToolUsesEdit.keep` yalnızca son n sonucu tutar; tur kavramı yok (`context_editing.py`).
- Bugünkü kod plandaki gibi: `context_summary.py:50–60, 115–123`; `run_graph.py:89–92`; `token_budget.py:40–44` (`tool_positions[:-1]`); `harness.py:251–272`. Eski anahtar DB'de yok sayılıyor (`pg_store.py:21`, `KNOWN_KEYS`); `limits` tablosunun başka okuyucusu yok.
- Etki haritası yeniden ölçüldü (`git grep`):
  - Eski anahtarın, `summary_layer`, `context_summary(`, `compact_tool_results` ve etiketin bütün tüketicileri haritada.
  - Sahte kısıtlar: `test_runs.py:145` varsayılanlı `.get(..., 10)`, `world.py:285` sözlük. Adım 2 (yeni anahtar, adım 4'ten önce) ve adım 6 (eski anahtar, adım 7'den önce) sırası doğru.
  - `.claude` altında ve ADR'lerde eski adın tam geçtiği yer yok.
  - `test_context_budget.py:31` için plandaki okuma doğru: `t2` ve `t3` son `AIMessage`'tan sonra. Öteki kesme testleri (`_turn` çiftleri) bugünkü kuralla aynı sonucu verir.
- Asistan alanı:
  - `Definition.from_dict` üzerinden portal (`assistants.py:64`), pazaryeri paketi, değerlendirme taslağı ve şablon yolları alanı kendiliğinden taşır.
  - `TemplateOut` ve `TemplateUpdateOut` `model_validate` ile öznitelikten okur.
  - `apply_template` (`template_update.py:16`) şablon alanını `replace` ile aynen alır (`max_tool_calls` gibi).
- Sahiplik: her adımın yolları matrisle uyumlu. Üretilen dosyalar ve `limits.toml`'a yeni satır kapalı listede (bağlı dosya). Satır silme için TL istisnası K1 yanıtında yazılı.
- Yama (§1.1) yok. A çerçevenin kendi `keep` biçimini kullanıyor; B kendi `ContextEdit`'imizin aday kümesini değiştiriyor, özel durum dalı yok. Yeni bağımlılık (§6, §8) yok. Göç yok (tanım `jsonb`; `None` sözlüğe yazılmaz, parmak izi değişmez). Dış API yok: `DefinitionIO` portal ve ops şemasında, docs/03:2263.
- Test değişiklikleri zayıflatma değil. Beklentiler planlanan davranıştan türüyor; yeni testler eşiğin altında kalmayı, özetin yeniden tetiklenmemesini, paralel sonuçları, sınır hatasını, `context_too_long`'u ve asistan önceliğini ölçüyor (§9 seviyeleri). E2E yok.
- Kabul ölçütü BG ile aynı, `context_too_long` sayısı ayrıca raporlanıyor. Veto: ai-quality onayı commit başına.

Şartların durumu (önceki kayıt varsa): önceki kayıt yok.

TESLİM NOTLARI (teslimde doğrulanır):
1. `backend/modules/studio/domain/template_rules.py:19–23` — `parse_template`, `Definition.from_dict(raw)` kullanıyor. Plana göre `from_dict` tamsayı olmayan değeri `None`'a çeviriyor; bu yüzden şablon YAML'ında yanlış yazılmış `context_keep_pct` (ör. `"40%"`) sessizce kurum ayarına düşer. Satır 19–21'deki `retrieval_mode` koruması bunu yasaklayan emsaldir. Karşılayan adım 3 (platform-engineer): şablonda anahtar varsa ve tamsayı değilse `template_invalid` (422) verilir. Plandaki "şablonda aralık dışı değer `template_invalid` verir" testi tamsayı olmayan değer durumunu da kapsar (§4.2.6 sessiz hata).
2. `frontend/src/features/assistants/components/assistant-wizard.tsx:118–147` (`base` nesnesi) ve `frontend/src/features/assistants/wizard-values.ts:11–20` (`BLANK`) — `draftOver` yalnızca `base`'de bulunan anahtarları geri yükler. `context_keep_pct: null` `base`'e girmezse yarım taslaktaki değer kaybolur. Karşılayan adım 5 (frontend-engineer): `base`'e `context_keep_pct: null` eklenir. Tam `WizardValues` / `Definition` kuran test fikstürleri (`lifecycle.test.ts:24`, `schemas.test.ts:36`, `retrieval-card.test.tsx:35`, `routes/_app/assistants/-assistant/assistant-page.test.tsx:25`) tip gerektiriyorsa güncellenir ve `Tüketici:` satırıyla commit'e yazılır.
3. `backend/modules/harness/services/token_budget.py:30` — docstring "en son araç çıktısı korunur" diyor; B'den sonra yanlış kalır. Karşılayan adım 4 (agent-engineer): docstring "son turun bütün araç çıktıları korunur" olur (`harness.py:253` ile birlikte).
4. `backend/tests/modules/harness/test_context_budget.py:31–39` — `test_compact_tool_results_spares_latest` yeniden kurulurken altı assert türünün hepsi kalır, yalnızca değerler değişir:
   - kesilen sayısı;
   - hangi kimliklerin yer tutucu olduğu (`t1`);
   - son turun aynen kaldığı (`t2`, `t3`);
   - `TOKEN_COUNTER(out) <= budget`;
   - girdinin değişmediği;
   - büyük bütçede no-op.
   Karşılayan: adım 4.
5. `infra/limits.toml:85` satırının silinmesi (adım 7) — commit'ten önce K1 istisnasının kaydı `docs/denetim/`'de bulunur. İletide `TL istisnası: 2026-12-04 — "Eşiğin yüzdesi (Önerilen)" — infra/limits.toml (sahip: devops, danışıldı; kayıt docs/denetim/<kayıt>.md)` satırı yer alır (ADR-098 ek 5 madde 4).
6. Belge cümleleri K2 kuralını yazar: asistan değeri varsa kurumunkinin yerine geçer, aralık aynıdır. Yerleri:
   - `docs/11-kisitlar.md` yeni `context_summary_keep_pct` satırı (adım 1);
   - `docs/03-api-sozlesmesi.md` › Tanım maddesi (adım 3);
   - `docs/07-ajan-katmani.md:185` çevresi (adım 4).

ÖNERİLER (karar etkilemez):
- A'nın değişmezi ("özetten sonra bir sonraki çağrıda yeniden tetiklenmez") çerçevenin ikinci tetik yoluna bağlı. `_should_summarize_based_on_reported_tokens` (summarization.py) son `AIMessage`'ın bildirdiği `total_tokens` eşiği aşarsa da özetler. Bu sayı sistem istemini, araç şemalarını ve çıktıyı içerir. Yol bugün kapalı: `GatewayChatModel` `response_metadata["model_provider"]` yazmıyor (`gateway_model.py:90–93`), ve kapalı oluşu çağrı sayısını ölçen yeni teste örtük olarak girer. Yol açılırsa (sağlayıcı alanı yazılırsa) döngü geri gelir. docs/07'de bir cümle ya da testte açık assert önerilir.
- Son araç turu tek başına `eşik − summary_tokens`'ı aşarsa (paralel okuma, ör. 3 × `document_result_chars`) çerçeve o turu bölmez. Bu durumda her çağrıda yalnızca özet iletisi yeniden özetlenir. Planın "Tek istisna" notu bu sonucu yazmıyor; Riskler'e ve adım 8 raporuna (senaryo başına özet sayısı) eklenmesi önerilir.
- `apply_template` şablon güncellemesinde `context_keep_pct` için şablonun değerini (çoğunlukla `None`) alır, asistanın değeri silinir. Bu `max_tool_calls` ile tutarlı, ama kullanıcı açısından docs/03 şablon güncellemesi maddesinde açıkça yazılması önerilir.

Koşulan testler: koşulmadı (tasarım kapısı; yalnızca okuma ve `git grep` ölçümü, worktree `wt-bgd`, HEAD 52c051f7).
Doğrulanamayan risk: kabul ölçütleri (doğru ≥ %80, uydurma ≤ 5/12, önek > %43,2) modelsiz benzetimle doğrulanamaz; adım 8'deki sunucu ölçümüne bağlı.
