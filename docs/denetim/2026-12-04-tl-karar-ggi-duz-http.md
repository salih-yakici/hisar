TL KARARI: GGI uygulama kararı (B, teste ekleme) — 2026-12-04
Soru: GGI sürüm 4 UYGUN (docs/denetim/2026-12-04-ggi-tasarim-4.md). Denetmen ve security iki küçük test eklemesi önerdi: (1) k8s_browser_check.py'deki "düz HTTP siteye ulaşmaz" denemesi loopback gibi yalnızca "sandbox-egress: method" ile geçsin (security görüşü docs/denetim/2026-12-04-ggi-security-4c.md §2); (2) BrowserTools.run'a izin listesi dışı araç doğrudan çağrılınca BrowserToolError veren birim testi.
TL cevabı (aynen): "Düz HTTP denemesi sıkılaşsın (Önerilen)"
Sonuç: (1) adım 4c'de uygulanır (Güvenlik danışması: docs/denetim/2026-12-04-ggi-security-4c.md). (2) seçilmedi, eklenmez.
