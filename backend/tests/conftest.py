"""Testler geliştiricinin infra/.env dosyasına bağımlı olmasın (CI'da yok). Uygulama kurulurken veritabanı
motoru oluşturulur ama bağlanılmaz: API testleri sahte depolarla, DB testleri kendi geçici Postgres'iyle çalışır.
.env varsa hiçbir şey değişmez (canlı testler gerçek değerleri kullanır)."""
import os

from hisar_core.config import ENV_FILE

if not ENV_FILE.exists():
    os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://ci:ci@127.0.0.1:9/baglanilmaz")
