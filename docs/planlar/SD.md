# Plan: SD — Asistanı şablon olarak dışa aktarma

**Durum: onaylandı (TL, 2026-10-25: "Plan + kart adı yorumu").** Kaynak: TL (2026-10-25): "bir tenanttan geliştirilen agentları şablona çevirmek
istiyorum"; karar: kurum kendisi dışa aktarır (operatör müşteri verisine erişmez).

## Amaç
Kurum yöneticisi bir asistanını katalog şablonu biçiminde (`catalog/<ad>.yaml`) indirir ve bize gönderir; biz gözden
geçirip katalogya ekleriz (commit + `guncelle.sh`). Operatör kurumun asistan tablolarını okumaz; dışa aktarma kurumun
kendi işlemidir ve denetim kaydına yazılır.

## Davranış
- **Uç:** `GET /assistants/{id}/template-export?version=<n>` (yalnızca owner / admin; sürüm verilmezse yayındaki, yoksa
  taslak) → `text/yaml`, dosya adı `<kısa ad>.yaml`. Denetim `assistant.template_exported` (asistan, sürüm; içerik yok).
- **Dönüşüm (studio domain, saf):** tanım → şablon sözlüğü. Taşınanlar: ad, açıklama, model, sıcaklık, çıktı biçimi,
  araç turu, yerleşik araçlar, katalogdaki skill'ler, kod çalıştırma (+ internet), web tarayıcısı, görev seçenekleri,
  talimat. Çıkarılanlar (kuruma özgü): koleksiyonlar, MCP ve REST bağlantıları ile yazma ayarları, alt asistanlar,
  erişim grupları, kurumun kendi skill'leri. YAML'ın başında yorum olarak "çıkarılanlar" listesi (ad yok, yalnızca
  tür ve sayı) ve gözden geçirme notu. Katalog kartından kurulmuş bağlantılar için yalnızca kart adı
  (`# önerilen bağlantılar: atlassian-cloud, stripe`); adres, belirteç, bağlantı adı yazılmaz. `verified: false`, `version: 1`, `category: Genel`, `example_questions` boş
  (biz doldururuz). Kurum adı dosyaya yazılmaz.
- **Güvence:** üretilen YAML katalog yükleyicisinden (`load_catalog` kuralları: slug, skill'ler, araç sınırı) geçecek
  biçimde; geçmezse uç 422 döner, nedeni yazılır.
- **Portal:** asistan sayfasında sürüm geçmişinin yanında "Şablon olarak dışa aktar" (yalnızca owner / admin), kısa
  açıklama: "Bağlantılar, koleksiyonlar ve kurumun kendi skill'leri dosyaya girmez."

## Adımlar
1. Studio domain dönüşümü + uç + denetim + docs/03 (uç), docs/02 (denetim olayı).
2. Portal düğmesi + çeviri + OpenAPI tipleri; docs/10.
3. Katalog ekleme akışı belgesi (`catalog/README.md`: dışa aktarılan dosyayı gözden geçirme listesi — talimatta kuruma
   özgü bilgi, örnek sorular, kategori).

## Doğrulama
- Birim: dönüşüm (çıkarılanlar gerçekten yok, kurumun skill'leri ayıklanır, eski tanım alanları), üretilen YAML'ın
  `load_catalog`'dan geçtiği gidiş-dönüş testi, yetki (üye 403, başka kurum 404), denetim kaydı.
- Ön yüz: vitest (düğme yalnızca owner / admin), tsc, eslint, prettier; tarayıcıda ekran görüntüsü.
- E2E yalnızca TL isterse.

## Ek (TL, 2026-10-25): düğmenin yeri ve operatör komutu
- Düğme asistan sayfasının başlığında, "Arşivle"nin yanında (yayındaki sürüm, yoksa taslak); sürüm başına düğme yok.
- **Operatör komutu (kurumun izniyle):** `make assistant-export s=<kurum> [a=<asistan>] r="<gerekçe>" [v=<sürüm>]` —
  asistan verilmezse kurumun asistanları listelenir; dosya `catalog/gelen/<asistan>.yaml` (gitignore'da), aynı dönüşüm
  ve YAML. Okuma kurumun kendi kapsamında (RLS); kurumun denetim kaydına operatör kimliği ve gerekçe yazılır. "Operatör
  müşteri verisine erişmez" kararının istisnası: yalnızca kurumun açık izniyle, gerekçe zorunlu (TL: "arkadaşım zaten").
