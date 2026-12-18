# GY ekleri — harfiyen metin (sürüm 1; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Taslaktır. Yürürlük commit'inde iki parça birlikte girer. K1 ya da K2 farklı karara bağlanırsa ilgili madde o
karara göre yeniden yazılır.

## 1. `docs/adr/README.md` › dizin satırı (satır 53)

```markdown
| 037 | Sohbet ekranı ve yerleşik genel asistan | geçerli | EN planı adları (aşağıda); GY eki: yetenekler kurum anahtarıyla |
```

## 2. `docs/adr/README.md` › ADR-037'nin sonuna (UX1 ekinden sonra)

```markdown
**Ek (GY, 2026-12-18, TL: "<TL'nin onay sözü>").** Madde 2'deki "dokümansız; araç yalnızca `calculate`" ve madde 5
değişir. Genel asistan, kurumun açtığı yeteneklerle çalışır:
1. **Yetenekler kurum anahtarıdır.** `tenant_general_assistant` sütunları: kod çalıştırma, dosya ekleme, belge
   araması, kişisel bellek, planlama, grafik, sunum (varsayılan açık) ve web araması (varsayılan kapalı). Satırsız
   kurum aynı varsayılanları alır. Owner/admin değiştirir, denetim kaydı içeriksizdir. Kapalı anahtarın aracı
   modele verilmez. Dosya ekleme kapalıyken genel sohbete ek bağlanmaz (`general_attachments_disabled`). Planlama PY
   ile, grafik ve sunum SM ile bağlanır; bağlanana kadar etkisizdir.
2. **Belge araması** yalnızca kurumun genel sohbete bağladığı koleksiyonlarda (`general_assistant_collections`) ve
   kullanıcının erişebildiği kadarıyla yapılır (asistanla aynı ACL kuralı). Arama kipi `routed`. Bağlı ya da görünür
   koleksiyon yoksa araç verilmez ve "erişimin yok" kuralı geçerli kalır. Kaynak koruması kapalı kalır: genel bilgiyle
   cevap serbesttir, belge iddiası kaynak numarasıyla yazılır.
3. **Kod çalıştırma** ağsızdır ve konuşmanın kalıcı çalışma alanıyla (ADR-053) koşar. Ham ek (ADR-042) genel sohbette
   de sandbox'a girer. Kurumun sandbox kısıtları aynen geçerlidir.
4. **Kişisel bellek** (ADR-084) kullanıcının kendi kapatma tercihine ve `memory_enabled` kısıtına uyar. Notlar genel
   asistanın kendi ad alanındadır.
5. **Web araması** (ADR-107) yalnızca kurumun web araması (`web_search_allowed`) ile genel sohbet anahtarı birlikte
   açıkken kullanılır.
6. **Yalnızca portal sohbeti.** Yetenekler yalnızca portal sohbet anahtarına verilir. API anahtarı ve görev
   `assistant:general-assistant`'ı bugünkü tanımla (yalnızca `calculate`) çalıştırır. Gömülü pencere ve telefonda
   genel asistan yoktur (değişmedi).

*Sonuç.* Genel asistan artık kurum belgesine dayanabilir. Yanlış bilgi riski ekranda ve talimatta açıkça söylenmeye
devam eder. Sandbox kapasitesi (kurum başına eş zamanlı sandbox ve kalıcı alan) bütün çalışanlarla paylaşılır.
Değerler sondaki sunucu ölçümünde gözden geçirilir.
```
