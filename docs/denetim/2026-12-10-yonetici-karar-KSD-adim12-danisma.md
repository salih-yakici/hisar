# KSD adım 12 — platform-engineer danışması ve yönetici kararı (ADR-102 madde 2 (A))

Danışma (aynen): Danış: platform-engineer 2026-12-10 — ŞARTLI (`modules.guard.domain.messages._row_texts` başka sahibin testinden özel adla içe aktarılmasın: guard bu adı `row_texts` olarak açar (platform-engineer, davranışsız ad değişikliği), test onu kullanır; `GATEWAY_PATH` içe aktarımı ve `gateway_support.world()` kullanımı uygun)

Karar: platform-engineer tek commit'te `messages.py` `_row_texts` → `row_texts` (guard içindeki çağıranlarla) ve
`backend/tests/agent_service/test_guard_gateway_flow.py`'deki içe aktarımı yeni ada çevirir (yalnızca o satır; dosya
agent-engineer'ın, tek satırlık tüketici değişikliği bu kararla). Davranışsız; geçici takma ad yok.
Şart olmayan not (aynı test, `call_id` hep "call-1"): ileride sayım denetimi eklenirse ayrı `call_id`; bu işte değişmez.
