# .claude

Mühendislik ekibi: 14 ajan ve ajanlara önyüklenen ortak bilgi skill'leri (ADR-098, plan `docs/planlar/AS.md`).
**Bağlayıcı kaynak `docs/ANAYASA.md`'dir**; roller, sınırlar ve kapılar anayasa §10–§12'de. Ajan ve skill dosyaları
anayasayı tekrar etmez, geçersiz kılamaz; role özgü ayrıntıyı ve depodan doğru örnekleri ekler.

Ana oturum yöneticidir: işi sahip ajana verir, çakışmayı önler, TL'ye raporlar, denetmen kaydını aynen yazar; kod
yazmaz. Tam sahiplik matrisi `skills/team-workflow/SKILL.md`'de (iç içe yolda en özgül yol kazanır).

## agents/

| Grup | Ajan | Ne zaman |
|---|---|---|
| Yön | `planner` | Her yeni iş, plan revizyonu, YENİDEN kararı sonrası yeni plan sürümü (kod yazmaz) |
| | `auditor` (denetmen) | Tasarım / teslim kapısı, anayasa incelemesi, sapma denetimi — **UYGUN DEĞİL = durdurur** (yazma aracı yok) |
| Arka uç | `platform-engineer` | `team-workflow` matrisindeki modülleri, `hisar_core`, portal / ops ortak dosyaları, göçleri |
| | `public-api-engineer` | Dış `/v1` sözleşmesi, gömülü sohbet, LiteLLM model API'si — **dış sözleşme onayı** |
| | `agent-engineer` | harness, sandbox, agent-service, sandbox-service / egress |
| | `integrations-engineer` | connections, api-bridge, MCP / REST, çıkış vekilleri |
| | `rag-engineer` | knowledge, rag-service, ingest-worker |
| | `voice-engineer` | voice, voice-service, voice-agent, watermark |
| Ön yüz | `frontend-engineer` | `frontend/` (E2E hariç) |
| Altyapı | `devops` | `infra/`, CI, dağıtım, izleme ve alarm, yedek, GPU |
| | `security` | RLS, yetki, sır, denetim kaydı, dış erişim — **veto** |
| Kalite | `test-engineer` | Test altyapısı ve deseni, E2E (`frontend/e2e/`), kararsız test |
| | `ai-quality` | `evals/`, değerlendirme setleri, eşikler — **veto** |
| | `reviewer` | Kod kapısı (yazma aracı yok) |

Kendi işini denetlememe: kodu yazan ajan auditor / reviewer / ai-quality rolünü üstlenmez; `planner` kendi planını,
`test-engineer` kendi kodunu denetlemez; `security` kendi testinin geçmesine dayanarak veto vermez (§11).

**Sıra (§10, ADR-105):** `planner` tek sayfa plan → TL onayı → `auditor` tasarım kapısı, tek tur (`docs/denetim/`
kaydı) → sahip ajan kod → tek kontrol (`reviewer` + `auditor`, sonda) → TL onayıyla push. Kayıt yoksa kod yazılmaz; yama yazılmaz (§1.1).

## skills/ (ortak bilgi; ajan dosyasının `skills:` alanıyla önyüklenir)

| Skill | İçerik | Önyükleyen |
|---|---|---|
| `team-workflow` | Sahiplik matrisi, akış, görev özeti ve rapor, paralel çalışma ve göç başı, kayıt ve trailer, sözleşme testi ayrımı | hepsi |
| `multi-tenancy` | `tenant_session`, RLS + FORCE, uygulama süzgeci, ACL, yeni tablo, çapraz kiracı testi | arka uç ajanları, security, reviewer |
| `backend-gates` | Arka uç kapı komutları, göç turu, ortak yardımcılar, sık hatalar | arka uç ajanları, security, test-engineer, reviewer, planner, devops |
| `frontend-gates` | Ön yüz kapı komutları, ortak yardımcılar, sık hatalar | frontend-engineer, public-api-engineer, test-engineer, reviewer, planner |
| `review-format` | Bulgu biçimi ve dar inceleme listeleri | reviewer, auditor, security, ai-quality |

Eskime koruması: `backend/tests/test_agent_docs.py` (yol, örnek çapası, içe aktarma, kapı komutları, sahiplik,
önyükleme, kırık skill atfı).
