PLAN SÜRÜMÜ: `2083dce916243ea0bd4fa4ca86106a9b933d82f6` — `docs/adr/README.md` (ADR-098 ek 2 düzeltme), `.claude/agents/{planner,auditor}.md`, `.claude/skills/{team-workflow,backend-gates}/SKILL.md` (anayasa değişikliği incelemesi 2. tur; taban `79f83b1c`)
KARAR: ŞARTLI UYGUN
ÖZET: Ş1 ve Ş3 karşılandı, öneriler 1–3 uygulandı. Ş2'nin bir kalemi karşılanmadı: "mevcut alana yeni enum değeri → önce tüketici uyumu" sırası, depodaki baskın tüketici deseninde (`Record<ÜretilenEnum, …>`) TypeScript'te uygulanamıyor. Bu durumda kurala uygun bir yol hâlâ yok, yani boşluk o durum için açık.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 adım 5 "testler yeşil"; §10 Yapay zekâ asistanlarına özel "Bulduğun boşluğu varsayımla doldurma"] `.claude/agents/planner.md` (ek 2 maddesi, "mevcut alana yeni enum değeri → önce tüketici uyumu (tüketici adımı aynı aşamada önce gelir)"), `docs/adr/README.md` (ek 2 düzeltme, aynı cümle), `.claude/skills/team-workflow/SKILL.md` ("yeni enum değeri … önce tüketici"), `.claude/agents/auditor.md` madde 11 — kuralın yazdığı sıra uygulanamıyor.
   Kanıt:
   - Tüketici deseni: `frontend/src/components/shared/wait-phrases/wait-phrase-row.tsx:14` `WaitKind = components["schemas"]["WaitKind"]`, `:18` `Record<WaitKind, …>`. Aynı desen `features/auth/types.ts:6` `TenantStatus` (üretilen) için de var.
   - Deneme (oturum dizininde, `frontend/node_modules/.bin/tsc --strict`, çıkış 2):
     - Tür henüz yeni değeri içermiyorken tüketicinin yeni anahtarı yazması → `TS2353 Object literal may only specify known properties, and 'c' does not exist in type 'Record<Kind, string>'`. `satisfies` ile de aynı hata.
     - Tür yeni değeri içerip anahtar eksikken → `TS2741 Property 'c' is missing`.
   - Sonuç: "önce tüketici" adımı derlenmez; "önce kaynak" adımı tüketiciyi kırar. Planner ek 2'ye uysa bile kırmızı commit ya da sahiplik dışı düzenleme kaçınılmaz. Bu, RM boşluğunun aynısı.
   Düzeltme: enum durumu için uygulanabilir bir yol TL kararıyla yazılsın. Yazılana kadar kural bu durumda "planner durur, TL'ye sorar" desin ve durum §17'ye açık boşluk olarak girsin. Seçenekler (karar TL'nin):
   - (i) Tüketicinin ön adımı eşlemeyi bilinmeyen değere dayanıklı yapar (ör. eksik anahtar için açık yedek). Bu bütünlük denetimini gevşetir; §4.2 sessiz hata açısından gerekçe ister.
   - (ii) Yalnızca bu durum için tüketici uyumu kaynak commit'ine girer. Bu kapalı listeye ek demektir (ek 1 kuralı, ADR eki).
   - (iii) Yeni değer şemaya, tüketici adımı aynı commit dizisinde hemen ardından gelecek biçimde açılır ve aradaki kırmızı commit kabul edilir. Bu §10 "testler yeşil" ile çelişir, TL istisnası ister.
2. [ANAYASA §7.9] `.claude/agents/planner.md` "alan kaldırma / yeniden adlandırma / tip daraltma → önce tüketici, sonra sözleşme" — yeniden adlandırmada tüketici, henüz var olmayan yeni adı önce kullanamaz. Gerçek sıra: yeni ad eklenir (yeni alan kuralı, `T | None = None`) → tüketici geçer → eski ad kaldırılır. Düzeltme: yeniden adlandırmanın "ekle + kaldır" olarak ayrıştığı bir yan cümleyle yazılsın. Düşük önem; bulgu 1 ile aynı commit'te kapatılabilir.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-24-ek2-anayasa-incelemesi.md`):
- Ş1 → karşılandı. Ölçüt "kaynak adımın commit'inde `npx tsc -b --noEmit` yeşil"; yeni alan varsayılan değersiz `T | None = None`, `*.gen.ts`'te `?:`. openapi-typescript `--default-non-nullable` varsayılanı `true` kanıtı ADR'de (openapi-ts.dev/cli ile 1. turda doğrulandı). Planner, team-workflow ve ADR metinleri tutarlı.
- Ş2 → kısmen karşılandı. Genel ilke ve üç durum yazıldı; planner sıralama maddesi ekleme / kaldırma ayrımına göre düzeltildi. Enum durumu uygulanamıyor (bulgu 1), yeniden adlandırma eksik (bulgu 2).
- Ş3 → karşılandı. "Dış şemada daraltma `public-api-engineer` onayı ve docs/03 › Hata kodu değişiklikleri duyurusu ister": planner ve ADR'de var.
- Öneri 1 (auditor madde 11), öneri 2 (daraltma adımı ya da gerekçeli "daraltılmayacak" notu zorunlu), öneri 3 (`backend-gates` üretilen tip değişince ön yüz `tsc -b`, kırılırsa commit'leme ve bildir) → uygulandı.

Ölçümler:
- Eskime testi `cd backend && uv run pytest tests/test_agent_docs.py -q` → çıkış 0.
- `python3 .github/scripts/tl_approval.py HEAD~2 2083dce9` → çıkış 0, "2 commit denetlendi, 0 sorunlu".
- Commit yalnızca ajan dışı yollara (ADR, `.claude/`) ve kayda dokunuyor; `Denetim:` satırı gerekmez. 1. tur kaydının ilk iki satırı çıktımla aynı.
- §11 ve ek 1 tutarlılığı: değişmedi, çelişki yok. Sahiplik istisnası eklenmiyor; kapalı liste aynı.
- ADR biçimi: düzeltilmiş karar, gerekçe (kanıtlı), reddedilenler (ek 2'den geçerli), geri dönüş koşulu (ek 2'den geçerli) var. Bulgu 1 için seçilen yol ADR'ye ek kalem olarak yazılmalı.

UYGUN için şart:
- Ş4: bulgu 1. Enum durumu ya TL'nin seçtiği uygulanabilir yolla yazılır ya da açıkça "durup TL'ye sor" denir ve §17'ye satır eklenir. Bu, planner, team-workflow, auditor madde 11 ve ADR'de tutarlı yapılır; bulgu 2 de aynı commit'te kapatılır.

ÖNERİLER (karar etkilemez):
1. Bulgu 1'in kalıcı çözümü için ön yüzde üretilen enum'u anahtar alan eşlemeleri tek bir desene bağlansın. Yeni değer geldiğinde nerelerin değişeceği o zaman tek bir listeden görülür. Bu frontend-engineer planıdır, bu ekin konusu değil.

Dosyalar: /Users/salihyakici/Documents/hisar/.claude/agents/planner.md, /Users/salihyakici/Documents/hisar/.claude/agents/auditor.md, /Users/salihyakici/Documents/hisar/.claude/skills/team-workflow/SKILL.md, /Users/salihyakici/Documents/hisar/.claude/skills/backend-gates/SKILL.md, /Users/salihyakici/Documents/hisar/docs/adr/README.md (ek 2 düzeltme, satır 4524 ve sonrası), /Users/salihyakici/Documents/hisar/frontend/src/components/shared/wait-phrases/wait-phrase-row.tsx (satır 14, 18).
