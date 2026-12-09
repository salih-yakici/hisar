# Yönetici kararı — KS adım 20: uyarı satırlarının alarm bağlantısı

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); commit'ten önce.

- K3 ("model düşerse çalışma devam eder, uyarı verilir") bir uyarının görünür olmasını ister. Harness'ın K3 log satırları
  (`guard.token_unsigned` — kasa imzalayamadı, `guard.rules_unavailable` — kurallar alınamadı, araç maskesiz) bir
  alarma bağlı değilse adım 20'de devops var olan `GuardServiceUnreachable` deseniyle bir Loki kuralı (+ log alarm
  testi) ekler; docs/08 alarm tablosu. Yeni teknoloji yok; plan K3'ün "uyarı" sözünün uygulanışı.
