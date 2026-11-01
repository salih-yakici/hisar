# AM4 — Araç tasarımı (plan, TL onayı bekliyor)

Kaynak: `docs/planlar/AM.md` §3.7 ve §5. Kanıt ölçütü: beklenen araç oranı, geçersiz argüman.

## Bugünkü durum
| Konu | Durum |
|---|---|
| Geçersiz argüman | Ölçüm (`evals/harness`) 0/120, ama yalnızca bozuk JSON'u sayar. Şemaya uymayan argüman ölçülmez, kodda da doğrulanmaz (`hisar_tool`); bağlı sisteme gider. |
| Beklenen araç | %98 (2026-10-15; eski model, küçük sentetik set). |
| Araç seçimi | Recall@8 0,97, Recall@1 0,72 (2026-10-15). |
| Düşen araç | Şemalar bütçeyi aşınca araç modele gitmez (`fit_tool_schemas`, `mcp_tools_dropped`). Gerçek katalogda kaç araç düştüğü bilinmiyor. |
| Hata iletileri | "Ne yap" ipucu 19 katalog kartının 1'inde; kalanında bağlı sistemin ham hatası modele gider. |
| Araç açıklamaları | Üreticinin metni, 500 karakterde kesilir (`litellm_mcp.py`). Kurum düzenleyemez. |

## Adımlar

### Önce (göç ve arayüz yok)
1. **Ölçüm; ürün davranışı değişmez.** Büyük şemalı senaryolarda şemaya uymayan argüman oranı ve hatadan sonra toparlanma.
   Katalog raporu: araç başına şema jetonu, düşen araç sayısı; içerik yazmaz. TL sunucuda koşar, taban değer budur.
2. **Hata iletileri.** Bağlı sistem hatasına genel "ne yap" ipucu: zorunlu alanları göster, aynı girdiyle tekrar deneme,
   gerekirse listeleme aracını kullan. Sık kullanılan sistemlerin kartlarına özel ipucu (`catalog/mcp/catalog.yaml`).
   Mevcut `tool_result` sözleşmesiyle; yeni bağımlılık yok.
3. **Yerleşik araç açıklamaları.** Ölçümde yanlış seçilenler gözden geçirilir.

### Ölçüme bağlı (sonuç TL'ye gelir, birlikte karar verilir)
4. **Kurumun araç açıklaması.** `mcp_tools` üstünde ayrı alan: katalog yenilenince kaybolmaz. Araç seçimi gömmesi bu
   metinle yenilenir. Mcp ekranında düzenlenir.
5. **Gizli alanlar.** Yalnızca isteğe bağlı alanlar gizlenir; kurum kuralının koşulunda geçen alan gizlenemez.

### Son
6. **Belge.** ADR-085, `docs/07`, `docs/11`, `docs/19`. Eşikler `limits.toml` üzerinden parametrik.

## Kararlar
- **AM.md §3.7'den sapma:** gizli alana varsayılan değer enjekte edilmez. Alan gönderilmez, bağlı sistemin varsayılanı
  geçerli olur. Daha az kod, kurallarla çelişme riski yok.
- **Şema doğrulaması eklenmez:** bağlı sistem hata döner, ipucu modeli yönlendirir. Ölçüm toparlanmanın zayıf olduğunu
  gösterirse TL'ye sorulur (`jsonschema` doğrudan bağımlılık olur).
