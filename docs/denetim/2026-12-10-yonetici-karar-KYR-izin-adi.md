# Yönetici kararı — KYR izin adı (2026-12-10)

Tür: (A) davranışsız metin farkı (ADR-102 madde 2); kaynak: tasarım kaydı `docs/denetim/2026-12-10-kyr-tasarim-3.md` TESLİM NOTU 1.

Plan `docs/planlar/KYR.md` satır 97, 332 ve 888 (Ek 6 madde 5(a) taslağı) izni `platform.assistants.manage` diye yazar; böyle bir izin yok. Gerçek ad `studio.assistants.manage` (`backend/hisar_core/permissions.py`, `Perm.ASSISTANTS_MANAGE`; plan Tasarım D'de doğru sabit).

Karar: ADR-104 Ek 6 `docs/adr/README.md`'ye taslaktan aynen, yalnızca bu izin adı `studio.assistants.manage` olarak işlenir. docs/03, docs/05 ve ön yüz metinlerinde (adım 6, 11, 12) de bu ad kullanılır. Plan metni değiştirilmez.
