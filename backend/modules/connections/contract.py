"""connections sözleşmesi (ANAYASA §2, B2; HS): bağlantılar, araç kataloğu, kurum kuralları.

Okuma sözleşmeleri (harness'in araç kataloğu ve kuralları) HS adım 4'te gelir.
"""

# Bağlı sistemin araç çıktısından modele giden en çok metin (karakter). MCP istemcisi (harness) ve REST köprüsü
# (api-bridge) aynı sınırı uygular.
TOOL_OUTPUT_LIMIT = 8000
