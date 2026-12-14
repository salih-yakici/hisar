# İnceleme — MAY adım 1–2 (ara)

Tarih: 2026-12-07 · İnceleyen: reviewer · Commit'ler: 5e16664c, 6469860b · Plan: docs/planlar/MAY.md @ 277460f5addd214656878ceb581ef1c000bb12f4

Yönetici kararları: üç ORTA ve DÜŞÜK platform-engineer'a şimdi (StrictFloat|StrictInt + 422 testi; Definition.sampling hash=False — Mapping arayüzü korunur, adım 3 etkilenmez; get_assistants_service Depends(get_model_catalog) + dependency_overrides; anahtar tipi SamplingName). Rozet: sampling ayarlanan asistan 'özel' olur — tutarlı, docs/03 rozet maddesine bir cümle (aynı commit). Adım 4b incelemesinde model değişince formun temizlenmesi izlenecek.

Sonuç: GEÇER

MAY adım 1 ve 2'de KRİTİK ya da YÜKSEK bulgu yok. İki ORTA ve bir DÜŞÜK bulgu var; hiçbiri adım 3'ü engellemiyor. Kod plan @ 277460f5 kapsamında kalmış. Tasarım kaydındaki 2. teslim notu karşılanmış: adım 2 iletisinde `chat_calls.py` için `Tüketici:` satırı var, ayrıca `apps/ops_api/wiring/eval_setup.py` için de satır yazılmış.

**Bulgular**

[ORTA] Portal API sınırında `true` ve `"20"` sayıya çevriliyor, `clean_sampling`'in bool reddi devreye girmiyor
Dosya: backend/apps/shared/api/templates.py:61 (`sampling: dict[str, float] | None`)
Sorun: Pydantic gevşek kipte `{"top_k": true}` değerini `1.0`, `{"top_k": "20"}` değerini `20.0` yapıyor. Bunu `DefinitionIO.model_validate_json` ile kendim ölçtüm. Değer `clean_sampling`'e ulaştığında artık bool değil. Şemada `top_k` alt sınırı 1 olduğu için `true` gönderen istek 422 yerine `top_k=1` olarak kaydedilir. Sözleşmede ve docs/03'te "sayı olmayan (bool dahil) düşer" yazıyor; birim testi (`test_sampling.py`, `{"top_k": True}`) bu kuralı yalnızca saf fonksiyonda ölçüyor, ana giriş yolunda ölçmüyor (§4.2.6 sessiz dönüşüm). NaN, Infinity ve 1e400 sorunsuz: Pydantic bunları geçiriyor, `clean_sampling` düşürüyor ve 422 dönüyor. Bunu da doğruladım.
Çözüm: `dict[str, StrictFloat | StrictInt]` kullanılsın; bool ve dize bu durumda Pydantic 422 alır. Ayrıca `test_assistants_api.py`'ye `{"top_k": true}` için 422 beklentisi eklensin. Not: `temperature` alanı da bugün aynı gevşeklikte. O alan kapsam dışı, yalnızca bilgi olarak yazıyorum.

[ORTA] `Definition` artık hash'lenemiyor, donmuş değer nesnesinin içinde değiştirilebilir dict var
Dosya: backend/modules/studio/contract/definition.py:203 (`sampling: Mapping[str, float] = field(default_factory=dict[str, float])`)
Sorun: Plan tabanında (277460f5) `hash(Definition("strong","x",()))` çalışıyordu, şimdi `TypeError: unhashable type: 'dict'` veriyor. İkisini de kendim koştum. Öteki koleksiyon alanları bu nedenle tuple tutuluyor (§4.2.5 değişmez veri). Ayrıca `apply_template` (`sampling=current.sampling`) aynı dict nesnesini iki tanım arasında paylaştırıyor. Bugün hash kullanan bir yer yok, hedefli testler yeşil; ama sözleşme tipi, sözleşme değişikliği olarak yazılmadan yetenek kaybetti.
Çözüm: en az değişiklikle `field(default_factory=..., hash=False)`. Eşitlik korunur, hash geri gelir. Daha sağlamı `MappingProxyType` ya da sıralı `tuple[tuple[str, float], ...]` tutup `to_dict`'te sözlüğe çevirmek.

[ORTA] API testi bağlama fonksiyonunu monkeypatch'liyor, bağımlılık geçersiz kılma ya da sahte port kullanmıyor
Dosya: backend/tests/portal_api/api/test_assistants_api.py:128 (`monkeypatch.setattr(studio_wiring, "get_model_catalog", ...)`)
Sorun: §9 iç fonksiyonun mock'lanmamasını istiyor. Depoda bağlama modülünü monkeypatch'leyen ilk test bu. Aynı adımın `test_playground_models_api.py` testi `dependency_overrides[get_model_catalog]` kullanıyor. Fark şuradan geliyor: `get_assistants_service`, `get_model_catalog()`'u `Depends` ile almıyor, doğrudan çağırıyor.
Çözüm: `backend/apps/portal_api/wiring/studio.py::get_assistants_service`'e `catalog: ModelCatalog = Depends(get_model_catalog)` parametresi eklensin; test `dependency_overrides` ile yazılsın.

[DÜŞÜK] 422 iletisi ve ayrıntıları kullanıcının gönderdiği anahtar adlarını sınırsız yansıtıyor
Dosya: backend/modules/studio/contract/definition.py:397-399; backend/apps/shared/api/templates.py:61
Sorun: `DefinitionIO.sampling`'de anahtar sayısı ve uzunluğu için sınır yok. İleti `', '.join(dropped)` ile, `details` ise `sampling.<ad>` ile gönderilen her anahtarı geri döndürüyor. Bu içerik sızıntısı değil, yalnızca gereksiz büyüklük.
Çözüm: alanda `max_length=len(SamplingName)` ya da anahtar tipi `SamplingName` olsun; Pydantic bilinmeyen adı kendisi reddeder.

**İstenen noktalar: doğrulananlar**
- `clean_sampling`:
  - aralığın iki ucu dahil;
  - NaN karşılaştırmada düşüyor; ±inf aralık dışı kaldığı için düşüyor;
  - bool `isinstance` ile ayrılıyor;
  - tamsayı alanda `20.0` değeri `20` olarak dönüyor, `20.5` düşüyor;
  - şemada olmayan ad ve `model` / `metadata` gibi denetim alanı adları düşüyor.
- Katalog ayrıştırması:
  - bilinmeyen ad, sınır dışı aralık ve `min ≤ default ≤ max` ihlali reddediliyor;
  - tamsayı adda kesirli değer (`step` dahil) ve bool reddediliyor;
  - sohbet dışı modelde tablo reddediliyor, emekli modelde tablo yok sayılıyor;
  - GPU compose dosyası ve LiteLLM kaydı tablodan etkilenmiyor (testle).
- Sözleşme sınırı: studio, inference'ı yalnızca `modules.inference.contract` üzerinden kullanıyor. Döngü yok; `test_architecture` ve `test_modules` yeşil.
- Çok kiracılık: şema `assistant_sampling(cat)(tenant_id)` ile kiracının `available_models(tenant_id)` listesinden geliyor. `validated` içinde `params.get(self.model, ())` kullanılıyor; rolün kurumda açık olduğunu `_basics` önceden denetliyor.
- Parmak izi: boş `sampling` sözlükte yok, `to_dict` çıktısı ve `STORED_FINGERPRINT` aynı (testle).
- Şablon `template_invalid` alıyor, pazaryeri paketi `_bad` ile reddediliyor. Dışa aktarma `clean = Definition(...)` içine `sampling` koymadığı için alanı yazmıyor. Ops taslakları ham YAML olarak `parse_template`'ten geçiyor; `DefinitionIO` içindeki `sampling: None`'un buraya sızma yolu yok.
- Çalışma anı yolu: `assistant_resolver.py:103` şema vermeden doğruluyor (`_ANY_SAMPLING`). Kayıtlı değer hep sınır içinde olduğu için koşuda 422 riski yok.
- Üretilen tipler: `sampling?:` ile opsiyonel; `samplingNameValues` üretilmiş, henüz tüketicisi yok. `tsc -b` ve iki kural testi yeşil.

**Denetmene**
Not yok.

**Koşulan testler**
- `uv run --frozen pytest -q tests/modules/{studio,inference,marketplace,harness,evaluation,conversations} tests/contracts/{studio,inference} tests/portal_api/api/test_assistants_api.py tests/portal_api/api/test_playground_models_api.py tests/test_architecture.py tests/test_modules.py tests/test_openapi_contract.py` → 0, `1225 passed, 10 skipped, 11 deselected`
- `uv run --frozen pytest -q tests/test_type_checking.py tests/test_code_standard.py tests/test_error_codes.py` → `40 passed`
- `uv run --frozen ruff check .` → 0
- `cd frontend && npx tsc -b --noEmit` → 0
- `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` → 0, `9 passed`
- Koşulmayanlar: tam takım (talimat gereği), `ruff ../evals ../infra`, `npm run gen:types` ile diff (yerine `test_openapi_contract` yeşil).

**Doğrulanamayan risk**
- Arka uç, rolün modeli değişince eski değeri taşıyan tanımın yeniden kaydını 422 ile reddediyor. Plandaki "yeniden kaydedilince değer düşer" kabulü yalnızca ön yüz aynasına bağlı (adım 4b: `cleanSampling`, model değişince formun temizlenmesi). 4b bunu atlarsa, `models.toml` değiştikten sonra bu asistanlarda her düzenleme 422 alır; 4b incelemesinde bakılmalı. Şablon güncellemesindeki 422 yönetici kararıyla kabul edildi; ayrıca yazmadım.
- `is_verified` tanım eşitliğine bakıyor. `sampling` ayarlanan asistan "özel asistan" olur, doğrulanmış rozeti düşer. Bu tutarlı görünüyor ama planda ve docs/03'teki rozet maddesinde yazmıyor.
