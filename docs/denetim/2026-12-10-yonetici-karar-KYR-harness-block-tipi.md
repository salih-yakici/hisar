# Yönetici kararı — KYR adım 2, harness `Block` tip adı (2026-12-10)

Tür: (A) uygulama kararı, davranışsız (ADR-102 madde 2).

Konu: adım 2'de `hisar_core.gateway_errors.parse_block_message` üçlü `(etiket, taraf, metin)` döndürür. Planın etki haritası `harness/adapters/litellm.py`'deki beş çağrıyı "değişmez" diye listeler; doğru, çağrılar `block_error(*block)` biçiminde. Ancak aynı dosyada yerel tip adı `Block = tuple[str, str | None]` (satır 94; `_scan`, `marked`) etki haritasında yok ve pyright kapısını (`tests/test_type_checking.py`) kırar.

Karar: agent-engineer `Block = tuple[str, str | None, str | None]` yapar, yorum satırına kurum metni eklenir; çağrı ve davranış değişmez. İki ardışık commit, arada başka commit yok: önce platform-engineer adım 2 (bu commit'te pyright kırmızı; iletide yazılır), hemen ardından agent-engineer yalnızca `backend/modules/harness/adapters/litellm.py`. Her commit kendi sahibinin yolunda; istisna satırı gerekmez (adım 10'daki desen).
