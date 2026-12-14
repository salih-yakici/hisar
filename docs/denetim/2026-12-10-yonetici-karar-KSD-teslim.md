# KSD teslim bulgusu — yönetici kararı (ADR-102 madde 2 (A))

Kayıt: `docs/denetim/2026-12-10-ksd-teslim.md` (ŞARTLI UYGUN), bulgu 1.

Karar: girdi kipi değer kümesi (StrEnum `judge` / `skip`) ve iddia anahtarı `modules/guard/contract/token.py`'ye taşınır,
`modules.guard.contract`'tan dışa aktarılır. Commit 1 (platform-engineer): sözleşme eklenir, guard `gateway.py`
`InputMode` silinip sözleşmeyi kullanır. Commit 2 (agent-engineer): harness `caller.py` / `gateway_model.py` /
`harness.py` sözleşmeyi kullanır, `GuardInput` silinir. Davranışsız. Öneri (profile / semantic anahtarları) bu işte yapılmaz.
