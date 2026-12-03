# TL kararı — BG: yönetici kapanış yetkisi ve iki kararın plana bağlanması (2026-12-03)

- Plan: `docs/planlar/BG.md` (sürüm 9 @ 70bf1e10 ve onu izleyen TL onaylı sürümler); kural: ADR-098 ek 5 madde 1–2.
- Bağlam: teslim kapısı ŞARTLI UYGUN (`docs/denetim/2026-12-03-bg-teslim.md`, Ş15, Ş16).
- Soru 1 (aynen): "İki değişikliği onaylıyor musun: (1) okuma adımı tek tarafsız etiket 'Önceki araç sonuçlarına yeniden
  baktı', (2) ölçümde özet yapısal işaretlerle sayılır ('önce' sayıları bu yöntemle)? Onaylarsan plan sürüm 10 bunları
  yazar, denetmen kısa bakar, teslim kapısı tekrarlanır."
- TL'nin sözü (aynen): "İkisini de onayla (Önerilen)"
- Soru 2 (aynen): "BG'nin kalanında (PR, CI, sunucu ölçümü sonrası küçük düzeltmeler) davranışı değiştirmeyen kapanış
  kararlarını yönetici versin mi (her biri kayıtla, teslimde sana raporlanır)?"
- TL'nin sözü (aynen): "Evet, BG için yetki ver (Önerilen)"
- Kapsam: yalnızca BG planı, bu kayıttan sonrası. a7128f56 ve afa68944'teki iki karar yetkiye dayanmaz; plan sürüm 10 ve
  bu kayıttaki TL onayıyla plana bağlanır (Ş15).
- Sınırlar: ADR-098 ek 5 madde 1 (a)–(e) aynen; davranış, kullanıcıya görünen metin, kabul ölçütü ve test planı, plan dışı
  dosya, kapı, denetmen kararı, dış yüzey, veri, bağımlılık, güvenlik, sahiplik ve istisnaları yetkiye girmez.
- Kayıt: her karar `docs/denetim/<YYYY-AA-GG>-yonetici-karar-bg-<konu>.md`; uygulayan commit iletisinde
  `Yönetici kararı: docs/denetim/<kayıt>.md`; teslimde TL'ye topluca raporlanır.
