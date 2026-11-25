PLAN SÜRÜMÜ: `4326d45c3565ba7d18cf171d03b26fbaaf311f2d` — `docs/planlar/SON.md` (sürüm 3)
KARAR: ŞARTLI UYGUN
ÖZET: Önceki tasarım kaydının (`docs/denetim/2026-11-25-son-tasarim.md`) yedi şartı ve üç önerisi plana işlenmiş. TL kararları K7 ve K8 de plana doğru yansımış. TL onay satırı var ("Onaylıyorum (Önerilen)"). Plandaki yeni iddiaları kaynak dosyalarda kendim doğruladım. İki küçük metin hatası kaldı:
- X1, `.claude/agents/public-api-engineer.md:3`'teki bölüm adını atlıyor; bu yüzden kendi kabul ölçütünü sağlayamaz.
- D1 madde 4 ve tablo görev otonomisi özeti için yanlış işlevi gösteriyor.
İkisi de tek satırlık düzeltme.

BULGULAR (önem sırasıyla):

1. [ADR-098 ek 5 madde 5 (taslak); SON-anayasa § 10g] `docs/planlar/SON.md` X1 satırı — X1 kendi kabul ölçütünü karşılayamaz.
   - X1'in dosya listesi `public-api-engineer.md`'den yalnızca `:32,111,123` satırlarını sayıyor. Taslak § 10g de ":3 açıklama satırı bölüm adını anmıyor; değişmez" diyor.
   - Kanıt: `.claude/agents/public-api-engineer.md:3` → "değişiklik duyurusu (docs/03 › Hata kodu değişiklikleri)". `sed -n 1,5p … | grep -c` → 1.
   - Sonuç: X1'in kabulü `git grep -n "Hata kodu değişiklikleri" -- .claude` 0 olamaz. Ya kabul ölçütü kırılır ya da onaysız metin değiştirilir.
   - Düzeltme: `:3` satırı X1'in dosya listesine ve taslak § 10g'ye eklenmeli: "› Hata kodu değişiklikleri" → "› Dış sözleşme değişiklikleri".

2. [ANAYASA §12 kanıt; DÜŞÜK] `SON.md` Bugün § 1 tablosu ve D1 madde 4 — görev otonomisi özeti "`hisar_core.digest`" ile yeniden kurulacak deniyor. Bu yanlış işlev.
   - Gerçek işlev `modules.platform.contract.digest`: `canonical_digest(value, default=str)[:32]` (`modules/platform/contract/core.py:280–282`; çağıran `task_autonomy.py:25,72,85`).
   - `hisar_core.digest.canonical_digest` doğrudan kullanılırsa özet farklı çıkar. Bu durumda bekleyen bütün `task_autonomy` istekleri bayatlar. P5'in kabul testi (iii) hatayı yakalar, ama planın bu iddiası yanlış.
   - Düzeltme: iki yerde de işlev adı `modules.platform.contract.digest` olarak yazılmalı.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-25-son-tasarim.md`, ŞARTLI UYGUN):
- **1. Parmak izi kapsamı → karşılandı.**
  - Bugün § 1'deki tabloda sürüm sütunu (`0036:48`), `records.py:68`, `publishing.py`, `evaluation_service.py:151`, `task_gate.py:56,66`, `eval_runs.draft` ve iki türden bekleyen dört göz isteği var.
  - `catalog_template_versions` ölçülmüş: `template_export.py:48–62` belgeye `voice` yazmıyor; doğruladım.
  - P5'in kabul testleri (i)–(viii) var, K7 eklenmiş, `audit_log` dokunulmaz.
  - Emsal `0076_english_tool_names.py` var.
  - Kalan tek hata bulgu 2'deki işlev adı.
- **2. T1 → karşılandı.** K8 ile T1 ve D4 çıktı. P2'deki `tables_in` başvurusu kalktı; kural ve algılayıcılar bugünkü gibi kalıyor.
- **3. `.claude` yolu → karşılandı.**
  - V3'ün dosya listesinde `public-api-engineer.md:163` var (yalnızca yol; ek 5 madde 5).
  - `voice-engineer.md:126–128` A2 § 14'e girmiş.
- **4. Sahipler arası zincir → karşılandı.** İlke'de zincir noktaları adım adım yazılı (F1, V3, P5, V4, O1, T3). Sıra şemasında `[r]` işaretleri var ve adım satırları bunlarla tutarlı.
- **5. Test tüketicileri sahibiyle → karşılandı.** Tablo eklenmiş:
  - platform testleri P5'e girmiş; V3'ün bunları kırmadığı da yazılı;
  - `tests/fixtures/db.py:233` yeni adım T4'e, sahibi test-engineer'a verilmiş.
- **6. Yetki kaynağı ve kapsamı → karşılandı.**
  - A0 kaydı `docs/denetim/2026-11-25-tl-karar-son-kapanis.md` commit'li ve TL'nin sözü aynen yazılı: "İkisi de olsun (Önerilen)"; SON teyidi "Onaylıyorum (Önerilen)".
  - Kayıtta kapsam yalnızca SON. Yürürlük A1'den sonra. Sınırlar ek 5 madde 1 ile aynı.
  - TL'nin BK'deki soru metni daha geniş örnekler içeriyor (başka sahibin dosyasında içe aktarma satırı, rol dosyasının daralması). Kayıttaki sınırlar ve ek 5 (c) bunları dışarıda bırakıyor; geçerli olan dar metin.
  - `lib/roles.ts` ve `webhooks.py` yöneticiye bırakılanlar listesinden çıkmış.
- **7. F0 A1'e bağlı → karşılandı.** Tabloda, şemada ve "A1 öncesi" listesinde F0 A1'e bağlı.
- **8. Bastırma dosyası → karşılandı.** Dosya "silinir" (tek yol). F4e'de `eslint.config.js:32–33` güncelleniyor. §15 giriş paragrafı A2 § 12'de.
- **Öneriler → işlenmiş.** `report.py:108` G2'de; anahtarsız tanım P5 testi (vi).

ÖNERİLER (karar etkilemez): yok.

Koşulan testler / ölçümler:
- `git show -s 4326d45c` → TL onay satırı var.
- `git diff 46ac1301 4326d45c -- docs/planlar/SON.md` okundu.
- Kaynakta doğrulananlar: `task_autonomy.py:25,72,85`, `platform/contract/core.py:280`, `publishing.py:133–152` (`tested.fingerprint`), `template_export.py:35–62`, `0076` başlığı, `public-api-engineer.md:3`.
- Takım koşulmadı (tasarım kapısı).

Doğrulanamayan risk: yok.
