# SM — ekler (harfiyen metin; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Sürüm 1 (2026-12-18). Taslak planner; K1 (sahip) ve K2 (şablon biçimi) TL kararına göre ek 3 ve ek 4 madde 4 güncellenir.

## Ek 0 — `docs/ANAYASA.md` §2, modül tablosuna yeni satır (guard satırından sonra)

```markdown
| **docgen** (belge üretimi; SM, ADR-108) | Sunum yapısı şeması (sürümlü), yerleşim kataloğu ve 12 sütunlu ızgara, ortak grafik veri biçimi (sohbet ve sunum), kurum sunum şablonu ve logosu, .pptx çizimi ve HTML önizleme; güvenilmez şablon dosyası yalnızca `docgen-service`'te açılır | `presentation_templates` | hayır — harness ve portal sözleşmeyle çağırır; dosya teslimi harness'ın `generated_files` yolundan |
```

## Ek 1 — `docs/ANAYASA.md` §2, süreç listesi

Eski:

```markdown
`portal-api` (`apps/portal_api`, M6: platform, studio,
conversations, evaluation, guard; connections, knowledge ve inference yönetim uçları)
```

Yeni:

```markdown
`portal-api` (`apps/portal_api`, M6: platform, studio,
conversations, evaluation, guard, docgen; connections, knowledge ve inference yönetim uçları)
```

Eski:

```markdown
`guard-service` (`apps/guard_service`; guard: geçit koruma ucu, dış koruma API'si; KS, ADR-104). Bir süreç birden çok modülü
```

Yeni:

```markdown
`guard-service` (`apps/guard_service`; guard: geçit koruma ucu, dış koruma API'si; KS, ADR-104), `docgen-service` (`apps/docgen_service`; docgen: şablon dosyasını işleme ve sunum çizimi, yalnızca iç uçlar, çıkış ağı yok; SM, ADR-108). Bir süreç birden çok modülü
```

## Ek 2 — `docs/ANAYASA.md` §8, "Kütüphane" sınıfı

Eski:

```markdown
| | Belge ayrıştırma | pdfplumber, python-docx, openpyxl, python-pptx, Pillow | yürürlükte | ayrıştırıcı kayıt defteri |
```

Yeni:

```markdown
| | Belge ayrıştırma | pdfplumber, python-docx, openpyxl, python-pptx, Pillow | yürürlükte | ayrıştırıcı kayıt defteri |
| | Belge üretimi (sunum) | python-pptx (MIT; yerel grafik verisi geçişli XlsxWriter ile) yalnızca `docgen-service`'te, sandbox imajında değil; yazı boyutu ölçümü modüldeki serbest lisanslı yazı tipi dosyalarıyla (Carlito, Liberation Sans, DejaVu Sans; SHA-256 kayıtlı) | yürürlükte (SM, ADR-108) | docgen `PresentationRenderer` sözleşmesi; başka üretici adaptörle |
```

## Ek 3 — `.claude/skills/team-workflow/SKILL.md` sahiplik satırları (K1 önerisi: platform-engineer)

Eski:

```markdown
| `backend/modules/{platform,inference,studio,conversations,evaluation,marketplace,guard}` | platform-engineer | evaluation: set, eşik ve veto `ai-quality`; inference: LiteLLM ve `models.toml` `devops` ile |
```

Yeni:

```markdown
| `backend/modules/{platform,inference,studio,conversations,evaluation,marketplace,guard,docgen}` | platform-engineer | evaluation: set, eşik ve veto `ai-quality`; inference: LiteLLM ve `models.toml` `devops` ile; docgen: şablon yükleme yolu `security` |
```

Eski:

```markdown
| `backend/apps/guard_service` | platform-engineer | `backend/apps/guard_service/api/public.py` dış şeması: public-api-engineer onayı (KS, ADR-104) |
```

Yeni:

```markdown
| `backend/apps/guard_service` | platform-engineer | `backend/apps/guard_service/api/public.py` dış şeması: public-api-engineer onayı (KS, ADR-104) |
| `backend/apps/docgen_service` | platform-engineer | `security` (güvenilmez dosya, SM, ADR-108) |
```

Eski:

```markdown
| `backend/apps/portal_api/api/{platform,inference,studio,conversations,evaluation,marketplace,guard}`, `backend/apps/portal_api/wiring/{platform,studio,conversations,evaluation,guard}.py` | platform-engineer | — |
```

Yeni:

```markdown
| `backend/apps/portal_api/api/{platform,inference,studio,conversations,evaluation,marketplace,guard,docgen}`, `backend/apps/portal_api/wiring/{platform,studio,conversations,evaluation,guard,docgen}.py` | platform-engineer | — |
```

K1 alternatifi seçilirse üç satırda sahip `docgen-engineer` olur; ayrıca `.claude/agents/docgen-engineer.md`, ANAYASA §11 rol listesi ve ADR-098 eki gerekir (metni ayrı sürümde).

## Ek 4 — `docs/adr/README.md`, yeni kayıt

```markdown
## ADR-108 — Sunum motoru: `docgen` modülü ve `docgen-service` (SM, 2026-12-18)

**Bağlam.** Kurum çalışanı sohbette yazarak sunum ister (ürün planı A2, TL onaylı 2026-12-18). Model kodla slayt
çizdiğinde sonuç tutarsız ve kurum şablonuna bağlanamıyor; sandbox'ta python-pptx yok. TL kararları: model yapıyı
(JSON) üretir, motor çizer (K2); python-pptx üretim için yığına girer, sandbox imajında değil (K3); motor ayrı küçük
modül ve ayrı süreç (K11).

**Karar.**
1. **Modül ve süreç.** `docgen` modülü sunum yapısı şemasının, yerleşim kataloğunun, ızgaranın, grafik veri biçiminin
   ve kurum şablonunun sahibidir (`presentation_templates`, RLS + FORCE). Güvenilmez şablon dosyası ve çizim yalnızca
   `docgen-service`'te çalışır: iç uçlar, çıkış ağı yok, kendi DB kullanıcısı (`hisar_svc_docgen-service`) ve nesne
   deposu öneki. Çağıran başına servis belirteci ve kiracı imzalı iş belirteci birlikte denetlenir. portal-api şablon
   kaydını ve yetkiyi yönetir, dosyaya dokunmaz.
2. **Hibrit üretim.** Model `Deck` (sürümlü) verir: katalog yerleşimi + değişkenler ya da 12 sütunlu serbest ızgara.
   Motor hizalar, yazı boyutunu sığdırır, grafikleri PowerPoint'in yerel grafiği olarak yazar (düzenlenebilir).
   Sandbox yalnızca hesap ve özel görsel içindir.
3. **Tek grafik biçimi.** `ChartSpec` sohbetteki `hisar-chart` bloğu (Recharts) ile sunum grafiğinin ortak
   biçimidir; yalnızca iki tarafın da çizebildiği türler.
4. **Şablon güvenliği.** Kabul: .pptx ve .potx (yüklemede .pptx'e çevrilir; içinde slayt olan şablon reddedilir — K2).
   Red: makro (içerik türü ya da `vbaProject`), ActiveX, OLE / gömülü nesne, dış ilişki, parolalı dosya, boyut ve
   açılmış boyut sınırı aşımı (kısıttan). Logo PNG / JPEG, meta verisiz yeniden kodlanır.
5. **Teslim.** docgen bayt döner; harness aracı `create_presentation` dosyayı mevcut `generated_files` yoluyla teslim
   eder (B1). Yapı ve metin loglanmaz.
6. **Önizleme.** Motor aynı yerleşim sonucundan HTML önizleme üretir; A2'de saklanmaz ve portala çıkmaz, A3 öz
   denetimi kullanır.

**Reddedilenler.** Sandbox'ta model kodu (K2); python-pptx'i sandbox imajına koymak (K3); harness içinde çizim
(güvenilmez dosya ajan sürecinde açılırdı, K11); LibreOffice ile önizleme (yığında yok, büyük saldırı yüzeyi);
örnek slaytları kütüphane iç yöntemiyle silmek (§1.1).

**Değişim yolu.** `PresentationRenderer` sözleşmesi korunarak başka üretici adaptörle; Word / Excel üretimi aynı
modüle yeni sözleşmeyle (ayrı ADR eki). Geri dönüş: araç asistan tanımından kaldırılır, süreç kapatılır; dosyalar
`generated_files` saklama süresiyle silinir.
```
