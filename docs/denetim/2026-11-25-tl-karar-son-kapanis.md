# TL kararı — SON: yönetici kapanış yetkisi ve hat sonu reviewer (2026-11-25)

- Plan: `docs/planlar/SON.md` (sürüm 3 ve onu izleyen TL onaylı sürümler); kural: ADR-098 ek 5 madde 1–2
  (`docs/planlar/SON-anayasa.md` sürüm 2, A1).
- Soru (2026-11-25, BK sırasında, aynen): "BK'nin kalanında (5b, 6, 7, 14, 15, 16) hızlandırmak için iki şey öneriyorum.
  (1) Davranışı değiştirmeyen kapanış kararlarını ben vereyim: döngü yüzünden birlikte taşınan bir yardımcı, başka sahibin
  dosyasında yalnızca içe aktarma satırı değişikliği, koddan türetilen rol dosyasının daralması gibi. Sahibin danışması
  alınır, size yalnızca teslimde topluca raporlanır. Davranış, sözleşme, yetki genişlemesi ya da anayasa değişikliği olursa
  yine size sorarım. (2) reviewer her commit'te değil, her hat bitince toplu baksın. Uygun mu?"
- TL'nin sözü (aynen): "İkisi de olsun (Önerilen)"
- SON için teyit (2026-11-25, plan sürüm 3 ve bu kayıt birlikte soruldu): "Onaylıyorum (Önerilen)"
- Not: bu yetki §10 "yetki devri yoktur" cümlesiyle çelişiyordu; BK'de A1'siz kullanıldı (SON tasarım ve anayasa kayıtları,
  2026-11-25). SON'da yalnızca A1 (ADR-098 ek 5) yürürlüğe girdikten sonra kullanılır.
- Kapsam: yalnızca SON planı.
- Sınırlar: ADR-098 ek 5 madde 1 (a)–(e) aynen; plan dışı, kapı, denetmen kararı, dış yüzey, veri, bağımlılık, güvenlik,
  §6 hazır çözüm seçimi, kabul ölçütü ve test planı, sahiplik ve istisnaları, anayasa ya da `.claude` metninde geçen
  ad ve yol yetkiye girmez.
- Kayıt: her karar `docs/denetim/<YYYY-AA-GG>-yonetici-karar-son-<konu>.md`; uygulayan commit iletisinde
  `Yönetici kararı: docs/denetim/<kayıt>.md`.
- Reviewer: hat sonunda toplu; sahipler arası zincir noktalarında (SON › İlke) bağımlı adımdan önce.
