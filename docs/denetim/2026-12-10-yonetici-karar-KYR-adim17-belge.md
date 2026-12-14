# Yönetici kararı — KYR adım 17 sonrası docs/03 cümlesi (2026-12-10)

Tür: (A) belge düzeltmesi, sözleşme değişikliği yok (ADR-102 madde 2); kaynak: public-api-engineer adım 17 onayının önerisi.

docs/03 › agent-service `content_blocked` paragrafı kurum metnini koşulsuz anlatıyor; adım 17 sonrası akıştaki sentetik içerik işaretinde metin taşınmıyor. public-api-engineer kendi yolunda (docs/03 dış bölümü) şu cümleyi ekler: "Metin yalnızca geçidin kendi engel yanıtlarından gelir (400, akış hata çerçevesi, `content_filter` bitişli akışsız yanıt); akış içindeki sentetik içerik işaretinde `message` sabit metindir, işaret yoktur (ADR-104 Ek 6 madde 4)." Duyuru satırı gerekmez (yayımlanmış davranışta bu yol zaten sabit metindi). Plandaki "docs/03 değişmez" notu sözleşme içindir; bu cümle yalnızca açıklık.
