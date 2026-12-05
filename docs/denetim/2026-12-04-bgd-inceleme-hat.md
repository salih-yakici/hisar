# BGD hat sonu inceleme — 2026-12-04

Reviewer. Kod 419e3482, plan `docs/planlar/BGD.md` @ 451a59e1 (sürüm 2). Ajanın raporu aynen:

Sonuç: GEÇER

BGD hat sonu incelemesi tamam: KRİTİK ya da YÜKSEK bulgu yok. Bir ORTA, iki DÜŞÜK bulgu var. Kapsam `git diff origin/main..HEAD`, 13 commit; plan `docs/planlar/BGD.md` sürüm 2 @ 451a59e1, tasarım kayıtları `docs/denetim/2026-12-04-bgd-tasarim.md` ve `-2.md`.

## Bulgular

[ORTA] Pazaryeri paket tanımında bozuk `context_keep_pct` sessizce kurumun ayarına düşüyor
Dosya: `backend/modules/marketplace/domain/package.py:156`
Sorun:
- `_definition` paket YAML'ını `Definition.from_dict({**raw, ...}).validated(...)` ile okuyor. `from_dict`, tamsayı olmayan değeri (ör. `"40%"`, `40.5`) `None`'a çevirir. Bu yüzden `validated` yazım hatasını görmez ve paket hatasız yüklenir; asistan kurumun ayarıyla çalışır (§4.2.6 sessiz hata).
- Teslim notu 1 aynı açığı `parse_template` için kapattı (`template_rules.py:29–32`). Paket yolu ise planın etki haritasında yok.
- Açık yeni değil, mevcut desenin sürmesi: aynı yerde `retrieval_mode` da korumasız.
Çözüm: `_definition`'da `template_rules.py:26–32`'deki gibi bir koruma: `context_keep_pct` (ve `retrieval_mode`) anahtarı varsa ve tamsayı ya da küme değeri değilse `_bad(...)`. Sahip platform-engineer. Tanım dışı olduğu için ayrı küçük iş olarak ertelenebilir; erteleme kararı TL'nin.

[DÜŞÜK] Şablon değeri doluyken sihirbazda boşaltılan alan, taslak geri yüklenince şablon değerine dönüyor
Dosya: `frontend/src/features/assistants/components/assistant-wizard.tsx:145`, `frontend/src/lib/session-state.ts:33–41`
Sorun:
- `draftOver`, taslaktaki değeri yalnızca tabandaki değerle aynı türdeyse alır (taban `null` ya da `undefined` ise her tür geçer).
- Şablon `context_keep_pct: 30` taşıyorsa taban `number` olur. Kullanıcının boşalttığı (`null`) taslak değeri bu yüzden düşer ve yeniden yüklemede 30 görünür.
- Bugün katalogda bu alanı taşıyan şablon yok, etki yok. Teslim notu 2 (taban satırı) karşılanmış.
Çözüm: şimdilik gerek yok. Alanlı şablon eklenirse `draftOver`'ın nullable alan kuralı ele alınır.

[DÜŞÜK] Aynı adda modül fonksiyonu ve metot
Dosya: `backend/modules/studio/contract/definition.py:70` (`_keep_pct(value)`) ve `:265` (`Definition._keep_pct(self)`)
Sorun: biri saklı veriyi okuyor, öteki doğruluyor; ad aynı. Doğru çalışıyor (classmethod içinde nitelemesiz ad modül fonksiyonunu bulur) ama okurken karışır (§4.2 ad).
Çözüm: örn. `_stored_keep_pct` / `_validated_keep_pct`.

## İstenen odaklar (dosyada kendim doğruladım)

**`token_budget.py:48–66`, iki sıra:**
- Birinci sıranın hedefi `target` (kademe katı), ikinci sıranın hedefi `budget`. İkinci sıra yalnızca toplam bütçeyi aşıyorsa çalışıyor, en son `ToolMessage` her zaman hariç (`[...][:-1]`).
- Son `AIMessage` yoksa `last_ai = -1` olur: birinci sıra boş, ikinci sıra son araç iletisi hariç hepsi. Teslim notu 2 karşılanmış; `step=3000` için de test var (`test_without_ai_message_second_queue_spares_only_the_last_output`).
- Konuşma kullanıcı iletisiyle bitiyorsa önceki turun son çıktısı kesilebiliyor. Bu planda bilinçli yazılmış bir fark ve testli.
- Sayfa temizliği işaretli ileti ile kısa çıktı (`saved <= 0`) iki sırada da atlanıyor.
- `context_too_long` kararı `BudgetEdit.apply`'da değişmeden duruyor.
- `test_compact_tool_results_spares_latest` özgün beklentisinde, diff'te yok (teslim notu 4).

**N hesabı (`context_summary.py:116–119`):**
- `max(1, min(eşik × pct // 100, eşik − özet tavanı))` planla birebir.
- `summary_layer`'da `keep_pct` zorunlu anahtar kelime; varsayılanı yok, unutulamaz.
- Asistan değeri `None` değilse kurumun ayarının yerine geçiyor (K2). `run_graph.py:91`'den geçiriliyor; testte iki asistanla ve yakalanan katmanla doğrulanmış.
- Özetin yeniden tetiklenmediği, çağrı sayısı ölçülerek test edilmiş (`gw.summaries == 1`). Her istek eşiğin altında. İkinci tetik yolunun kapalı olduğu açık assert'le doğrulanıyor.

**Aralık:**
- Tek kaynak `BOUNDS`. Aynı aralık `DefinitionIO` `ge`/`le`'ye, `validated`'a (422, `field: context_keep_pct`) ve kurum ayarına gidiyor.
- Ön yüzdeki `KEEP_PCT`'nin `openapi.json` ile eşitliği testle denetleniyor.

**Sessiz hata:**
- Saklı veride bozuk değer `None` oluyor; plan böyle istiyor, testli.
- Şablonda tamsayı olmayan değer, `None` dahil, `template_invalid` (422) veriyor (teslim notu 1).

**Tip tasarımı:** `bool` tamsayı sayılmıyor (`type(v) is int`). Frozen dataclass, alan sonda ve varsayılanlı. `None` ise sözlüğe yazılmıyor; eski tanımların parmak izi aynı kaldığı testli.

**Çok kiracılık / yetki:** yeni tablo, uç ya da izin yok. Alan kiracılı asistan tanımının içinde. Ops tarafında yalnızca şablon okuma şeması (`DefinitionIO`) ve kısıt grubu değişti. Dış API yüzeyi yok (plan › docs/03:2263), bu yüzden `public-api-engineer` onayı gerekmiyor.

**React:**
- Boş kutu `null` gidiyor (`optionalNumber`); zod `.int().nullable()`; hata mesajında sayı gömülü değil, `{{min}}`/`{{max}}` yer tutucuları.
- Değişiklik görünümünde `null` ya da olmayan değer "Kurum ayarı" olarak yazılıyor. Metinler `t()` ile, `en` karşılıkları var.
- `definitionOf`, `fromAssistant` ve `fromTemplate` alanı taşıyor.

**Üretilen dosyalar:** `npm run gen:types` sonrası `git diff --exit-code` 0; `test_openapi_contract` yeşil.

**Testlerde zayıflatma yok:**
- `test_eval_compaction` (3,2,0,0) → (3,1,0,0): ölçülmüş değer; ai-quality onayı ve denetmenin ölçümü var.
- `test_long_history_is_windowed_and_reported`: assert'ler aynı, yalnızca özet kapatıldı.
- Ş11 testi genişletilmiş, sıkı.

**Sahiplik ve trailer'lar:** her commit kendi sahibinin yolunda. `Bağlı dosya:`, `TL istisnası:` (kayıt mevcut), `Tüketici:` ve ai-quality onay satırları yerinde.

## Denetmene

- Plan dosyasının Durum satırı hâlâ "TL kararı bekleniyor" diyor; denetmen de önermişti, karar etkilemez.
- `infra/limits.toml` varsayılanı (40) `tests/core/test_limits_defaults.py:59`'da sabit. Adım 8'den sonra varsayılan değişirse bu test de aynı commit'te güncellenmeli; tüketici olarak not edilmeli.

## Sapmalar

Kapsam dışı değişiklik bulunmadı.

Koşulan testler:
- `ruff check .` (backend) → 0
- `ruff check --config pyproject.toml ../evals ../infra` → 0
- `python3 .github/scripts/tl_approval.py origin/main HEAD` → 0, "13 commit denetlendi, 0 sorunlu"
- `pytest -q tests/modules/harness tests/modules/studio tests/contracts/studio tests/contracts/sandbox tests/core/test_limits_defaults.py tests/test_eval_compaction.py tests/test_eval_patterns.py tests/test_openapi_contract.py tests/test_architecture.py tests/test_modules.py tests/test_type_checking.py tests/test_agent_docs.py tests/test_error_codes.py tests/portal_api/api/test_ops_api.py` → 0, "1041 passed, 10 skipped". Atlananlar `test_architecture.py:189/198` ("ports.py yok" / "config.py yok"), BGD'den bağımsız yapısal atlamalar.
- Ön yüz: `npx tsc -b --noEmit` → 0; `npx prettier --check src e2e` → 0; `npx eslint src/features/assistants src/lib/limits` → 0; `npx vitest run src/features/assistants src/lib/limits src/i18n-keys.test.ts src/enum-maps.test.ts src/architecture.test.ts src/code-standard.test.ts` → 0, "24 files, 154 passed"; `npm run gen:types` + `git diff --exit-code` → 0.
- Koşulmayanlar: tam takım (teslim kapısından önce koşulacak), `pip-audit`, `npm audit`, E2E (istenmedi).

Doğrulanamayan risk:
- Kabul ölçütleri (doğru ≥ %80, uydurma ≤ 5/12, önek > %43,2) ve %40 ile %60 arasındaki seçim yalnızca adım 8'deki sunucu ölçümüyle doğrulanabilir.
- "Özet bir sonraki çağrıda yeniden tetiklenmez" değişmezi yaklaşık sayıcıya dayanıyor (3 karakter/token, ileti başına +4). `eşik − özet tavanı` sınırının bağlayıcı olduğu küçük eşiklerde (ör. %60'ta eşik < ~3750, %40'ta < ~2500) özet iletisinin öneki ve gerçek tokenizer farkı özet + kalan kısmı eşiğin biraz üstüne taşıyabilir. Varsayılan eşiklerde (yaklaşık 6665) bu sınır bağlamıyor; küçük bağlamlı modelde gözlenmeli.


Yönetici kararı (ADR-102, davranışsız kapanış): ORTA (pazaryeri paketinde bozuk context_keep_pct / retrieval_mode sessizce None) bu planın etki haritası dışında ve mevcut desenin sürmesi; Sonraya listesine alındı, TL'ye iş sonu tablosunda raporlanır. İki DÜŞÜK (şablon değerliyken taslakta boşaltılan alan; _keep_pct ad çakışması) etkisiz / ad; Sonraya.
