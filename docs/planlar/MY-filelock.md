# MY ek — filelock 4.2.4 → 4.3.0 (güvenlik taraması)

**Durum:** sürüm 1 (2026-12-06). TL onayı (2026-12-06): "Evet, yükselt ve birleştir (Önerilen)".

**Ne:** PR #28'de CI "Güvenlik taraması" (pip-audit) kırmızı: `filelock 4.2.4` için 2026-12-06'da yayımlanan 60
CVE (düzeltme 4.3.0; biri 4.2.12). MY'nin değişikliğinden bağımsız; main 2026-12-05'te yeşildi.

**Değişiklik:** yalnızca `backend/uv.lock`, `uv lock --upgrade-package filelock==4.3.0` (deneme: "Update filelock
v4.2.4 -> v4.3.0", başka paket değişmez). `pyproject.toml` değişmez; yeni bağımlılık yok (§8).

**Neden 4.3.0:** 2026-11-22'de yayımlandı (iki haftayı doldurdu; emsal f44bd358 dnspython). En yeni 4.3.3 daha genç.
filelock'u yalnızca `cachecontrol` çeker (pip-audit'in geliştirme grubu bağımlılığı); çalışan servis koduna girmez.

**Sahip:** platform-engineer (`backend/pyproject.toml` / kilit, team-workflow). **Test:** `uv lock --check`,
`pip-audit` açık yok, hedefli pytest gerekmez (çalışma zamanı kodu yok); CI tam koşar.
**Etki haritası:** ad taşıma / silme yok, sözleşme tüketicisi yok.
