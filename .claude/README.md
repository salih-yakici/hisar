# .claude

Ajan rolleri ve skill'ler. **Bağlayıcı kaynak `docs/ANAYASA.md`'dir**; roller, sınırlar ve kapılar anayasa §10–§12'de.
Rol dosyaları anayasayı tekrar etmez, geçersiz kılamaz; yalnızca role özgü ayrıntıyı ekler.

## agents/

| Rol | Sahip olduğu | Ne zaman çağrılır |
|---|---|---|
| `auditor` (denetmen) | — (bağımsız, kod yazmaz) | Tasarım kapısı (her kod değişikliğinin TL onaylı planı; UYGUN olmadan kod yok), teslim kapısı (aşama sonu, commit öncesi), anayasa / yığın değişikliği, düzenli sapma denetimi. **UYGUN DEĞİL = durdurur** |
| `backend` | platform, inference (portal tarafı), studio, conversations; göçler; `hisar_core` | Kiracı, kullanıcı, anahtar, asistan tanımı/sürüm/yayın, değerlendirme, sohbet uçları |
| `ai-engineer` | harness, connections, sandbox kodu; `catalog/` şablonları | Ajan çalışma zamanı, araç sağlayıcıları, ara katmanlar, onay, alt asistan, bağlantılar, sandbox |
| `rag-engineer` | knowledge (`hisar_core/documents` dahil, taşınana kadar) | Alma hattı, parçalama, gömme, vektör indeksi, arama, kaynak senkronu |
| `frontend` | `frontend/` | Portal ve operatör konsolu ekranları |
| `devops` | `infra/`, CI, sandbox altyapısı (kod değil) | Compose, dağıtım, izleme, GPU, ağ |
| `security` | çapraz | RLS, yetki, sır, denetim, dış erişim — **veto** |
| `ai-quality` | `evals/`, E2E senaryolarının bakımı | Değerlendirme, gerileme, yayın kapısı — **veto**. Sözleşme testleri değişikliği yapan rolün işidir |
| `reviewer` | çapraz | Kod düzeyi inceleme (doğruluk, güvenlik, test) |

Kodu yazan ajan kendi işini denetlemez (denetmen, reviewer, ai-quality ayrı bağlamla çağrılır).

**Her rol için sıra (anayasa §10):** plan → TL onayı → denetmen UYGUN (`docs/denetim/` kaydı) → kod → teslim kapısı →
TL onayıyla commit. Kayıt yoksa kod yazılmaz; yama yazılmaz (§1.1).

## skills/

| Skill | Ne zaman |
|---|---|
| `multi-tenant-query` | Kiracı izolasyonu gereken her sorgu ve tablo |
| `new-endpoint` | API uç noktası eklerken |
| `portal-screen` | Portal ekranı yazarken (DNA → kod → tarayıcı → Vercel) |
| `chunking-strategy` | Ayrıştırma, parçalama, Türkçe normalizasyon |
| `evaluation-set` | RAG veya asistan kalitesi ölçerken |
| `kurulum` | Altyapı kurulumu, ortam taşıma, servis ekleme |
