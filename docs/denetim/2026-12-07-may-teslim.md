# Denetim — MAY teslim kapısı

Tarih: 2026-12-07 · Denetmen: auditor · Aralık: 1a7f5c32..73ed1dad · Plan: docs/planlar/MAY.md @ 277460f5addd214656878ceb581ef1c000bb12f4

PLAN SÜRÜMÜ: `277460f5addd214656878ceb581ef1c000bb12f4` — `docs/planlar/MAY.md` (sürüm 1)
KARAR: UYGUN
ÖZET: MAY teslim kapısı, aralık 1a7f5c32..73ed1dad (14 commit), dal claude/ma. Yapılan iş UYGUN kararı verilen plan sürümüyle ve kayıtlı uygulama kararlarıyla aynı kapsamda. Plan `277460f5`'ten beri değişmedi (`git diff` boş). Tasarım kaydındaki iki teslim notu karşılandı. Kapıları kendim koştum, hepsi yeşil. Engelleyici bulgu yok.
BULGULAR (önem sırasıyla): yok.

Şartların durumu (önceki kayıt varsa): şart yok. Tasarım kaydı `docs/denetim/2026-12-06-may-tasarim.md` UYGUN verdi ve iki teslim notu bıraktı:
- Not 1 (Ollama tablosunda yalnızca top_p, top_k ve min_p olmalı) karşılandı. Kanıt: `infra/models.toml:183-191` `[ollama.models."qwen2.5-14b".sampling]` yalnızca bu üç alanı içeriyor. Başlık yorumunda LiteLLM `ollama_chat` düşürme / çevirme kaynağı ve kayda başvuru var (de12f8e1).
- Not 2 (`chat_calls.py` için `Tüketici:` satırı) karşılandı. Kanıt: 6469860b iletisinde `Tüketici: backend/modules/conversations/services/chat_calls.py — :159 … kod ve test beklentisi değişmedi`. Dosya aralıkta değişmemiş.

Ölçümler (kanıt):
- **Kayıt ve trailer:** `python3 .github/scripts/tl_approval.py 1a7f5c32 HEAD` → çıkış 0, "14 commit denetlendi, 0 sorunlu".
- **Arka uç:**
  - `uv run --frozen ruff check .` → 0.
  - `ruff check --config pyproject.toml ../evals ../infra` → 0.
  - `alembic heads` tek baş gösterdi: 0114. Bu aşamada göç yok.
  - Hedefli pytest → 1327 passed, 10 skipped, 11 deselected. Koşulan dosyalar: `tests/modules/{harness,inference,studio,marketplace}`, `tests/contracts/{inference,studio}`, `tests/agent_service`, `test_assistants_api.py`, `test_playground_models_api.py`, `test_architecture.py`, `test_modules.py`, `test_openapi_contract.py`, `test_type_checking.py`, `test_code_standard.py`, `test_gpu_targets.py`, `test_update_plan.py`.
  - Tam takım yöneticinin 6f212a71'deki koşusuna dayanıyor (4331 passed). Ondan sonraki tek kod commit'i 73ed1dad ve yalnızca ön yüze dokunuyor (4 dosya).
- **Ön yüz:**
  - `npx tsc -b --noEmit` → 0.
  - `npm run lint` → 0.
  - `npx prettier --check src e2e` → 0.
  - Tam `npx vitest run` → çıkış 0, 169 dosya, 724 test geçti.
  - `npm run gen:types` sonrası `git diff --exit-code src/lib` → 0.
- **S18:** `enum-maps.test.ts` → 5 passed. Bekleyen (todo) test ve S18a ihlali yok. `lib/models/sampling.ts:25` `enumMap(samplingNameValues)` kullanıyor; içinde `!` ya da `as` yok.
- **Tabanlar:** aralıkta taban dosyası (`backend/tests/baselines`, `frontend/src/baselines`) ve `pyproject.toml` değişikliği yok. Eklenen üç `# type: ignore` yalnızca testlerde ve depoda emsali olan desen (`portal_api/api/conftest.py:249` gibi).
- **Sahiplik (commit başına dosya listesini okudum):** her commit yalnızca kendi sahibinin yollarına dokunuyor.
  - Adım 1, 2 ve 1–2 düzeltmesi: platform-engineer (inference, studio, marketplace, apps/shared, portal_api inference ve studio bağlaması, docs/03).
  - Adım 3: agent-engineer (harness, apps/agent_service, docs/07).
  - Adım 4a, 4b ve düzeltme: frontend-engineer (frontend, docs/10).
  - Adım 5a: devops (infra/models.toml, docs/05, docs/15).
  - Adım 6: yönetici (ADR; ayrı kayıtla UYGUN).
  - Üretilen dosyalar (openapi.json, ops-openapi.json, iki `*.gen.ts`) her commit'te `Bağlı dosya:` satırıyla geçiyor.
- **Taşıma (831dd530):** reviewer davranışsız olduğunu doğrulamış. Testler yalnızca içe aktarma yolunda değişmiş ve dört dosya için `Tüketici:` satırı var.
- **Kapsam ve plan:**
  - Adım 1, 2, 3, 4a, 4b, 5a ve 6 yapıldı.
  - 5b, planın "Q4 ile sıra" maddesine göre Q4 dalında yapılacak; bu aşamanın eksiği değil.
  - Q4 teslim kapısı UYGUN kaydı mevcut (99e306e6), yani planın koşulduğu sıra tutuyor.
  - `build_eval_runner`'ın sampling göndermemesi planın etki haritasıyla tutarlı ("`dependencies.py:161` (ölçüm ajanı) → değişmez"); sapma değil, takip.
- **Plan metninden fark:** `DefinitionIO.sampling` planda `dict[str, float]`, kodda `dict[SamplingName, StrictFloat | StrictInt]`. Bu bir daraltma, ama kabul ölçütünü sıkılaştırıyor ("bilinmeyen parametreyle 422").
  - Karar yönetici kararı olarak `docs/denetim/2026-12-07-may-inceleme-1.md:5`'te kayıtlı; b8123525 iletisinde `İnceleme:` satırı var.
  - Üretilen ön yüz tipi değişmedi (gen:types diff 0).
  - Portal API'si dış yüzey değil.
- **Güvenlik ve §7:**
  - Ad listesi kapalı `StrEnum`. `_body`'deki `body.update(model_kwargs)` yalnızca `clean_sampling` çıktısını yazıyor (`contract.py:82-97`), bu yüzden denetim alanları ezilemez.
  - Düşen değer yalnızca adıyla loglanıyor (`run_graph.py` `agent.sampling_dropped`, §7.7).
  - Yedek modelde `model_kwargs={}`.
- **Boyut (§4.2):** 400 satırı aşan dosya yok. `schemas.ts` 387, `definition.py` 387, `inference/contract.py` 346 satır.

TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok.

ÖNERİLER (karar etkilemez):
- Plan metninden farkı uygulayan b8123525, ADR-102 madde 2 (A)'nın yazdığı ayrı `-yonetici-karar-` kaydı ve `Yönetici kararı:` satırı yerine inceleme kaydına ve `İnceleme:` satırına dayanıyor. Karar yazılı ve izlenebilir. TL'ye verilecek uygulama kararları tablosuna bu kalemin açıkça girmesi yeterli.
- vLLM 0.30.0'da boş alanın `generation_config`'e düştüğü sunucu açılış logunda ("default sampling parameters") doğrulanmalı. `build_eval_runner` takibi teslim raporunda yer almalı.
- Görsel doğrulama sahte API ile yapıldı. Gerçek arka uçla Gelişmiş bölümü ve konsol Modeller tablosu, sunucu güncellemesinden sonra bir kez gözle kontrol edilmeli.

Not: Dosya yazmadım, git durumunu değiştirmedim, Docker'a dokunmadım. Vitest çıktısı yalnızca ölçüm için şu dosyaya gitti: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/vt.log. Worktree: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-ma
