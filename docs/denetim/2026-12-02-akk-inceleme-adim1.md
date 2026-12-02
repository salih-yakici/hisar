Sonuç: GEÇER. KRİTİK ya da YÜKSEK bulgu yok, adım 2'ye (frontend) geçilebilir.

İncelenen: ec78e3ff (claude/akk). Plan: docs/planlar/AKK.md @ 77fb6c4e, adım 1. Kayıt: docs/denetim/2026-12-02-akk-tasarim-4.md (UYGUN).

**Bulgular**

[DÜŞÜK] `phase` alanı değer kümesi olduğu hâlde çıplak `str`
Dosya: /Users/salihyakici/Documents/hisar/backend/apps/portal_api/api/views/schemas.py:228
Sorun: Alan bugün yalnızca `"guard"` alıyor. Değer kümesi alanının çıplak `str` olmaması gerekir (review-format › Tip tasarımı, §4.2.5). Şimdilik bir etkisi yok. Plan (Tasarım §2) alanı bilerek `str | None` diye yazdı ve denetmen onayladı; yanındaki `reason` alanı da `str`, yani kod plana uygun. Etkisi şu: üretilen tipte `phase?: string | null` var, bu yüzden adım 2'deki `phase === "guard"` karşılaştırmasını derleyici denetleyemez.
Çözüm: Bu adımda değişiklik gerekmiyor. İleride bir plan alanı `Literal["guard"] | None` yapabilir ya da `StrEnum`'a geçirebilir. Bu, alanı daraltmak olduğu için önce tüketici değişmeli (ADR-098 ek 3).

**İstenen noktalarda doğrulananlar**
- **Şema ve geriye uyum:** `k` Literal'ına `"route"` eklendi. Yeni alanlar `search: bool | None = None` ve `phase: str | None = None`; ikisinin de varsayılanı `None`, üretilen tipte `?:` olarak çıkıyor (ek 2'ye uygun). Eski çizelge satırlarında bu anahtarlar yok, yani `None` dönüyorlar. Var olan `test_runs_list_filters_and_detail_timeline` (eski beş satır) yeşil. `usage.py:146` `RunEventOut(**e)` değişmeden yeni alanları alıyor, etki haritasıyla tutarlı.
- **Test 500 ile 200'ü gerçekten ayırıyor:** Eski Literal, `k='route'` için `literal_error` veriyor; bunu ayrıca koşup gördüm. İstemci `httpx.ASGITransport` kullanıyor, bu yüzden eski kodda istek ya istisnayla düşer ya da 500 döner; iki durumda da `assert r.status_code == 200` kırılır. Test ayrıca iki route biçimini de, `search`, `reason` ve `phase` alanlarını da (routed için `None`, guard için `"guard"`) değeriyle kontrol ediyor. Eski şemayla testi koşmadım, git durumunu değiştirmemek için.
- **Üretilen tipler yalnızca beklenen farkı içeriyor:** `openapi.json` ve `api-types.gen.ts`'teki fark docstring, `k` birleşimine `"route"`, `phase` ve `search` alanları ile `runEventOutKValues` dizisinden ibaret. `npm run gen:types` sonrası `git diff --exit-code` 0, yani güncel. İki `Bağlı dosya:` satırı iletide var (kapalı liste).
- **İçerik loglanmıyor (§7.7):** Yeni alanlar boolean karar ile faz etiketi; docstring "Girdi / çıktı yok" diyor. Yeni log satırı yok.
- **Kapsam:** Değişen 5 dosya, plan adım 1'in listesiyle aynı (schemas.py, test, docs/03:1246, iki üretilen dosya). Kapsam dışı değişiklik yok. docs/10:108 plana göre adım 2'nin işi. Sahiplik doğru: değişikliği platform-engineer yaptı, üretilen dosyalar kaynağa bağlı.
- **Kaynak adımı tüketiciyi kırmıyor (ADR-098 ek 2, ek 3):** `tsc -b` ile enum-maps ve i18n-keys testleri yeşil (aşağıda).

**Denetmene:** yok.

**Koşulan testler**
- `uv run --frozen pytest -q tests/portal_api/api/test_run_trace_api.py tests/test_openapi_contract.py` → çıkış 0, 6 test geçti.
- `uv run --frozen ruff check` (değişen iki Python dosyası) → 0.
- `cd frontend && npx tsc -b --noEmit` → 0.
- `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts src/features/analytics` → 0, 13 dosya ve 45 test geçti.
- `npm run gen:types && git diff --exit-code -- src/lib/api-types.gen.ts src/lib/ops-api-types.gen.ts` → 0.
- Tam pytest ve tam vitest koşulmadı: kural gereği tam koşu teslim kapısından önce yapılır.
- `tl_approval.py` koşulmadı.

**Doğrulanamayan risk:** Adım 2 gelene kadar route satırı ekranda `default` dala, yani "Yedek modele geçildi" etiketine düşüyor. Plan bunu biliyor ve kabul etmiş (push öncesi, hat içinde kalıyor). Adım 2'de `case "route"` dalı ve kesin karşılıklılık denetimi yazılmazsa bu yanlış etiket kalıcı olur.
