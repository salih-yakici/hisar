PLAN SÜRÜMÜ: `f9c44411f4a5f902b5afefbe21985df5bc073aaa` — `docs/planlar/EN2-anayasa-7b.md` (taslak sürüm 2; EN2 sürüm 6 @ `ff679b3a` adım 7b)
KARAR: UYGUN
ÖZET: 1. turun üç şartı da metne doğru işlenmiş. İşlenen öneriler (1, 3, 5) yeni bir çelişki ya da kapı atlatma yolu açmıyor. Yeni metin çapaları bozmuyor: `planner.md:93-95` metni harfiyen aktarılmış, backend-gates metninde yeni yol ya da çit yok, §11 atfı `test_agent_docs` kapsamı dışında.
BULGULAR (önem sırasıyla):
Yok.

Şartların durumu (önceki kayıt `docs/denetim/2026-11-24-en2-7b-anayasa-incelemesi.md`, ŞARTLI UYGUN):
1. Şart 1 (bekleyen satır gerekçesi, §12 / §7.9) → karşılandı. "(eski değer veride kalmış olabilir)" parantezi kalktı. Yeni gerekçe şu: "değer kümede durdukça satır zorunludur; … bekleyen satır çalışma anında haritaya girmez. Eski değerin veride kalması kaynağın göç / veri dönüşümü işidir (§7.9)". Bu, `frontend/src/lib/enum-map.ts:8-12`'deki `known.has(key)` süzgeciyle uyumlu.
2. Şart 2 (test dosyası `enumMap` satırları) → karşılandı.
   - Aynı ifade dört yerde geçiyor: ek 3 madde 3, § 4.2 planner, § 4.3 auditor tasarım madde 11 ve teslim madde 11. İfade: "S18b ve `enum-trial` raporlamaz; plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır".
   - ADR-094 ek 8'deki "kaldırma adımı 3" ile hizalı.
   - Komutu depo kökünden ölçtüm. `enumMap(roleValues` → `frontend/src/features/users/components/users-panel.test.tsx:42` (`PERMS`). `enumMap(documentStatusValues` → eşleşme yok (çıkış 1). Kanıt denemesindeki kaldırma senaryosuyla tutarlı.
3. Şart 3 (B1 tanımı) → karşılandı. Ek 3 madde 5 artık "enum değeri eklemenin ve kaldırmanın kurala uygun yolu yok … madde 2 ve 3 ile kapanır" diyor (`docs/planlar/EN2.md:85` ile aynı).

Öneriler ve çapalar:
- **Öneri 5, `planner.md:93-95`:** taslaktaki "yeni alan" alt maddesini HEAD'deki 93–95. satırlarla `diff` ile karşılaştırdım; fark yok, metin harfiyen aynı.
- **Öneri 1, § 4.5 backend-gates:**
  - Eklenen tek ters tırnaklı ifade `npx vitest run src/features/<özellik>`. Kök öneki yok ve `<…>` içeriyor, bu yüzden kural 1'in dışında.
  - Çit yok (kural 2 uygulanmaz). `npm run` / `make` yok (kural 5 uygulanmaz).
  - Kapıyı genişletiyor, daraltmıyor.
- **Öneri 3, §11 atfı (`docs/ANAYASA.md:757`):** `test_agent_docs` yalnızca `.claude/agents` ve `.claude/skills` dosyalarını tarıyor (`doc_files`), ANAYASA'yı taramıyor. Atıf yalnızca ek 3'ü ekliyor; istisna aynı kapalı liste olarak kalıyor. Ek 3 başlığına bu inceleme kaydının yolu eklenmiş (ek 1 ve düzeltmelerdeki emsal).
- **Yeni ters tırnaklı `git grep …` ifadeleri:** `git` ile başlıyor, yol belirteci değil. Kök önekli yol kuralına takılmıyor.
- **Değişmeyen kısım:** 1. turda doğrulanan § 4.6 çapaları (`status.ts:8`, `schemas.ts:10`) bu sürümde değişmedi. `git diff f9c44411 -- docs/planlar/EN2-anayasa-7b.md` boş.
- **Commit `f9c44411`:** iletisinde `TL onayı: 2026-11-24 — "Onaylıyorum (Önerilen)"` var. 1. tur kaydı aynı commit'te, ilk iki satırı (`PLAN SÜRÜMÜ`, `KARAR`) değişmemiş.

ÖNERİLER (karar etkilemez):
1. `git grep … -- 'frontend/src/**/*.test.*'` depo kökünden koşulmalı. Planner metninde komut `cd frontend && npm run enum-trial …` cümlesinden hemen sonra geliyor. `frontend/` içinden koşulursa yol belirteci hiçbir şeyle eşleşmez ve boş liste "satır yok" gibi okunur. Bu bir sessiz eksik riski. Yürürlük aktarımında "(depo kökünden)" eklenebilir.
2. Yönetici metni hedef dosyalara aktarırken uzun ters tırnaklı ifadeleri (`git grep …`) satır sonunda bölmesin. `test_agent_docs` ters tırnak eşleşmesini satır başına yapıyor (`SPAN`, `[^`\n]+`); bölünen bir ifade komşu ifadelerle yanlış eşleşebilir.
3. 1. turdaki öneri 2 hâlâ geçerli: `test_agent_docs` HEAD'de kırmızı ve 7b push'tan önce yürürlüğe girmeli. Yürürlük commit'inde taslak § 6'daki üç ölçüm çıkış koduyla okunmalı.
