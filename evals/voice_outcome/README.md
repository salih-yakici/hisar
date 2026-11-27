# Görüşme sonucu ölçümü (GS, ADR-100)

Sesli asistanın görüşmeden çıkardığı sonuç alanlarının doğruluğu. Set ai-quality'nindir (K15: analiz kodunu yazan
değerlendirmez); beklenen değerleri TL onaylar. Eşik (K7) sunucuda güçlü modelle koşulan ilk sonuçtan sonra TL'den gelir;
o zamana dek memnuniyet şablonu doğrulanmış sayılmaz. Doğrulanmış rozet için ayrıca en az 40 senaryoluk şablon
(diyalog) seti gerekir (docs/07, `VERIFIED_MIN_CASES`); bu set yalnızca analiz kesitini ölçer, talimatın diyalog
davranışını (yeniden sorma, uydurmama, kişisel veri istememe) ölçmez.

## Ne ölçülür

- **Kesit (K17, gerçek yol):** iç kayıt ucu (`POST /internal/voice/calls`) → voice-worker analizi (gerçek model) →
  dış okuma (`GET /v1/audio/calls/outcomes`). Bilet ve voice-agent ölçülmez; şema gövdeyle verilir.
- **Puanlar:** alan doğruluğu (değer ve durum), göreli tarih doğruluğu ayrı. Kayıt beklenmeyen döküm (`expect_record:
  false`, ör. ret) üst süre boyunca sonuç görünmezse doğru; görünürse yanlış pozitif. Metin alanında tam eşleşme
  aranmaz: `contains` / `contains_not` (maske) denetlenir. Kayıt ya da okuma hatası (429 / 5xx dışında 200 olmayan
  cevap) "sonuç yok" sayılmaz: döküm HATA yazılır, alanları paydaya yanlış olarak girer, özet hatalı döküm sayısını verir.

## Set (`cases.json`)

`schema` 6b memnuniyet şablonunun şemasıyla aynıdır (şablon yükleme testi eşitliği ölçer). Tam bir `probe: true` döküm
vardır (kayıt koşulunu kesin tutar); betik önce onu gönderir, sonuç gelmezse durur. Göreli tarih beklentisi göreli
yazılır (`{"relative": "next_weekday", "weekday": "friday"}` ya da `{"relative": "days", "days": N}`); betik koşu
gününden kurum diliminde somutlar. `next_weekday` gelecek takvim haftasının o günüdür ("haftaya cuma": pazartesi
koşulursa 11 gün, cuma koşulursa 7 gün sonra). Hangi dökümün `probe` olduğu README'de değil sette yazılıdır; probe da puana
katılır (bütün dökümler gibi).

## Koşu

```bash
cd infra && make eval-setup s=<ölçüm kurumu> t=hr-policy   # anahtar → infra/.env EVAL_API_KEY
make eval-voice-outcome                                     # rapor → evals/reports/<tarih>-voice-outcome.md
```

Ön koşullar: ölçüm kurumunda `voice_call_analysis` açık; kurulumda görüşme anahtarı kutusu (`VOICE_BATCH_KEY_SECRET`
ya da kasa transit). Kurumun saat dilimi `EVAL_TIMEZONE` ile aynı olmalı (varsayılan `Europe/Istanbul`): gece yarısı
çevresinde göreli tarih kaymasın. Ölçümü ayrı bir ölçüm kurumunda koş: görüşmeler o kurumun Analitik ekranında,
sonuçlar webhook'unda görünür.

voice-service'in portu dışarı açık değildir; betik istemci kodunu `docker compose exec -T voice-service python -c …`
ile konteynerde koşar. Anahtar ve set stdin'den JSON olarak gider: komut satırında, ortamda ya da logda sır yok;
konteynerde dosya yazılmaz.
