# Yönetici kararı — KS adım 18: içe aktarma yeri

Tarih: 2026-12-09 · Plan: docs/planlar/KS.md @ 10d104cec2acf615885e323f41018055910fe98f · Tasarım kaydı:
docs/denetim/2026-12-09-ks-tasarim-6.md (UYGUN)

Tür: ADR-102 madde 2 (A); ajan commit'ten önce durdu.

- `StorageMasker` içe aktarması `apps/voice_service/dependencies.py` yerine `apps/voice_service/worker.py`'de;
  `build_call_analysis(settings, sessions, masking)` üreticiyi parametre alır. Gerekçe: `dependencies.py`'yi voice-service
  de içe aktarıyor; içe aktarma orada olsaydı rol türetmesi voice-service'e de `hisar_m_guard` verirdi. Plan yetkiyi
  yalnızca voice-worker'a veriyor (en az yetki). Kabul.
