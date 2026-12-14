PLAN SÜRÜMÜ: `ad6df278702e741b40edcd7743ce3800b66f355b` — `docs/planlar/DTS.md` (sürüm 1)
KARAR: UYGUN
ÖZET: ee21e762..47710dd4 aralığında tek commit var ve planın tek adımını birebir uyguluyor. `frontend/src/components/shared/page-header.tsx:24` satırındaki eylem kabında `flex shrink-0` yerine `flex min-w-0 flex-wrap` yazılmış. Kapsam planla aynı. Tasarım kaydı UYGUN; plan ve kayıt o sürümden beri değişmemiş. Ölçüm planın kabul ölçütlerini karşılıyor. Anayasa ihlali bulmadım.
BULGULAR (önem sırasıyla):
Yok.
Ölçümler (kendim yaptım):
- Kapsam: `git diff --stat ee21e762..HEAD` sonucu 1 dosya, +1/-1. Değişen satır planın "Tasarım" bölümündeki sonra hâliyle aynı. Ad, imza ve DOM sırası değişmemiş.
- Kapı koşulları (§10): `git diff --quiet ad6df278 HEAD -- docs/planlar/DTS.md` 0 döndü. Kayıt `docs/denetim/2026-12-08-dts-tasarim.md` ee21e762'de eklenmiş, sonra değişmemiş; ilk satırları PLAN SÜRÜMÜ ad6df278 ve KARAR: UYGUN. `python3 .github/scripts/tl_approval.py ee21e762 HEAD` 0 döndü ("1 commit denetlendi, 0 sorunlu"). Commit iletisinde `TL onayı:` ve `Denetim: … @ ad6df278` satırları var.
- Sahiplik (team-workflow): yalnızca `frontend/` yoluna dokunuluyor, sahibi frontend-engineer. Bağlı dosya, istisna ya da taban dosyası değişikliği yok (§15 madde 32 uygulanmıyor).
- Ön yüz kapıları, 47710dd4'te hedefli olarak:
  - `npx tsc -b --noEmit` 0
  - `npx eslint` ve `npx prettier --check` (değişen dosya) 0
  - `npx vitest run src/features/assistants src/features/collections src/architecture.test.ts src/code-standard.test.ts src/enum-maps.test.ts` 0
  - Tam koşunun sonuçlarını (lint 0, prettier src e2e 0, vitest 176/759, vite build 0) yöneticinin raporundan aldım. Değişiklik yalnızca bir sınıf dizgesi olduğundan hedefli koşuyla tutarlı.
- Kabul ölçütleri 1–3 (görüntüler `scratchpad/dts-ekran/`, boyutlar `sips` ile okundu):
  - 390 genişlikte önce → sonra: asistan 421 → 390, analitik 521 → 390, çağrılar 523 → 390, kayıtlar 445 → 390.
  - Arşivdeki asistan, görevler, koleksiyon, şablon ve skiller önce de sonra da 390.
  - Koyu temada 390 genişlikteki asistan görüntüsü var.
  - 1440 genişlikte yedi sayfanın önce ve sonra görüntüleri bayt düzeyinde aynı (`cmp`).
  - Asistan 1440 görüntülerinin baytları farklı, ama yükseklik aynı (1252 / 1244). Düğmeler başlık satırında tek sıra; bunu görüntüye bakarak doğruladım.
  - Tasarım kaydındaki öneri (bir analitik sayfasının da ölçülmesi) karşılanmış: genel bakış, calls ve records sayfaları ölçüldü.
- Etki haritası (§10): planda adı geçen 18 `actions` tüketicisinin adı, imzası ve DOM'u değişmiyor. E2E ve birim testlerin seçicileri rol ve adla çalışıyor, değişiklik gerekmiyor. Haritada olup dokunulmayan tüketicilerin gerekçesi planda yazılı.
- Yama (§1.1): kök nedeni oluşturan `shrink-0` kaldırılmış. Dar ekran için ek kural, gizleme ya da kaydırma eklenmemiş.
Şartların durumu (önceki kayıt varsa): Tasarım kaydında şart yok.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok
ÖNERİLER (karar etkilemez):
1. Erişim paneli Escape ile kapanınca odak düğmeye dönmüyor. Planın görsel doğrulama listesinde bu madde vardı ("Escape ile kapanınca odak düğmeye döner"), fakat Sayfa 1'deki kabul ölçütü 4'te yok ve sorun bu değişiklikten önce de vardı (yönetici bildirdi). Ayrı iş olarak TL'ye sorulması uygun.
2. `assistant-wizard.tsx:214`'teki iç `flex flex-wrap` sarmalı artık gereksiz. Plan bunu bilerek kapsam dışında bıraktı; ayrı bir temizlik işinde ele alınabilir.
