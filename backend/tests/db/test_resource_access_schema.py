"""Göç 0104 (YT3): kayıt defterindeki (`RESOURCES`) her kademe sütunu tabloda `text[] NOT NULL DEFAULT '{}'`; var olan
kayıt boş listeyle (bugünkü erişim) kalır; koleksiyon arşivi ve doküman Silinenler sütunları."""
from sqlalchemy import text

from hisar_core.resource_access import RESOURCES


async def test_registry_columns_exist(app_engine):
    async with app_engine.connect() as conn:
        rows = (await conn.execute(text("""
            SELECT table_name, column_name, data_type, is_nullable, column_default FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = ANY(:t)"""),
                                   {"t": [r.table for r in RESOURCES.values()]})).all()
    found = {(r.table_name, r.column_name): r for r in rows}
    for resource in RESOURCES.values():
        for column in resource.columns:
            row = found[(resource.table, column)]
            assert (row.data_type, row.is_nullable) == ("ARRAY", "NO")
            assert row.column_default.startswith("'{}'")


async def test_archive_and_trash_columns(app_engine):
    async with app_engine.connect() as conn:
        rows = {(r.table_name, r.column_name) for r in (await conn.execute(text("""
            SELECT table_name, column_name FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name IN ('collections', 'documents')"""))).all()}
    assert {("collections", "archived_at"), ("collections", "archived_by"),
            ("documents", "deleted_at"), ("documents", "deleted_by")} <= rows
