# GY ekleri — harfiyen metin (sürüm 2; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Taslaktır. §1 (anayasa) GY adım 1'in göçüyle aynı commit'te ya da ondan önce yürürlüğe girer: tablo sahipliğini
`tests/test_modules.py` ve `scripts/db_roles.py` §2'den okur (WA Ek 0 emsali). §2–§5 GY'nin yürürlük commit'inde
girer. K1 farklı karara bağlanırsa §3 madde 1 o karara göre yeniden yazılır. Sürüm 1'den fark: §1 eklendi, §3 düzeltildi
(FK yok, arama kipi `auto`, eski ekler, bellek), §4 ve §5 eklendi.

## 1. `docs/ANAYASA.md` §2 › studio satırı (satır 88, tam yeni metin)

```markdown
| **studio** (asistan stüdyosu) | Asistan tanımı, sürüm, yayın kuralı (eşik karşılaştırması dahil), kurum skill'i, gömme ayarı, kurum talimatı, genel asistan ayarı ve genel sohbete bağlı koleksiyonlar, şablon kataloğu (ADR-080), bekleme ifadeleri | `assistants` `assistant_versions` `assistant_collections` `assistant_avatars` `assistant_embeds` `tenant_publish_rules` `tenant_skills` `tenant_skill_versions` `tenant_agent_settings` `tenant_general_assistant` `general_assistant_collections` `catalog_templates` `catalog_template_versions` `catalog_template_audience` `catalog_template_events` `wait_phrases` `tenant_wait_phrases` | portal içinde |
```

## 2. `docs/adr/README.md` › dizin satırları

```markdown
| 037 | Sohbet ekranı ve yerleşik genel asistan | geçerli | EN planı adları (aşağıda); GY eki: yetenekler kurum anahtarıyla |
```

```markdown
| 084 | Kullanıcı ve asistan belleği: Store anlamsal dizini (AM5, 2026-11-01) | geçerli | GY eki: genel sohbette kullanıcı başına |
```

(042 ve 053 satırları değişmez; ekleri bölüm metnindedir.)

## 3. `docs/adr/README.md` › ADR-037'nin sonuna (UX1 ekinden sonra)

```markdown
**Ek (GY, 2026-12-18, TL: "<TL'nin onay sözü>").** Madde 2'deki "dokümansız; araç yalnızca `calculate`" ve madde 5
değişir. Genel asistan, kurumun açtığı yeteneklerle çalışır:
1. **Yetenekler kurum anahtarıdır.** `tenant_general_assistant` sütunlarıdır: kod çalıştırma, dosya ekleme, belge
   araması, kişisel bellek, planlama, grafik ve sunum varsayılan açık; web araması varsayılan kapalı. Satırsız kurum
   aynı varsayılanları alır. Her sütun, onu bağlayan işin göçüyle gelir (planlama PY'den, grafik ve sunum SM'den
   sonra). Değiştirmek `studio.assistants.manage` izni ister. Denetim kaydı içeriksizdir (anahtar durumları ve
   koleksiyon sayısı; web ayrı alanda). Kapalı anahtarın aracı modele verilmez.
   **Dosya ekleme kapalıyken** genel sohbete yeni ek bağlanmaz (`general_attachments_disabled`). Konuşmanın önceki
   ekleri de modele ve sandbox'a gitmez; ekler silinmez, anahtar açılınca geri gelir. Bu, ADR-038'in metin eklerini
   de genel sohbette kapatır.
2. **Belge araması** yalnızca kurumun genel sohbete bağladığı koleksiyonlarda (`general_assistant_collections`) ve
   kullanıcının erişebildiği kadarıyla yapılır (asistanla aynı ACL kuralı).
   - Bağ, ADR-060 gereği knowledge'a FK taşımaz. Bağlarken koleksiyon aynı işlemde denetlenir (bu kurumda var ve
     etkin). Silinen koleksiyon `studio.on_collection_deleted` ile bağdan düşer, yetim bağ
     `hisar_dangling_references`'ta görünür.
   - Arama kipi `auto`: ön arama yok, model araçla karar verir (genel sohbet iletilerinin çoğu belge istemez).
   - Kaynak koruması kapalı kalır, genel bilgiyle cevap serbesttir. Belge iddiası `[n]` ile yazılır, talimat kuruma
     özgü soruda önce aramayı ister.
   - Belge kapalıysa ya da görünür koleksiyon yoksa araç verilmez ve "erişimin yok" kuralı geçerlidir.
3. **Kod çalıştırma** ağsızdır ve tarayıcısızdır; hiçbir anahtar bunları açmaz. Konuşmanın kalıcı çalışma alanıyla
   (ADR-053) koşar. Ham ek (ADR-042) genel sohbette de sandbox'a girer. Kurumun sandbox kısıtları aynen geçerlidir,
   kişi başına pay yoktur.
4. **Kişisel bellek** (ADR-084 eki) kurum anahtarıyla izinli olur, ama her kullanıcı için kapalı başlar; kullanıcı
   kendisi açar.
5. **Web araması** (ADR-107) yalnızca kurumun web araması (`web_search_allowed`) ve genel sohbet anahtarı birlikte
   açıkken kullanılır. Panel, sorgunun yurt dışındaki hizmete gittiğini yazar. Belge ya da dosya da açıksa "belge
   içeriği sorguya girebilir" uyarısını gösterir.
6. **Yalnızca etkileşimli portal sohbeti.** Yetenekler yalnızca amacı portal sohbeti olan ve arka planda olmayan
   anahtara verilir. API anahtarı, görev, arka plan koşusu ve önizleme `assistant:general-assistant`'ı bugünkü
   tanımla (yalnızca `calculate`) çalıştırır. Gömülü pencere ve telefonda genel asistan yoktur (değişmedi).

*Sonuç.* Genel asistan artık kurum belgesine dayanabilir. Yanlış bilgi riski ekranda ve talimatta söylenmeye devam
eder; arama kipi ve uydurma oranı sunucuda ölçülür. Sandbox kapasitesi bütün çalışanlarla paylaşılır. Ham ek, dosya
ekleme kapalıyken de bugünkü gibi 24 saat saklanır ama kullanılmaz.
```

## 4. `docs/adr/README.md` › ADR-084'ün sonuna

```markdown
**Ek (GY, 2026-12-18, TL: "<TL'nin onay sözü>").** Genel sohbette kullanıcı belleği. "Varsayılan kapalı" kuralı kişi
düzeyinde korunur:
- Kurumun genel sohbet bellek anahtarı (ADR-037 GY eki) yalnızca izin verir.
- Kullanıcı kendi bellek ayarında "genel sohbette hatırla"yı açmadıkça genel asistan not okumaz ve yazmaz. Bu tercih,
  var olan kişisel ayar kaydında ayrı bir alandır (`general_chat`, yoksa kapalı). Genel "kapalı" tercihi her şeyi
  kapatır.
- Notlar genel asistanın ad alanındadır. Yazma kuralı aynen: araçla ve görünür; koşuda güvenilmeyen içerik görüldüyse
  onay kartıyla.
- Öteki asistanlarda davranış değişmez.
```

## 5. `docs/adr/README.md` › ADR-042 ve ADR-053'ün sonuna (birer cümle)

ADR-042:

```markdown
**Ek (GY, 2026-12-18).** "Ham ek yalnızca kod çalıştırması açık asistan için" kuralı genel sohbeti de kapsar: kurumun
genel sohbette kod çalıştırma ve dosya ekleme anahtarları açıkken genel asistan da asistan sayılır (ADR-037 GY eki).
```

ADR-053:

```markdown
**Ek (GY, 2026-12-18).** Kalıcı çalışma alanı genel sohbet konuşmasında da açılır (kod çalıştırma anahtarı açıkken,
yalnızca etkileşimli portal sohbetinde, kök çalıştırmada). Ağ genel sohbette her zaman kapalıdır.
```
