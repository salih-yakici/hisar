"""Göç 0098 (YT1): girişte kurum e-postadan bulunur — kayıtlı kullanıcının kurumu, yoksa doğrulanmış ve çalışan SSO
alan adı; yalnızca kısa ad döner; bilinmeyen e-posta boş (başvuru realm'i). RLS'li tablolar uygulama rolüne açılmaz."""
import uuid

from sqlalchemy import text

from tests.fixtures.db import _url


async def _engine(migrated, role):
    from hisar_core.db import make_engine
    return make_engine(_url(migrated, role))


async def test_registered_user_email_finds_tenant(migrated):
    slug = f"eposta-{uuid.uuid4().hex[:6]}"
    su = await _engine(migrated, "hisar")      # deneme verisi süper kullanıcıyla (RLS'i atlar)
    async with su.begin() as c:
        tid = (await c.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (gen_random_uuid(), :s, :s, "
                                    "'active') RETURNING id"), {"s": slug})).scalar_one()
        await c.execute(text("INSERT INTO users (tenant_id, idp_subject, email, role) VALUES (:t, :sub, :e, 'member')"),
                        {"t": tid, "sub": f"kc-{slug}", "e": f"Ayse@{slug}.test"})
    await su.dispose()
    app = await _engine(migrated, "app")
    async with app.connect() as c:
        found = (await c.execute(text("SELECT tenant_for_login_email(:e)"), {"e": f"ayse@{slug}.TEST"})).scalar()
        unknown = (await c.execute(text("SELECT tenant_for_login_email('yok@bilinmeyen.test')"))).scalar()
    await app.dispose()
    assert found == slug and unknown is None


async def test_verified_live_sso_domain_finds_tenant(migrated):
    slug = f"sso-{uuid.uuid4().hex[:6]}"
    domain = f"{slug}.example"
    su = await _engine(migrated, "hisar")      # deneme verisi süper kullanıcıyla (RLS'i atlar)
    async with su.begin() as c:
        tid = (await c.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (gen_random_uuid(), :s, :s, "
                                    "'active') RETURNING id"), {"s": slug})).scalar_one()
        await c.execute(text("""INSERT INTO tenant_sso (tenant_id, protocol, provider, metadata_url, domain, domain_token,
                                domain_verified_at, email_claim, group_claim, status, live)
                                VALUES (:t, 'oidc', 'entra', 'https://idp.example/x', :d, :tok, now(), 'email',
                                        'groups', 'approved', true)"""),
                        {"t": tid, "d": domain, "tok": "t" * 24})
    await su.dispose()
    app = await _engine(migrated, "app")
    async with app.connect() as c:
        found = (await c.execute(text("SELECT tenant_for_login_email(:e)"), {"e": f"yeni@{domain}"})).scalar()
    await app.dispose()
    assert found == slug
