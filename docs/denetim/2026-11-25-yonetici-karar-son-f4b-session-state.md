# Yönetici kararı — SON F4b: `lib/session-state.ts:22` girdisi F4e'ye (2026-11-25)

- Plan: `docs/planlar/SON.md` sürüm 4 @ 5b70276a (UYGUN `2026-11-25-son-v4-tasarim.md`); kural: ADR-098 ek 5 madde 1.
- Bağlam (frontend-engineer): `lib/session-state.ts:22` (`JSON.parse(raw) as T`) F4b sayımındaki 23 lib yerinden biri;
  ADR-094 ek 10 izin listesinde yok, kodla düzelmeli. Düzeltme `readSession<T>` / `useSessionState<T>` imzasına
  ayrıştırma işlevi ekler ve üç çağıranı değiştirir; üçü de F4e kapsamındaki özellik dosyaları
  (`features/assistants/components/assistant-wizard.tsx`, `features/assistants/playground-memory.ts`,
  `features/assistants/components/assistant-mode.tsx`). F4b'nin dosya listesi (lib, components, app) özellik dosyası
  içermez.
- Karar: girdi F4e'de, üç çağıranla aynı commit'te düzeltilir. F4b sayımı 23 → 22 lib yeri, F4e 27 → 28 yer. Kabul
  ölçütü (F4e sonunda taban 0, bastırma dosyası silinir) ve iki adımın dosya listeleri değişmez; aynı sahip, aynı hat,
  plan sırası (F4b → F4e) aynen.
- Sınır kontrolü (ek 5 madde 1): davranış, sözleşme, dış yüzey, veri, bağımlılık, kabul ölçütü, test planı, sahiplik
  değişmez. Sihirbaz taslağının ayrıştırıcısı (yarım taslak alanları düşmez) F4e'de davranış korunarak yazılır; davranış
  değişikliği gerekirse TL'ye sorulur.
- Uygulayan commit'ler (F4b ve F4e) iletisinde: `Yönetici kararı: docs/denetim/2026-11-25-yonetici-karar-son-f4b-session-state.md`.
