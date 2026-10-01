# .claude

Rol dosyaları ve skill'ler. Süreç tanımı: `docs/12-gelistirme-sureci.md`

## agents/

Tam tanım ve onay matrisi: `docs/13-roller.md`

| Rol | Excel | Ne zaman çağrılır |
|---|---|---|
| `backend` | URN | Portal API, ortak altyapı, göç |
| `frontend` | URN | Portal ekranı, bileşen, form |
| `ai-engineer` | AIE | Ajan döngüsü, araç, prompt, katalog şablonu |
| `rag-engineer` | AIE | Alma hattı, parçalama, arama |
| `ai-quality` | AIQ | Değerlendirme seti, gerileme, yayın kapısı |
| `devops` | PLT+SRE | Compose, CI, dağıtım, izleme, GPU |
| `security` | SEC | RLS, yetki, denetim, loglama — veto yetkili |
| `reviewer` | — | Kod incelemesi, PR değerlendirmesi |

## skills/

| Skill | Ne zaman |
|---|---|
| `cok-kiracili-sorgu` | Kiracı izolasyonu gereken her sorgu ve tablo |
| `yeni-endpoint` | API uç noktası eklerken |
| `portal-ekrani` | Portal ekranı yazarken (DNA → kod → Playwright → Vercel) |
| `parcalama-stratejisi` | Ayrıştırma, parçalama, Türkçe normalizasyon |
| `degerlendirme-seti` | RAG veya asistan kalitesi ölçerken |
| `kurulum` | Altyapı kurulumu, ortam taşıma, servis ekleme |

## Her rolün önce okuduğu

`CLAUDE.md` — dokuz değişmez kural. Rol dosyası bunları geçersiz kılmaz.
