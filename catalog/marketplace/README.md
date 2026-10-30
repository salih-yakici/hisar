# Ajan pazaryeri paketleri (MP, ADR-062)

Pazaryeri bu aşamada **kapalı altyapıdır** (`marketplace_enabled` = 0). Her klasör bir paket:

```
<paket>/package.yaml     kart, yayıncı, görünürlük, tür, sürüm, yapılandırma şeması, tanım (talimat hariç)
<paket>/instructions.md  talimat — mühürlenir
<paket>/skills/<ad>/     paketin kendi skill'leri (SKILL.md + ek dosyalar) — mühürlenir
```

Yayım: `make package-publish p=<paket>` (operatör, `hisar_ops`). İçerik platformun açık anahtarıyla mühürlenir;
yalnızca harness açar. Aynı içerik ikinci kez yayımlanmaz; içerik değişirse `version` artırılır.

`hisar-sample`: `internal` şablon paket — testler ve platform ekibi için; hiçbir kuruma görünmez.
