# TL kararı — SON T2: `tests/contracts/conversations/support.py` tek seferlik istisna (2026-11-25)

Bağlam: SON T2, `2026-11-25-tl-karar-son-t2.md` kaydının (ii) uygulanmış hâli. Kilitli ölçüm `pytest tests/db tests/contracts`
3 başarısız. Plandaki iki test (`conversations/test_question_insights.py::test_settings_enabled_per_tenant[postgres]`,
`conversations/test_tables.py::test_feedback_counts[postgres]`) `scope` fikstürünü kullanmıyor; kendi `side`
fikstürleriyle `tests/contracts/conversations/support.py::make_side` üzerinden doğrudan `tests/db` kurumlarına
bağlanıyor (support.py:35–44). Çözüm: conftest'teki Postgres Side kurulumu tek yardımcıya çıkar (`pg_side`), `make_side`
onu çağırır (~4 satır). `support.py` platform-engineer'ın dosyası, önceki T2 kaydının dört dosyası arasında değil.
Üçüncü kırılma `platform/test_approvals.py::test_rules_default_off_preserve_unset_and_need_two_admins[postgres]`
T2'siz HEAD'de de var; plan kapsamı dışında.

Soru (yönetici, aynen): "SON T2 (two tests that break when run together) got stuck again. They don't use the shared setup
file; they link to the shared test tenants through tests/contracts/conversations/support.py, and that file isn't in your
T2 record's 4 files (owner platform-engineer). About 4 lines change; afterwards both folders are green together and on
their own. A third, separate break also showed up (platform/test_approvals.py) that exists without T2 too and isn't in the
plan. What should we do?"

TL cevabı (aynen): "Add support.py, approvals later (Recommended)"

Seçeneğin metni: "Your one-off written approval to touch support.py ('TL istisnası:' line, platform-engineer consulted);
T2 meets its acceptance criterion. The test_approvals break goes to the Later list as a separate small job."

Uygulama: T2 commit'inde ADR-098 ek 5 madde 4 satırı —
`TL istisnası: 2026-11-25 — "Add support.py, approvals later (Recommended)" — backend/tests/contracts/conversations/support.py (sahip: platform-engineer, danışıldı; kayıt docs/denetim/2026-11-25-tl-karar-son-t2-support.md)`.
`test_approvals.py` kırılması İleride listesine (ayrı küçük plan).
