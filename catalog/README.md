# Asistan kataloğu

Her dosya bir şablon (docs/03 › Asistan tanımı şeması, docs/07 › Şablon ve çatallama).
Müşteri "Kullan" dediğinde şablon kiracıya kopyalanır (`assistants` tablosu); sonraki şablon
değişiklikleri var olan asistanları değiştirmez — `version` hangi sürümden çatallandığını gösterir.

- `verified: true` yalnızca şablonun değerlendirme seti (en az 40 senaryo, docs/07) geçince
  verilir. 1.6'daki şablonlar önizlemedir.
- Model takma adı (`strong` / `medium`), araçlar yerleşik havuzdan (docs/07), en fazla
  `tools_per_assistant`.
- `category`: şablon seçim ekranındaki süzgeç (ör. İnsan kaynakları, Hukuk, Finans, Genel); yoksa "Genel".
- portal-api ve ops-api açılışta okur ve doğrular; hatalı şablon servisi başlatmaz. Konsoldan yayımlanan şablonlar
  için aşağıda **Konsoldan yayım**.

## Kurumdan gelen şablon (SD)

Kurum yöneticisi asistan sayfasında **Dene ve yayınla › Sürümler › Şablon olarak dışa aktar** ile `<kısa ad>.yaml`
indirir ve bize gönderir. Bağlantılar, koleksiyonlar, alt asistanlar, gruplar ve kurumun kendi skill'leri dosyada
yoktur; başındaki yorum neyin çıkarıldığını (tür + sayı) ve katalog kartından kurulmuş bağlantıların adını söyler.
Kurumun izniyle operatör de alabilir (sunucuda, `infra/`): `make assistant-export s=<kurum>` asistanları listeler,
`make assistant-export s=<kurum> a=<asistan> r="<izin / gerekçe>"` dosyayı `catalog/gelen/`'e yazar (gerekçe kurumun
denetim kaydına girer). Kataloğa eklemeden önce:

1. **Kurum izi:** talimatta ve açıklamada kurum adı, kişi adı, iç adres, proje kodu, gizli bilgi kalmasın.
2. **Ad ve kısa ad:** genel bir ad ve dosya adıyla aynı `slug` (çakışmasın); `version: 1`.
3. **Açıklama, kategori, belge türleri, örnek sorular:** doldur (boş gelir); kategori Katalog süzgecinde görünür.
4. **Bağlantı gerektiren talimat:** "önerilen bağlantılar" yorumu varsa talimatta bağlantı yokken ne yapacağını yaz.
5. **Doğrulama:** `verified: false` kalır; doğrulanmış sayılmak için en az 40 senaryoluk değerlendirme gerekir.
6. **Yükleme denemesi:** dosyayı `catalog/`'a koy, `cd backend && uv run pytest -q tests/modules/studio` (yükleyici
   kuralları), commit; sunucuda `guncelle.sh`.

## Konsoldan yayım (SK, ADR-080)

Şablonu bütün kurumlara ya da seçtiklerine commit ve `guncelle.sh` olmadan yaymak için operatör konsolu › **Şablonlar**
(`platform-operator` ya da yalnızca katalog için `catalog-editor`; hesap: `make kc-operator email=… rol=catalog-editor`).
YAML'ı (yukarıdaki listeden geçmiş, kurumdan gelen dosya dahil) yükle → taslak → **Yayımla** (hedef: bütün kurumlar ya
da kısa adla seçili kurumlar). Kurallar bu klasördeki şablonlarla aynı; `verified` ve `evaluation` yalnızca burada
(değerlendirme seti git'te). Kısa ad buradaki bir dosyayla çakışamaz. Yayımlanan sürüm değişmez; yeni sürüm, o
şablondan kurulmuş asistanlara portalda bildirim olarak gider (kurum farkı görüp taslağa uygular). **Geri çek** yeni
kurulumu kapatır, var olan asistanlar çalışır. Bütün kurumlara kalıcı şablon (doğrulanmış olacaksa) yine bu klasöre
dosya olarak eklenir.

## Skill'ler (`skills/<slug>/`, ADR-045)

Her skill bir klasör: `SKILL.md` + isteğe bağlı ek metin dosyaları (`references/`, `templates/`, `examples/`).
Klasör adı = `name`.

```markdown
---
name: jql-yazimi
description: Ne işe yaradığı ve modelin onu hangi isteklerde yüklemesi gerektiği (≤ 1024).
metadata:
  title: JQL yazımı          # arayüzdeki ad
  kind: gorev                # gorev: gerektiğinde read_skill ile yüklenir · bicim: talimata her zaman eklenir
  category: Jira
  version: '1'               # içerik değişince artır
---

# Yönerge (markdown)
```

- `bicim`: gövde ≤ 1500 karakter, ek dosya yok. `gorev`: gövde ≤ 20 000; ek dosyalar yalnızca metin.
- Betik dosyaları sandbox (H5) gelene kadar çalıştırılmaz, yalnızca okunur. Skill araç vermez.
- Bağlantı kartı skill önerebilir: `mcp/catalog.yaml` › `skills: [...]` (bilinmeyen skill servisi başlatmaz).
- portal-api ve agent-service açılışta okur ve doğrular; hatalı skill servisi başlatmaz.
