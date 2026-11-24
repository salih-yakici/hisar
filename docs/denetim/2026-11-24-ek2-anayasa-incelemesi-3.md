PLAN SÜRÜMÜ: `9cccfeebf87cf16d8ac9c7fcee7d2291d091c0a0` — `docs/adr/README.md` (ADR-098 ek 1 listesi, ek 2 düzeltme 2), `.claude/agents/{planner,auditor}.md`, `.claude/skills/team-workflow/SKILL.md` (anayasa değişikliği incelemesi 3. tur; taban `d01028d0`)
KARAR: ŞARTLI UYGUN
ÖZET: Ş4 TL kararına ("Aynı commit'te uyum") uygun biçimde işlendi. Bulgu 2 kapandı. Dört metin tutarlı; ek 1 listesi ile `team-workflow` listesi birebir aynı. Ancak yeni kapalı liste kalemi kendi örneğinde bile kaynak commit'ini yeşil tutamıyor: `Record` satırlarındaki yeni `k("…")` / `t("…")` anahtarlarının İngilizce karşılığı `frontend/src/locales/en/*.json`'a girmek zorunda. Bu yol listede yok. Kural yalnızca `tsc`'yi ölçtüğü için bu kırık gözden kaçıyor.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 adım 5 "testler yeşil"; §11 madde 1 (istisna yalnızca kapalı liste)] `.claude/skills/team-workflow/SKILL.md` (kapalı liste, yeni kalem), `docs/adr/README.md` (ek 1 Karar listesi ve ek 2 düzeltme 2), `.claude/agents/planner.md` (enum maddesi) — yeni enum değerinin eşleme satırı çeviri anahtarı taşıyorsa kaynak commit'i ya kırmızı kalıyor ya da sahiplik dışı düzenleme gerekiyor.
   Kanıt:
   - Örnek tüketici `frontend/src/components/shared/wait-phrases/wait-phrase-row.tsx:18-30`. `WAIT_KIND_LABELS: Record<WaitKind, …>` satırlarının hepsi `k("…")` ile yazılmış (ör. `documents: { name: k("Belge arama"), hint: k("Asistan belgelerde ararken") }`).
   - `frontend/src/i18n-keys.test.ts` "koddaki her anahtarın İngilizcesi var" testi her `t(` / `k(` anahtarını `src/locales/en/*.json` içinde arıyor; bulamazsa `expect(missing).toEqual([])` kırılıyor (ADR-023).
   - Yeni değer satırı yeni bir Türkçe anahtar getirir. Bu anahtarın İngilizcesi frontend-engineer'ın yolundaki `locales/en/*.json`'a girmeli, ama bu yol kapalı listede yok. Ayrıca ölçüt ("kaynak adımın commit'inde ön yüz `npx tsc -b --noEmit` yeşil", ADR ek 2 düzeltme ve `backend-gates`) vitest'i kapsamadığı için kırık commit anında görünmüyor.
   Düzeltme (ADR eki ve TL onayıyla, dört metinde aynı):
   - (a) Kalem şöyle genişletilsin: "… yeni değer satırları ve o satırların getirdiği çeviri anahtarlarının `frontend/src/locales/en/*.json` karşılıkları".
   - (b) Ölçüt "ön yüz `npx tsc -b --noEmit` ve `npx vitest run src/i18n-keys.test.ts` yeşil" olsun, ya da `frontend-gates` › Kapı komutlarının test adımı. `backend-gates` maddesi de aynı biçimde güncellensin.
   Başka bir yol TL'nin kararıdır, ör. bu durumda çeviri satırının frontend-engineer'ın aynı aşamadaki adımına bırakılması. Ama o yol da "her commit'te kapılar yeşil" ilkesiyle uzlaştırılmalı.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-24-ek2-anayasa-incelemesi-2.md`):
- Ş4 → kısmen karşılandı.
  - Karşılanan: enum durumu için uygulanabilir yol TL kararıyla yazıldı; kalem ek 1 kapalı listesine ADR ekiyle girdi. Kanıt: ek 2 düzeltme 2, TL onayı "Aynı commit'te uyum (Önerilen)". Ek 1 Karar metni ile `team-workflow` listesi aynı. Planner, team-workflow ve auditor madde 11 aynı kuralı söylüyor; `Bağlı dosya:` ve danışılan frontend-engineer yazılı. Reddedilenler (dayanıklı eşleme: §4.2.6 gerekçeli; her seferinde TL) ve geri dönüş koşulu var.
  - Karşılanmayan: kalem, eşleme satırının zorunlu yan dosyasını (çeviri) kapsamıyor (bulgu 1).
- Bulgu 2 (yeniden adlandırma) → karşılandı. Planner'da "yeni adı ekle (yeni alan kuralı) → tüketici geçer → eski adı kaldır" var; team-workflow ve auditor madde 11'de "ekle → geç → kaldır" var; ADR'de aynı cümle var.

Sorulan noktalar:
- §11 tutarlılığı: §11 madde 1 istisnayı ek 1 kapalı listesine bağlıyor. Liste ADR ekiyle genişletildi; anayasa metni değişmeden tutarlı.
- Ek 1 tutarlılığı: ek 1 "Listeye ekleme ADR ekidir" diyor ve öyle yapıldı. Yeni kalem yol değil, içerik türüyle sınırlı ("o üretilen tipe anahtarlı eşlemelerin yeni değer satırları"). Ek 1'in reddettiği açık uçlu sınıfa girmeyecek kadar dar.
- Ölçümler:
  - Eskime testi `cd backend && uv run pytest tests/test_agent_docs.py -q` → çıkış 0.
  - `python3 .github/scripts/tl_approval.py 2083dce9 HEAD` → çıkış 0, "2 commit denetlendi, 0 sorunlu".
  - Commit yalnızca ADR ve `.claude/` yollarına dokunuyor.
  - 2. tur kaydının ilk iki satırı çıktımla aynı.

UYGUN için şart:
- Ş5: bulgu 1, (a) ve (b) birlikte ya da TL'nin seçtiği eşdeğer yol. Planner, team-workflow, auditor madde 11, backend-gates ve ADR (ek 1 listesi ve yeni ek) tutarlı olmalı.

ÖNERİLER (karar etkilemez):
1. `docs/adr/README.md:4-5` "Mevcut kararı değiştiriyorsan eskisini silme, 'geçersiz kılındı' diye işaretle" diyor. Ek 1 Karar metni yerinde genişletildi; silme yok ve eklenen kalem "(ADR-098 ek 2)" atfını taşıyor. Yine de tarihçe okunurluğu için ek 1'in sonuna "liste ek 2 düzeltme 2 ile genişledi" notu düşülmesi iyi olur.
2. Bu üç turda ortaya çıkan zincir (üretilen tip → eşleme → çeviri) ön yüzdeki enum tüketimini dağınık gösteriyor. 2. turdaki öneri geçerli: üretilen enum'a anahtarlı eşlemeleri tek desene bağlayan bir frontend-engineer planı yazılsın. Bu, ek 2 düzeltme 2'nin geri dönüş koşulunu da tetikler.

Dosyalar: /Users/salihyakici/Documents/hisar/.claude/skills/team-workflow/SKILL.md (satır 125–133), /Users/salihyakici/Documents/hisar/.claude/agents/planner.md (satır 90–101), /Users/salihyakici/Documents/hisar/.claude/agents/auditor.md (madde 11), /Users/salihyakici/Documents/hisar/.claude/skills/backend-gates/SKILL.md (satır 38–40), /Users/salihyakici/Documents/hisar/docs/adr/README.md (satır 4506 ve 4536–4546), /Users/salihyakici/Documents/hisar/frontend/src/i18n-keys.test.ts, /Users/salihyakici/Documents/hisar/frontend/src/components/shared/wait-phrases/wait-phrase-row.tsx (satır 18–30).
