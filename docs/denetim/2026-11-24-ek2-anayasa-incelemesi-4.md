PLAN SÜRÜMÜ: `67635cc3547621025ee61d2de3a0da1ce4e09b6b` — `docs/adr/README.md` (ADR-098 ek 1 listesi, ek 2 düzeltme 3), `.claude/agents/{planner,auditor}.md`, `.claude/skills/{team-workflow,backend-gates}/SKILL.md` (anayasa değişikliği incelemesi 4. tur; taban `9cccfeeb`)
KARAR: UYGUN
ÖZET: Ş5'in (a) ve (b) kalemleri uygulandı. ADR-098 ek 2 ve üç düzeltmesiyle RM teslim kaydındaki boşluk kapandı: yeni alan, yeni enum değeri, kaldırma / daraltma ve yeniden adlandırma durumlarının her biri için kaynak commit'ini yeşil tutan, kurala uygun bir yol var. Metin §7.9, §11 madde 1 ve ek 1 ile tutarlı. Ölçüt komutları çalışıyor ve çıkış kodları 0.

BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-24-ek2-anayasa-incelemesi-3.md`):
- Ş5 (a) → karşılandı.
  - Kapalı liste kalemi artık "bu satırların getirdiği çeviri anahtarlarının `frontend/src/locales/en/*.json` karşılıkları"nı da kapsıyor.
  - Ek 1 Karar listesi ile `team-workflow` listesi birebir aynı. Ölçüm: iki metinden "yalnızca … (ADR-098 ek 2)" aralığı çıkarılıp karşılaştırıldı, sonuç `True`.
  - Planner'ın enum maddesi aynı kapsamı söylüyor.
- Ş5 (b) → karşılandı. Ölçüt "ön yüz `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts` yeşil". Bu ölçüt dört yerde aynı: planner, team-workflow, backend-gates (`&&` zinciri ve "commit'leme, yöneticiye bildir") ve auditor madde 11.
- 3. tur öneri 1 → karşılandı. "Ek 1'in listesi ek 2 düzeltme 2 ve 3 ile genişledi" notu ek 2 düzeltme 3'te.
- Önceki şartlar Ş1–Ş4 ve 2. tur bulgu 2 → karşılandı (2. ve 3. tur kayıtları). HEAD metninde de duruyor: varsayılan değersiz `T | None = None` ve openapi-typescript kanıtı; dış şema daraltmasında public-api-engineer onayı ve docs/03 duyurusu; yeniden adlandırma için ekle → geç → kaldır.

Ölçümler:
- `cd backend && uv run pytest tests/test_agent_docs.py -q` → çıkış 0.
- `cd frontend && npx tsc -b --noEmit` → çıkış 0.
- `cd frontend && npx vitest run src/i18n-keys.test.ts` → çıkış 0, "Test Files 1 passed (1), Tests 4 passed (4)". Ölçüt komutu yazıldığı biçimde çalışıyor.
- `python3 .github/scripts/tl_approval.py d01028d0 HEAD` → çıkış 0, "2 commit denetlendi, 0 sorunlu".
- Commit yalnızca ADR, `.claude/` ve kayıt yollarına dokunuyor; `Denetim:` satırı gerekmiyor.
- 3. tur kaydının ilk iki satırı çıktımla aynı.

Sorulan noktalar (son durum):
- Boşluk kapandı mı: evet. Her durum için bir yol var.
  - Yeni alan → `T | None = None`.
  - Yeni enum değeri → eşleme ve çeviri satırları kaynak commit'inde, kapalı liste kalemiyle.
  - Kaldırma / daraltma → önce tüketici.
  - Yeniden adlandırma → ekle → geç → kaldır.
- ADR biçimi: Ek 2 ve düzeltmeleri birlikte karar, gerekçe (birincil kaynak ve TS2353 / TS2741 / ADR-023 kanıtı), reddedilenler ve geri dönüş koşulunu yazıyor.
- §7.9: ekle → dağıt → kaldır yönüyle uyumlu.
- §11 ve ek 1: istisna yalnızca kapalı listede; kalem ADR ekiyle eklendi. Ek 1'in "Listeye ekleme ADR ekidir" kuralına uyuldu; kalem içerik türüyle dar tutuldu.

ÖNERİLER (karar etkilemez):
1. `docs/adr/README.md:4-5` "eskisini … 'geçersiz kılındı' diye işaretle" diyor. Ek 2'nin ilk Karar cümlesi ("ilk adımda isteğe bağlı çıkar") düzeltme 1 ile anlam olarak değişti, ama ilk metinde bir işaret yok. Okuyan kişi yalnızca ek 2'yi okursa eski ölçütü uygulayabilir. Ek 2 başlığının sonuna "(düzeltme 1–3 ile güncellendi)" notu düşülmesi iyi olur.
2. `team-workflow`'daki özet madde ("yeni enum değerinde ön yüz eşleme satırları kaynak commit'ine") çeviri karşılıklarını ayrıca anmıyor, kapalı listeye atıf veriyor. Bu tutarlı, ama aynı satıra "ve çeviri karşılıkları" eklenirse okuması kolaylaşır.
3. 2. ve 3. turlardaki öneri hâlâ geçerli: üretilen enum'a anahtarlı eşlemeleri tek desene bağlayan bir frontend-engineer planı. Bu plan ek 2 düzeltme 2'nin geri dönüş koşulunu tetikler ve kapalı listeyi yeniden daraltır.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/adr/README.md (satır 4506 ve 4515–4553), /Users/salihyakici/Documents/hisar/.claude/agents/planner.md (satır 89–101), /Users/salihyakici/Documents/hisar/.claude/agents/auditor.md (madde 11), /Users/salihyakici/Documents/hisar/.claude/skills/team-workflow/SKILL.md (satır 125–133), /Users/salihyakici/Documents/hisar/.claude/skills/backend-gates/SKILL.md (satır 38–40).
