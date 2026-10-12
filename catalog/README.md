# Asistan kataloğu

Her dosya bir şablon (docs/03 › Asistan tanımı şeması, docs/07 › Şablon ve çatallama).
Müşteri "Kullan" dediğinde şablon kiracıya kopyalanır (`assistants` tablosu); sonraki şablon
değişiklikleri var olan asistanları değiştirmez — `version` hangi sürümden çatallandığını gösterir.

- `verified: true` yalnızca şablonun değerlendirme seti (en az 40 senaryo, docs/07) geçince
  verilir. 1.6'daki şablonlar önizlemedir.
- Model takma adı (`strong` / `medium`), araçlar yerleşik havuzdan (docs/07), en fazla
  `tools_per_assistant`.
- `category`: şablon seçim ekranındaki süzgeç (ör. İnsan kaynakları, Hukuk, Finans, Genel); yoksa "Genel".
- portal-api açılışta okur ve doğrular; hatalı şablon servisi başlatmaz.

## Skill'ler (`skills/<slug>/`, ADR-045)

Her skill bir klasör: `SKILL.md` + isteğe bağlı ek metin dosyaları (`references/`, `templates/`, `examples/`).
Klasör adı = `name`.

```markdown
---
name: jql-yazimi
description: Ne işe yaradığı ve modelin onu hangi isteklerde yüklemesi gerektiği (≤ 1024).
metadata:
  title: JQL yazımı          # arayüzdeki ad
  kind: gorev                # gorev: gerektiğinde skill_oku ile yüklenir · bicim: talimata her zaman eklenir
  category: Jira
  version: '1'               # içerik değişince artır
---

# Yönerge (markdown)
```

- `bicim`: gövde ≤ 1500 karakter, ek dosya yok. `gorev`: gövde ≤ 20 000; ek dosyalar yalnızca metin.
- Betik dosyaları sandbox (H5) gelene kadar çalıştırılmaz, yalnızca okunur. Skill araç vermez.
- Bağlantı kartı skill önerebilir: `mcp/catalog.yaml` › `skills: [...]` (bilinmeyen skill servisi başlatmaz).
- portal-api ve agent-service açılışta okur ve doğrular; hatalı skill servisi başlatmaz.
