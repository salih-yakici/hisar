# TL kararı — GS 5b: plan dosya listesi dışındaki üç dosya

Tarih: 2026-11-27

Bağlam: adım 5b uygulamasında plan sürüm 14'ün 5b dosya listesinde olmayan üç dosyaya dokunmak gerekti:
`frontend/src/features/assistants/components/assistant-wizard.tsx` (yeni form alanı `outcome`'un başlangıç değeri),
`frontend/src/features/analytics/api.ts` (CSV adresi, `voice/api.ts` `batchCsvUrl` emsali),
`backend/tests/contracts/world.py` (sahte kurum dünyasının etkin kısıtlarına `voice_call_analysis`; sahip test-engineer).
Ayrıca önceki sihirbaz kaydedilen asistanın sonuç şemasını siliyordu (form şemayı taşımıyordu); 5b ile düzeldi.

TL'ye soru: "… Bu üç dosyayla 5b'yi commit edeyim mi?" (seçenekler: "TL istisnasıyla commit (Önerilen)", "Önce göster")

TL'nin sözü (aynen): "TL istisnasıyla commit (Önerilen)"

Karar: üç dosya 5b commit'ine `TL istisnası:` satırıyla girer (ön yüz dosyaları frontend-engineer, world.py test-engineer; yönetici yazdı).
