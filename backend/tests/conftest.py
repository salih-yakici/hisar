"""Testler geliştiricinin infra/.env dosyasına bağımlı olmasın (CI'da yok). Uygulama kurulurken veritabanı
motoru oluşturulur ama bağlanılmaz: API testleri sahte depolarla, DB testleri kendi geçici Postgres'iyle çalışır.
`.env`'de uygulama veritabanı adresi artık yok (SG F1: servisler kasanın geçici kullanıcısıyla, hisar_app girişsiz);
bağlanılmayan adres her zaman verilir."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://ci:ci@127.0.0.1:9/baglanilmaz")

# Gerçek Postgres fikstürleri (testcontainers) tek yerde: DB testleri ve sözleşme testleri (tests/contracts/, ANAYASA
# §9) aynı oturum konteynerini paylaşır.
pytest_plugins = ["tests.fixtures.db", "tests.fixtures.redis", "tests.fixtures.rustfs"]
