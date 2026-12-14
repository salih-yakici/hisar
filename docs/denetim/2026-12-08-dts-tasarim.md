PLAN SÜRÜMÜ: `ad6df278702e741b40edcd7743ce3800b66f355b` — `docs/planlar/DTS.md` (sürüm 1)
KARAR: UYGUN
ÖZET: Ortak `PageHeader` eylem kabındaki `shrink-0` sınıfı `min-w-0 flex-wrap` ile değiştiriliyor. Bu, kök nedeni flexbox'ın kendi sarma mekanizmasıyla gideren tek satırlık bir yerleşim düzeltmesi. Bileşenin adı, imzası ve DOM sırası değişmiyor. Sözleşme, veri ve bağımlılık değişikliği yok. Plandaki olgu iddialarını worktree'de kendim ölçtüm, hepsi doğru çıktı. Anayasa ihlali bulmadım.
BULGULAR (önem sırasıyla):
Yok.
Doğrulananlar (kanıt, HEAD = ad6df278):
- TL onayı: plan commit iletisinde `TL onayı: 2026-12-08 — "Alt satıra geçsin, onaylı (Önerilen)"` satırı var (§10). `git diff 15288130 ad6df278 --stat` yalnızca `docs/planlar/DTS.md` dosyasını gösteriyor.
- Kök neden: `frontend/src/components/shared/page-header.tsx:24` satırı `<div className="flex shrink-0 items-center gap-2">`, dış kap ise `:17` satırında `flex flex-wrap items-start justify-between gap-4`. Plan bunları doğru alıntılıyor. Düzeltme flexbox'ın doğru mekanizmasını kullanıyor: satır kırılması kuramsal boyuta (max-content) göre yapılıyor, bu yüzden geniş ekranda yerleşim aynı kalıyor. Kap kendi satırına inince daralabiliyor ve sarıyor. Yama değil, kök neden kaldırılıyor (§1.1). Dar ekran için ayrı dal, gizleme ya da kaydırma eklenmiyor.
- Tüketiciler (§10 etki haritası): `git grep -l PageHeader -- frontend/src` 50 dosya buluyor. Bunlardan biri tanımın kendisi, biri de `auth-heading.tsx:6` içindeki yorum. Geriye 48 JSX tüketicisi kalıyor. `<PageHeader … actions=` bloklarını ayrıca taradım: 18 dosya çıktı ve planın listesiyle birebir aynı. Hepsinin sahibi frontend-engineer.
- Testler: `git grep -n "shrink-0\|flex-wrap" -- 'frontend/src/**/*.test.*' 'frontend/e2e/**'` boş döndü. E2E seçicileri (`frontend/e2e/assistants.spec.ts:120,124,133`, `evaluations.spec.ts:56–58`) rol ve ada bakıyor, sınıfa bakmıyor. Bu yüzden değişiklikten etkilenmezler.
- `assistant-wizard.tsx:214` iç sarmalı ve `stepper.tsx:28` `overflow-x-auto` iddiaları doğru. design-dna:165 maddesi ("390×844 … yatay taşma yok") yazılı ve plan bu kuralı yerine getiriyor.
- §6 hazır çözüm notu yeterli: Tailwind/flexbox yığında var, madde 0 gereği düzeltme ortak bileşende yapılıyor ve ikinci kopya üretilmiyor. Yeni bağımlılık yok (§8). Kural kapsamı (madde 10) ve şema (madde 11) etkilenmiyor. §9 test planı uygun: jsdom yerleşim hesaplamıyor, bu yüzden yerleşimin kanıtı tarayıcıdaki ölçüm. Hedefli vitest, tsc, lint ve prettier koşuları planda. E2E planlanmamış, doğru.
Şartların durumu (önceki kayıt varsa): Önceki kayıt yok.
TESLİM NOTLARI (yalnızca KARAR: UYGUN'da; teslimde doğrulanır): yok
ÖNERİLER (karar etkilemez):
- Kabul 3 "Düğmeli başlığı olan öteki sayfalar" diyor, adım 1 ise 18 tüketiciden 5'ini ölçüyor. İçinde `AnalyticsNav` bulunan analitik sayfalarında (`calls-page`, `records-page`, `analytics_.runs.index`) eylem grubu en geniş olanlar. Bunlardan birinin de 390'da ölçülmesi kabul 3'ün kanıtını güçlendirir.
