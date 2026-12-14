# MY ek — filelock 4.2.4 → 4.3.0 (güvenlik taraması)

**Durum:** sürüm 3 (2026-12-06; sürüm 2 @ 3a448f90 ŞARTLI UYGUN — sahip voice-engineer olarak düzeltildi, `docs/denetim/2026-12-06-my-filelock-tasarim-2.md`; sürüm 1 @ cf3d1673 UYGUN, `docs/denetim/2026-12-06-my-filelock-tasarim.md`, adım 1 13e789d6). TL onayı (2026-12-06): "Evet, yükselt ve birleştir (Önerilen)".

**Ne:** PR #28'de CI "Güvenlik taraması" (pip-audit) kırmızı: `filelock 4.2.4` için 2026-12-06'da yayımlanan 60
CVE (düzeltme 4.3.0; biri 4.2.12). MY'nin değişikliğinden bağımsız; main 2026-12-05'te yeşildi.

**Değişiklik:** yalnızca `backend/uv.lock`, `uv lock --upgrade-package filelock==4.3.0` (deneme: "Update filelock
v4.2.4 -> v4.3.0", başka paket değişmez). `pyproject.toml` değişmez; yeni bağımlılık yok (§8).

**Neden 4.3.0:** 2026-11-22'de yayımlandı (iki haftayı doldurdu; emsal f44bd358 dnspython). En yeni 4.3.3 daha genç.
filelock'u yalnızca `cachecontrol` çeker (pip-audit'in geliştirme grubu bağımlılığı); çalışan servis koduna girmez.

**Sahip:** platform-engineer (`backend/pyproject.toml` / kilit, team-workflow). **Test:** `uv lock --check`,
`pip-audit` açık yok, hedefli pytest gerekmez (çalışma zamanı kodu yok); CI tam koşar.
**Etki haritası:** ad taşıma / silme yok, sözleşme tüketicisi yok.

## Sürüm 2 — watermark kilidi (2026-12-06)

13e789d6 sonrası CI'da pip-audit yine kırmızı: bulgu `infra/watermark/uv.lock`'ta (filelock 4.2.4, torch'un bağımlılığı;
30 CVE, düzeltme 4.3.0). Yerel pip-audit bunu görmemişti (yerel açık veritabanı geride). backend ve voice-agent temiz.

**Adım 2 (voice-engineer; danışılan devops: imaj yeniden kurulumu ve sunucu notu):** `infra/watermark/pyproject.toml` `exclude-newer` "2026-11-09T00:00:00Z" → "2026-11-22T03:00:00Z"
(iki hafta kuralı korunur: bugün − 14 gün; emsal DZ4 adım 0a, 53a44665) ve `uv lock --upgrade-package filelock==4.3.0`.
Kilitte yalnızca filelock değişmeli (başka paket değişirse dur, rapor et). `infra/security/pip-audit.sh` 0.
**Sunucu notu:** filelock watermark imajında çalışma zamanında (torch); bir sonraki `update.sh` watermark imajını yeniden
kurar (TL penceresi). Davranış değişmez. **Etki haritası:** ad taşıma / silme yok.
**Teslim kanıtı:** watermark imajı yerelde yeniden kurulur, sağlık kontrolü yeşil (denetmen önerisi 1; emsal DZ4 0a).
