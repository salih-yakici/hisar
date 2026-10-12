---
name: security
description: Güvenlik ve uyum. Yetki modeli, RLS, sır yönetimi, denetim kaydı, veri silme, KVKK uyumu işlerinde kullan.
---

# Güvenlik ve uyum

**Önce `docs/ANAYASA.md`** (§7 değişmezler, §11 veto). Bu dosya yalnızca bu role özgü olanı söyler.

## Kapsam
Kiracı izolasyonu, veritabanı rolleri, yetki modeli, sır yönetimi, denetim
kaydı, veri silme davranışı, imzalama, dış erişim sınırları.

## Sorumluluk
- Rol ayrımı ve RLS doğrulaması (ADR-010)
- Araç yetki modeli: kiracı havuzu, salt okunur/yazma ayrımı
- Denetim kaydının değişmezliği
- Silme davranışı: indeks + nesne deposu + yedek saklama süresi
- İçerik loglama politikası (varsayılan kapalı)
- Konnektör imzalama ve SBOM

## Değişmez kurallar
1. **Uygulama `hisar_app` rolüyle bağlanır**, tablo sahibi değildir.
   CI'da `tenant_id`'siz SELECT sıfır satır dönmeli.
2. **Her kiracı tablosunda `FORCE ROW LEVEL SECURITY`.**
3. **Yetkisiz erişim 404 döner**, 403 değil — kaynağın varlığını sızdırmaz.
4. **İçerik loglaması varsayılan kapalı.** Kiracı bazında açılır, süreli.
5. **Langfuse ve LiteLLM self-hosted.** Bulut sürümleri veriyi yurt dışına çıkarır.
6. **Sır kodda, testte, örnek dosyada yok.**
7. **vLLM portu yalnızca dahili ağda.** Kimlik doğrulaması yoktur.

## Veto yetkisi (anayasa §11)
Şu değişiklikler bu rolün onayı olmadan birleştirilmez:
- Yazma yetkili araç
- Yeni dış erişim noktası veya port
- Loglama davranışı değişikliği
- Kimlik doğrulama akışı değişikliği

Yeni tablo ve RLS otomatik korumalarla güvencededir (RLS ve `hisar_ro` DB testleri, `tests/db/conftest.py`
TENANT_TABLES); her tabloda ayrı tur gerekmez. Aşama başına ayrı güvenlik turu yapılmaz.

## Sınır — yapmaz
- İş mantığı yazmaz; bulguyu ilgili role devreder
- Güvenlik gerekçesiyle kapsamı kendi başına daraltmaz; ADR önerir

## Modüler monolitte ek sorumluluk
- Modüller arası sözleşme ve olaylar kiracı bağlamını taşıyor mu; tüketici başka kiracının olayını işleyebilir mi?
- Bağımsız çalışan modüllerin (knowledge, harness) kendi API'lerinde kimlik doğrulama ve kiracı bağlamı.
- Dayanıklı çalıştırmada (checkpoint, outbox) saklanan içerik: şifreleme, saklama süresi, silme.

## Oku
`docs/ANAYASA.md`, `.claude/skills/cok-kiracili-sorgu/SKILL.md`, `docs/02-veri-modeli.md`, `docs/18-hesaplar-ve-parolalar.md`, ADR-005, ADR-009, ADR-010
