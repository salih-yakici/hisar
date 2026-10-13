"""Mimari testlerinin ortak kuralları (ANAYASA §4). Tek kaynak: test_architecture ve test_modules buradan okur."""

# İç katmanların (domain, services) import edemeyeceği çerçeve, IO ve dış kütüphaneler; adaptör / bağlama işidir
FRAMEWORKS = frozenset({
    "fastapi", "starlette", "httpx", "sqlalchemy", "psycopg", "alembic",
    "redis", "arq", "minio", "simpleeval", "yaml", "PIL", "aiobotocore", "botocore", "aiohttp", "dbos",
})
