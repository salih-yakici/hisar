# Denetim — MAY sürüm 1 (tasarım kapısı)

Tarih: 2026-12-06 · Denetmen: auditor · Plan: docs/planlar/MAY.md @ 277460f5addd214656878ceb581ef1c000bb12f4

PLAN SÜRÜMÜ: `277460f5addd214656878ceb581ef1c000bb12f4` — `docs/planlar/MAY.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Plan commit'inde TL onay satırı var (`TL onayı: 2026-12-06 — "Onaylıyorum (Önerilen)"`). Modül ayrımı doğru: şema ve temizleme kuralı inference'ta, asistan alanı studio'da, çağrı harness'ta. Sözleşme yalnızca ekleme yapıyor (varsayılanlı alan, `T | None = None`); göç, yeni tablo, yeni bağımlılık ve dış yüzey değişikliği yok. Planın dayandığı LiteLLM iddiasını kurulu imajda kendim doğruladım. Engelleyici bulgu yok.

BULGULAR (önem sırasıyla): yok.

Doğrulananlar (kanıt):
- §6 / §1.1, LiteLLM `openai/` yolu: `ghcr.io/berriai/litellm:v1.103.4` imajında `litellm/utils.py:4898-4936` `add_provider_specific_params_to_optional_params`, OpenAI dışı parametreleri `extra_body`'ye koyuyor. Ayrıca imajda `get_optional_params(custom_llm_provider="openai", top_p, top_k, min_p, repetition_penalty, presence_penalty, drop_params=True)` çağrısını koştum. Çıktı: `{'top_p': 0.8, 'presence_penalty': 1.5, 'extra_body': {'top_k': 20, 'min_p': 0.0, 'repetition_penalty': 1.05}}`. `top_k` LiteLLM'in varsayılan parametre listesinde (`DEFAULT_CHAT_COMPLETION_PARAM_VALUES`) yok, yani `drop_params` onu düşürmüyor. Plandaki "gövdeye düz alan yazmak yeter" iddiası doğru; yama değil.
- §2 / B1–B4: studio sözleşmesi bugün de başka bir modülün sözleşmesini içe aktarıyor (`definition.py:20` `modules.voice.contract`). Inference sözleşmesi studio'yu içe aktarmıyor, döngü oluşmuyor. Rol → şema bilgisinin bağlamadan geçirilmesi, mevcut `validated(models=…)` deseninin aynısı (`definition.py:241-246`, `apps/shared/wiring/catalog.py:13`).
- Güvenlik ve kiracı: parametre adları kapalı `StrEnum` listesinden geliyor, gövdedeki `model` / `metadata` gibi denetim alanlarını ezemiyor. Şema kiracının `available_models(tenant_id)` listesinden alınıyor.
- ADR-098 ek 2 / ek 3: `SamplingName` yeni bir değer kümesi; ön yüzde henüz tüketicisi olmadığı için S18a tanı üretmez (`enum-maps.test.ts` deneme mekanizması). Adım 1'in ön yüz derlemesini kırmaması planla tutarlı.
- §10 etki haritası: `AvailableModel`, `available_models`, `DefinitionIO` ve `validated(` tüketicilerini `git grep` ile yeniden ölçtüm. Tek fark aşağıdaki 2. teslim notu; aynı sahibin modülünde ve davranışsız olduğu için ADR-102 madde 2 (A) türünde.

TESLİM NOTLARI (teslimde doğrulanır):
1. Adım 5a, `infra/models.toml` içindeki `qwen2.5-14b` (Ollama) tablosu: LiteLLM `ollama_chat` sağlayıcısında `drop_params=True` iken `presence_penalty` sessizce düşüyor, `frequency_penalty` ise `repeat_penalty`'ye çevriliyor. Bunu imajda `get_optional_params` ile ölçtüm; çıktı `{'top_p', 'repeat_penalty': 0.2, 'top_k', 'min_p'}`. Bu yüzden Ollama tablosunda yalnızca `top_p`, `top_k` ve `min_p` açılmalı. Penaltı alanları açılırsa ekranda gösterilir ama modele ulaşmaz ya da başka bir parametre olarak gider. Bu durum başlık yorumunda kaynağıyla yazılmalı.
2. Adım 2: `backend/modules/conversations/services/chat_calls.py:159` `definition.validated(...)` (Playground / taslak) etki haritasında yok. `sampling_params` verilmediği için şemasız denetimle (ad ve `SAMPLING_BOUNDS`) değişmeden kalır. Aynı sahip (platform-engineer); commit iletisine `Tüketici:` satırı ve gerekçe yazılmalı, test beklentisi değişmemeli.

ÖNERİLER (karar etkilemez):
- vLLM 0.30.0 sunucu imajında, istekte olmayan parametrenin `generation_config` varsayılanına düşmesi adım 5a / 5b'de sunucu logunun "default sampling parameters" satırıyla doğrulanacak. Planda zaten yazılı; K2 gereği bugünkü davranış değişmediği için risk düşük.
- `schemas.ts` 400 satırda. Bölme gerekirse davranışsız ayrı commit olarak yapılacağı planda zaten yazılı; uygulamada bunun atlanmaması yeterli.

Not: Dosya yazmadım, git durumunu değiştirmedim. LiteLLM ölçümü için yalnızca şu betiği kullandım: /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/scratchpad/ll/t.py
