# KSD adım 8b — public-api-engineer son onayı (aynen)

Commit 217e3f7d iletisinde ön onay satırı vardı; son karar commit'ten sonra verildi (amend yok), burada kayıtlıdır.

public-api-engineer onayı: 2026-12-10 — KSD adım 8b (217e3f7d, tests/agent_service/api/test_chat_api.py::test_guardrail_block_names_the_side_in_details): şartlar (i)–(v) karşılandı — stream False/True dört durum; sahte LiteLLM 400 "Content blocked: TCKN (input)" ve sentetik/akış "(output)"; details bütün ve sıralı [{"field":"rule","issue":"TCKN"},{"field":"side","issue":input|output}]; message "İleti kurumun koruma kuralına takıldı (TCKN)" aynı, ham "Content blocked" / "(input)" / "(output)" yanıtta yok; eksiz eski biçimin side'sız testi değişmedi. Dış sözleşme: onay.
