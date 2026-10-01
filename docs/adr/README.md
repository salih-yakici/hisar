# Mimari karar kaydı

Her kayıt: karar, gerekçe, reddedilen alternatifler, geri dönüş koşulu.
Yeni karar → bu dosyaya ekle. Mevcut kararı değiştiriyorsan eskisini silme,
"geçersiz kılındı" diye işaretle.

---

## ADR-001 — Vektör deposu: pgvector

**Karar.** Vektörler Postgres'te pgvector uzantısıyla saklanır.

**Gerekçe.**
- Postgres zaten kuruluyor; yeni servis, yedekleme, izleme, sürüm döngüsü yok
- Doküman meta verisi, ACL ve vektör aynı işlemde — silme atomik, hayalet veri yok
- Hibrit arama tek sorguda (FTS + vektör)
- Kiracı izolasyonu veritabanı seviyesinde (RLS); ayrı vektör DB'de izolasyon
  uygulama kodunun doğruluğuna bağlı kalır
- Tek `pg_dump` ile tutarlı yedek

**Reddedilenler.** Qdrant: gerçek avantajları var (filtreli arama performansı,
bellek) ama 10M altı vektörde fark etmiyor. Milvus: dağıtık sistem, etcd + nesne
deposu + çoklu bileşen; milyarlarca vektör için tasarlanmış, bu ölçekte boşa efor.

**Geri dönüş koşulu.** Toplam vektör > 5M VEYA p95 arama > 200 ms → Qdrant
değerlendirilir. Arama katmanı `search(tenant_id, collection_ids, query, filters)`
arayüzünün arkasında; geçiş birkaç günlük iş olmalı.

---

## ADR-002 — Ajan çalışma zamanı: LangGraph

**Karar.** LangGraph (MIT) üzerine kendi ince sarmalayıcımız.

**Gerekçe.** MIT lisansı çok kiracılı ticari kullanıma açık. Durum yönetimi,
checkpoint ve araç döngüsü hazır geliyor.

**Reddedilenler.**
- **n8n** — Sustainable Use License; ticari SaaS olarak sunmak ayrı lisans
  gerektirir. İç otomasyonda kullanılabilir, üründe kullanılamaz.
- **Dify** — Apache 2.0 üzerine çok kiracılık kısıtı eklenmiş.
- **Flowise** — lisans bilgisi kaynaklar arasında tutarsız, bakım durumu belirsiz.
- **Langflow** — lisansı temiz (MIT) ama sınırlandırılmamış Python bileşenleri
  var; müşteriye açılırsa sunucuda rastgele kod çalıştırma riski. İÇ GELİŞTİRME
  ve DEMO aracı olarak kullanılabilir, üretim çalışma zamanı olarak değil.
- **Düz LangChain zincirleri** — araç çağıran, durum tutan ajan için yanlış
  soyutlama; ilk ay hızlı gider, ikinci ay yeniden yazılır.

---

## ADR-003 — Gateway: LiteLLM, portal ayrı

**Karar.** Tüm model trafiği LiteLLM'den geçer. Portal LiteLLM'in yönetim API'sini
çağırır; kendi anahtar tablosunu TUTMAZ.

**Gerekçe.** Anahtar, kota ve kullanım kaydı kutudan çıkıyor. İki yerde anahtar
tutmak senkron sorunu doğurur ("portalda var, gateway'de yok").

**Not.** LiteLLM'in kendi admin arayüzü markalanamıyor (renk ve ürün adı enterprise
özelliği). Müşteriye gösterilecek yüz kendi portalımız.

---

## ADR-004 — Keycloak Faz 1'de yok

**Karar.** Kimlik portal-api içinde; Keycloak ertelendi.

**Gerekçe.** İlk aşamada az sayıda kiracı var ve yetki kiracı seviyesinde.
Keycloak ayrı bir bileşen, ayrı sürüm döngüsü, ayrı arıza modu.

**Geri dönüş koşulu.** İkinci kiracı üretime girdiğinde VEYA yetki kullanıcı
bazına indiğinde VEYA müşteri SSO isteyince. OIDC'ye geçiş kolay olsun diye
kimlik katmanı baştan soyutlanır.

---

## ADR-005 — Langfuse self-hosted, içerik loglaması kapalı

**Karar.** Langfuse kendi sunucumuzda çalışır. LiteLLM'de
`turn_off_message_logging: true`.

**Gerekçe.** Langfuse Cloud kullanmak müşteri istek ve cevaplarını yurt dışına
gönderir — tüm değer önerisini bozar. İçerik loglaması açık olursa müşteri verisi
geliştirici aracında birikir; KVKK açısından veri işleyen konumuna girilir.

**Not.** Langfuse'ün self-hosted mimarisi Postgres yanında ClickHouse, Redis ve
S3 uyumlu depolama ister. Bunlar seçilen bileşenler değil, Langfuse'ün bagajı.

**Langfuse denetim sistemi DEĞİLDİR.** Kayıtları silinebilir. Müşteriye gösterilecek
denetim izi ayrı append-only tabloda tutulur.

---

## ADR-006 — Görsel ajan tasarımcısı yapılmayacak

**Karar.** Müşteri ajan TASARLAMAZ, şablon YAPILANDIRIR.

**Gerekçe.** Üç sebep:
1. Akışı model belirler (hangi aracı ne zaman çağıracağına model karar verir);
   akış çizdirmek olmayan bir kontrolü varmış gibi göstermektir
2. Tasarım kontrolü müşteride, kalite sorumluluğu bizde kalır — kötü takas
3. Görsel ajan tasarımcısı emtia; o alanda ürün ekipleriyle yarışmak bizim oyunumuz değil

**Bunun yerine.** Şablon seç → çatalla → form doldur (model, prompt, koleksiyon,
araç kutucukları) → test et.

**Geri dönüş koşulu.** Üç müşteri ısrarla talep ederse. O noktada önce sor:
gerçekten kurmak mı istiyorlar, yoksa mevcut şablon yetersiz mi? Genelde ikincisi
ve cevabı yeni bir şablondur.

---

## ADR-007 — Salt okunur başlangıç

**Karar.** Faz 2 ve Faz 3'ün başında ajanlar yalnızca okur.

**Gerekçe.** Yazma yetkisi olunca onay motoru, geri alma semantiği ve etki alanı
sınırları gerekir — bunlar platform eforunun en büyük kalemi. Salt okunur başlamak
kanıt üretmenin en hızlı yolu ve risk profili tamamen farklı.

**İlerleme.** Salt okunur → taslak → onaylı uygulama → sınırlı otonomi.
Her müşteri için ayrı ayrı, kanıt biriktikten sonra.

---

## ADR-008 — Open WebUI: tek demo instance, müşteriye özel talep üzerine

**Karar.** Varsayılan kurulum tek markalı demo instance'ıdır (`demo.sirket.com`),
müşteri verisi barındırmaz. Müşteri sohbet arayüzü isterse ona özel bir instance
açılır; instance içinde çok kiracılık kurulmaz.

**Gerekçe.**
- Open WebUI tek organizasyon için tasarlanmış; kullanıcı ve grup desteği var ama
  kiracılar arası sert izolasyon yok. Paylaşımlı instance'ta bir yapılandırma
  hatası veri sızdırır.
- İzolasyonu container sınırına taşımak hem daha güvenli hem daha basit.
- Çoğu müşteri API'yi kendi uygulamasına bağlar, sohbet arayüzü istemez. Herkese
  instance açmak boşa kaynak.

**Nasıl.** Müşteriye özel instance üç şeyle ayrışır: kendi veritabanı, kendi
LiteLLM sanal anahtarı, kendi alt alan adı. Anahtar kiracıya bağlı olduğu için
kullanım ve kota otomatik doğru yere yazılır.

**Kurulum otomatik olmalı** (`provision_openwebui.sh`). Elle kurulum ikinci
müşteride hata üretir.

**Geri dönüş koşulu.** 20+ instance'ta model yorulur (RAM, sürüm yönetimi, N
hata ayıklama noktası). O noktada iki seçenek: Kubernetes'e geçip pod yapmak,
ya da kendi sohbet arayüzünü yazmak (~15-20 kişi-gün; portal ve OpenAI uyumlu
agent-service zaten var, geriye akışlı sohbet ekranı kalıyor).

**Lisans.** Open WebUI son sürümlerde markalamanın kaldırılmasını kısıtlayan bir
madde içeriyor. Beyaz etiket planlanıyorsa kullanılan sürümün lisansı okunmalı.

---

## ADR-009 — Tek giriş kapısı ve anahtar devri

**Sorun.** agent-service kendi `/v1/chat/completions` ucunu sunuyor
(`model: assistant:<slug>`). Bu çağrı LiteLLM'den geçmiyor. Ajan içeride 5-10
model çağrısı yapıyor — bunlar kimin bütçesinden düşüyor?

**Karar.**
1. agent-service istekteki müşteri anahtarını (`sk-...`) alır
2. Girişte LiteLLM `/key/info` ile doğrular — kendi doğrulama mantığını yazmaz
3. İçerideki tüm model çağrılarını **aynı anahtarla** LiteLLM üzerinden yapar
4. Kendi servis anahtarını kullanmaz

**Sonuç.** Harcama doğru kiracıya yazılır, kota tek yerden uygulanır, kullanım
raporu tutarlı kalır.

**İstisna: sistem anahtarı.** İndeksleme sırasındaki gömme çağrıları müşteri
bütçesinden düşmez — platform maliyetidir. Bunlar ayrı bir `sk-system-ingest`
anahtarıyla yapılır, `metadata.tenant_id` yine doldurulur ki maliyet atfedilebilsin.

**Yapılmayacak.** agent-service'i LiteLLM'in arkasına koymak teknik olarak
mümkün ama akış izlenemez hale gelir; iz kaydı ve araç çağrıları gateway'den
görünmez.

---

## ADR-010 — Veritabanı rol ayrımı (RLS'in gerçekten çalışması)

**Sorun.** Postgres'te tablo sahibi ve superuser rolleri RLS politikalarını
varsayılan olarak **atlar**. Uygulama tabloların sahibi rolle bağlanırsa
politikalar hiç uygulanmaz — testler geçer, sızıntı sessizce mümkün olur.
`SET LOCAL app.tenant_id` yazmak tek başına yetmez.

**Karar.** Üç rol:

| Rol | Yetki | Kullanım |
|---|---|---|
| `llmplat_owner` | Tablo sahibi, DDL | Yalnızca Alembic göçleri |
| `llmplat_app` | DML, `NOBYPASSRLS`, sahip DEĞİL | Uygulama bağlantısı |
| `llmplat_ro` | SELECT | Raporlama, hata ayıklama |

Her kiracı tablosunda ayrıca:
```sql
ALTER TABLE <tablo> FORCE ROW LEVEL SECURITY;
```
`FORCE` olmadan sahip rol politikayı atlamaya devam eder.

**Doğrulama.** CI'da bir test: `llmplat_app` ile bağlan, `app.tenant_id`
ayarlamadan `SELECT` çalıştır, sıfır satır dönmeli. Dönerse RLS kurulu değildir.

---

## ADR-011 — Gömme modeli geçiş yolu

**Sorun.** `chunks.embedding` sütunu `vector(1024)` olarak sabit. Gömme modeli
değişirse tüm parçaların yeniden indekslenmesi gerekir; 200.000 parçada bu
saatler sürer ve bu süre boyunca arama bozuk çalışır.

**Karar.** Baştan iki alan:

```sql
ALTER TABLE chunks ADD COLUMN embedding_model text NOT NULL DEFAULT 'bge-m3';
```

Geçiş kademeli, çift yazmayla:
1. Yeni model için ikinci sütun eklenir (`embedding_v2 vector(<n>)`)
2. Arka plan işi eski parçaları yeni modelle yeniden gömer — **kısıtlı hızda**,
   sohbet trafiğini etkilemeden (bkz. `docs/11-kisitlar.md`)
3. Yeni dokümanlar her iki sütuna da yazılır
4. Kapsama %100 olunca arama yeni sütuna geçer
5. Eski sütun ve indeks düşürülür

**Değerlendirme seti zorunlu.** Geçiş öncesi ve sonrası Recall@8 karşılaştırılır.
Düşüş varsa geçiş geri alınır.

---

## ADR-012 — RAG ve ajan birinci günden, kısıtlarla

**Karar.** Mimari tam kapsamlı kurulur: RAG hattı ve ajan katmanı birinci
günden mevcuttur. Kontrol, kapsamı daraltarak değil kısıt koyarak sağlanır.

**Gerekçe.** Sonradan vana açmak yapılandırma işidir; sonradan mimari eklemek
yeniden yazmadır. Çok kiracılık, araç yetki modeli, denetim kaydı ve
değerlendirme altyapısı sonradan eklenemez — baştan olmalı.

**Kısıtlar.** `docs/11-kisitlar.md`. Özetle: 3 pilot kiracı, tek eşzamanlı
indeksleme işi, salt okunur araçlar, istek başına token tavanı, kiracı başına
eşzamanlı ajan sınırı.

**Langfuse buna bağlı.** Ajan katmanı birinci günden varsa iz kaydı ve
değerlendirme veri setleri de birinci günden gerekli. Erteleme tartışması kapandı.

**Gevşetme.** Metrik ölçülmeden kısıt artırılmaz; tek seferde iki katından fazla
artırılmaz; değişiklik denetim kaydına düşer.
