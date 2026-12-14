TL kararı (2026-12-04): "Eşiğin yüzdesi (Önerilen)" — BGD planı sürüm 1 K1 sorusu; seçenek metni: "Eski 'ileti sayısı' ayarı kaldırılır; kurumların eski değerleri yok sayılır. Bu seçim, devops'un dosyası olan limits.toml'dan eski satırın silinmesine tek seferlik izin sayılır."

Kapsam: tek seferlik sahiplik istisnası (ADR-098 ek 5 madde 4). BGD adım 7'de platform-engineer, `infra/limits.toml`'daki `context_summary_keep` satırını siler (sahip: devops, danışıldı). Yeni `context_summary_keep_pct` satırı adım 1'de bağlı dosya olarak eklendi; bu istisna yalnızca eski satırın silinmesini kapsar.

Plan: docs/planlar/BGD.md (sürüm 1 @ 52c051f7, sürüm 2 @ 451a59e1). Tasarım kayıtları: docs/denetim/2026-12-04-bgd-tasarim.md (teslim notu 5), docs/denetim/2026-12-04-bgd-tasarim-2.md.
