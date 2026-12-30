# Mimari karar kaydı

Her kayıt: karar, gerekçe, reddedilen alternatifler, geri dönüş koşulu.
Yeni karar → bu dosyaya ekle. Mevcut kararı değiştiriyorsan eskisini silme,
"geçersiz kılındı" diye işaretle.

---

## Durum dizini (ADR-105 madde 11)

Okuyan önce bu tabloya bakar. Durum: `geçerli`, `değişti` (yerine geçen ADR; eski ADR'nin başlığı altında işaret
notu), `atıl`, `süreç → ADR-105`. Çelişkide ADR metni ve işaret notunun gösterdiği yerine geçen ADR'nin metni
geçerlidir; karar metinleri değişmez.

| ADR | Başlık | Durum | Yerine geçen / not |
|---|---|---|---|
| 001 | Vektör deposu: pgvector | geçerli |  |
| 002 | Ajan çalışma zamanı: LangGraph | geçerli |  |
| 003 | Gateway: LiteLLM, portal ayrı | geçerli |  |
| 004 | Keycloak Faz 1'de yok | değişti | ADR-013 |
| 005 | Langfuse self-hosted, içerik loglaması kapalı | geçerli |  |
| 006 | Görsel ajan tasarımcısı yapılmayacak | geçerli |  |
| 007 | Salt okunur başlangıç | değişti | ADR-040 |
| 008 | Open WebUI: tek demo instance, müşteriye özel talep üzerine | atıl | kurulmadı (ADR'deki not) |
| 009 | Tek giriş kapısı ve anahtar devri | geçerli |  |
| 010 | Veritabanı rol ayrımı (RLS'in gerçekten çalışması) | değişti | ADR-091 |
| 011 | Gömme modeli geçiş yolu | geçerli |  |
| 012 | RAG ve ajan birinci günden, kısıtlarla | değişti | ADR-040 |
| 013 | Kimlik: Keycloak, Aşama 1.1'den itibaren | değişti | ADR-092 |
| 014 | Kendi kendine kayıt + operatör onayı | değişti | ADR-092 |
| 015 | Kiracı üyeliğinin doğruluk kaynağı: `users` tablosu | değişti | ADR-092 |
| 016 | Gözlemlenebilirlik: Prometheus + Loki + Grafana, kendi sunucumuzda | değişti | ADR-029 |
| 017 | Doküman ayrıştırma: hafif kütüphaneler + kayıt defteri, OCR sonra | geçerli |  |
| 018 | LiteLLM özellikleri bizim portalımız üzerinden sunulur | değişti | ADR-104 |
| 019 | KVKK koruma kuralları: LiteLLM içerik filtresi, kiracı takımına bağlı politika | değişti | ADR-104 |
| 020 | Asistanı müşteri uygulamasına gömme: sunucudan kısa ömürlü opak belirteç | geçerli |  |
| 021 | MCP bağlantıları: LiteLLM MCP geçidi, çıkış vekili, operatör onayı, yalnızca okuma araçları | geçerli |  |
| 022 | Sohbet akışı: gerçek token akışı, tamponsuz yönlendirme, gövde sınırı uygulamada | geçerli |  |
| 023 | Çoklu dil: i18next, Türkçe metin anahtar, İngilizce karşılıklar ayrı dosyada | geçerli |  |
| 024 | Asistan değerlendirmesi: müşterinin altın seti, yargıç + kesin kontroller, süreç içi işçi | değişti | ADR-058 |
| 025 | Anlamsal koruma katmanı: desen + küçük koruma modeli + eylem politikası (b' dar kapsamla karar) | değişti | ADR-104 |
| 026 | GPU sunucusu modelleri: tek H200, Qwen3.8-27B + bge-m3 + Qwen3-Reranker + Qwen3Guard, `bp-` adları | değişti | ADR-057 |
| 027 | Keycloak giriş ve e-posta teması: keycloak.v2 üstüne marka, kayıt Keycloak'ta kalır | geçerli | görünüm: ADR-090 ek 2 |
| 028 | Nesne deposu RustFS (MinIO dağıtımı bıraktı); sürümler özetle sabit | değişti | ADR-028 eki (H15) |
| 029 | Operatör konsolu: ayrı süreç, ayrı realm (parola + OTP), ayrı ana makine | değişti | ADR-069 |
| 030 | Fiyat: liste fiyatı (models.toml) × kurum çarpanı; aylık bütçe LiteLLM'de zorlanır | geçerli |  |
| 031 | Asistan sağlığı: içeriksiz koşu özeti, kategorili hata, referans kodu | değişti | ADR-059 |
| 032 | Konuşma geçmişi (portal), bağlam bütçesi, operatör asistan sağlığı ve konsoldan kurum kısıtları | değişti | ADR-082 |
| 033 | Asistan istatistiği ve k-anonim soru konuları (kurum açar) | geçerli |  |
| 034 | Kurum SSO'su: sihirbaz + DNS kanıtı + operatör onayı | değişti | ADR-092 |
| 035 | Üretimde dış erişim: TLS Traefik'te, Let's Encrypt, öndeki WAF, operatör konsolu VPN'siz | geçerli |  |
| 036 | Kendini iyileştiren döngü: geri bildirim, değerlendirme adayı, eksik bilgi | geçerli |  |
| 037 | Sohbet ekranı ve yerleşik genel asistan | geçerli | EN planı adları (aşağıda); GY eki: yetenekler kurum anahtarıyla |
| 038 | Sohbete dosya ekleme; memnuniyet her asistanda | değişti | ADR-042 |
| 039 | Asistan avatarı ve asistanlara özgü kart görseli | geçerli |  |
| 040 | Onaylı yazma: MCP yazma araçları kullanıcı onayıyla (insan döngüde) | değişti | ADR-044 |
| 041 | Ajan harness: LangChain Deep Agents üzerinde, politika middleware'de | değişti | ADR-055 / ADR-059 |
| 042 | Yalıtılmış çalışma ortamı (sandbox): gVisor, aynı sunucuda süzgeçli Docker API | değişti | ADR-065 |
| 043 | Asistan yaşam döngüsü: taslak, sürüm, yayın, yönetişim kuralları | geçerli |  |
| 044 | İzin katmanı ve kesintili çalıştırma (onayda dur, kaldığı yerden devam) | değişti | ADR-064 |
| 045 | Skill deposu: biçim ve görev skill'leri, aşamalı yükleme, kurum skill'i | değişti | ADR-055 |
| 046 | Çalıştırma API'si, kanal başına yazma politikası, gömülü pencerede onaylı yazma | değişti | ADR-059 |
| 047 | Ajan değerlendirmesi (kayıtlı yanıt), alt asistan, test / üretim ortamları | değişti | ADR-054 |
| 048 | Ölçek: araç kataloğu, anlamsal araç seçimi, çok kopyalı yürütücü, webhook | değişti | ADR-059 |
| 049 | Yönetişim: bağlı sistem araçları için kurum kuralları, bağımlılık uyarıları | değişti | ADR-085 |
| 050 | Güvenilirlik ve gözlem: boş cevap koruması, yedek model, içeriksiz koşu izi | geçerli |  |
| 051 | REST API bağlantısı: OpenAPI ya da elle uç, iç köprü (api-bridge) üzerinden MCP | geçerli |  |
| 052 | Dört göz: değişiklik istekleri | geçerli |  |
| 053 | Sandbox: kurumun izin listesiyle ağ, kalıcı çalışma alanı | değişti | ADR-065 / ADR-081 |
| 054 | Alt asistan: onaylı yazma, derinlik 2, paralel | değişti | ADR-059 / ADR-087 |
| 055 | Mimari anayasa: modüler monolit, çerçeve önce, bağımsız denetmen | geçerli | eki 1: süreç → ADR-105 |
| 056 | İş kuyruğu ve dayanıklı iş akışı: DBOS Transact (H17, 2026-10-13) | değişti | ADR-059 |
| 057 | inference modülü; dış (frontier) modeller mekanizmayla kapalı (H18, 2026-10-14) | geçerli |  |
| 058 | evaluation modülü; ölçüm Langfuse deneyi; evals/ iki katman (H19, 2026-10-14) | değişti | ADR-059 |
| 059 | harness çerçevenin üzerinde; tek koşu tablosu, DBOS'ta dayanıklı koşu, Agent Protocol (H20, 2026-10-14) | geçerli |  |
| 060 | Modül sözleşmeleri, olaylarla silme, harness koşu sözleşmesi (HS, 2026-10-13) | geçerli |  |
| 061 | knowledge modülü; `VectorIndex` portu; genel RAG API'si rag-service'te (M2, 2026-10-15) | geçerli |  |
| 062 | Ajan pazaryeri kapalı altyapı olarak; mühürlü paket, `agent:` kaynağı, kurumun değerleri (MP, 2026-10-14) | geçerli |  |
| 063 | Agent Protocol: asistan uçları ve thread kaydı; kalanı LangGraph yöntemiyle H20'de (AP, 2026-10-13) | geçerli |  |
| 064 | Checkpointer: resmî `langgraph-checkpoint-postgres`, kiracı ayrımı üstünde (H20 ön adımı, 2026-10-13) | geçerli |  |
| 065 | Sandbox Kubernetes'te: k3s + agent-sandbox tam kullanım, kümede kendi çıkış vekilimiz (M1, 2026-10-15) | geçerli |  |
| 066 | connections modülü; api-bridge'de resmî MCP sunucusu; takım izni DBOS'ta (M3, 2026-10-15) | geçerli |  |
| 067 | studio modülü; sözleşme paketi; asistan servisi üçe bölündü (M4, 2026-10-15) | geçerli |  |
| 068 | conversations modülü; saklanan metnin maskelenmesi port arkasında (M5, 2026-10-15) | değişti | ADR-104 |
| 069 | Bileşim: apps/portal_api ve apps/ops_api; platform modülü; tek UoW kalktı; dnspython (M6, 2026-10-15) | geçerli |  |
| 070 | Anayasa uyumu: harness modülde, bütün süreçler bileşimde (M7, 2026-10-15) | geçerli |  |
| 071 | Asistana grup erişimi (AY, 2026-10-18) | geçerli |  |
| 072 | Bağlı sistemlerde kullanıcı başına kimlik (KK; karar 2026-10-19) | geçerli | KK4 (OBO) yapılmadı |
| 073 | Otonom görevler, salt okunur (OT O1, 2026-10-19) | geçerli |  |
| 074 | Asistan arşivi: silme yerine pasife alma (AR, 2026-10-19) | geçerli |  |
| 075 | Otonom görevler, kademe 3: kurala uyan yazma onaysız (OT O3, 2026-10-19) | değişti | ADR-082 |
| 076 | Otonom görevler, kademe 4: tam otonomi (OT O4, 2026-10-19) | değişti | ADR-082 / ADR-086 |
| 077 | Süreç boşlukları: otomatik kapı denetimi, acil durum, anayasa değişikliğinin yürürlüğü (TB5.5, 2026-10-24) | süreç → ADR-105 | ADR-105 |
| 078 | Tarayıcı ajanı: Playwright MCP sandbox pod'unda (TA, 2026-10-25) | geçerli |  |
| 079 | Güvenlik tarama araçları (GT, 2026-10-25) | değişti | gecelik tarama |
| 080 | Şablon kataloğu: operatörden kurumlara dağıtım (SK, 2026-10-28) | geçerli |  |
| 081 | Sandbox internet erişiminde kurumun seçtiği kip (IE, 2026-10-28) | geçerli |  |
| 082 | Görev koşusu kendi thread'inde, plan her kanalda, bağlam özeti (AM2, 2026-10-29) | geçerli |  |
| 083 | Alt görev: orkestratör ve skill kapsamlı alt ajan (AM3, 2026-10-30) | geçerli |  |
| 084 | Kullanıcı ve asistan belleği: Store anlamsal dizini (AM5, 2026-11-01) | geçerli | GY eki: genel sohbette kullanıcı başına |
| 085 | Asistan işlemine dört göz: kurum kuralı "İkinci kişi onaylar" (KK-B, 2026-11-03) | geçerli |  |
| 086 | Görev yalnızca tetikler; ajan çalıştırıcısı tek kurulum (2026-11-04) | geçerli |  |
| 087 | Kurum kapısında sıra; kapasite planı (2026-11-04) | geçerli |  |
| 088 | Ses hizmetleri: Whisper + VoxCPM2, voice modülü ve voice-service (SES, 2026-11-07) | değişti | ADR-089 ek 4 |
| 089 | Ses ajanı: Pipecat oturumu, harness beyin, DPDFNet gürültü bastırma (SES S6, 2026-11-09) | geçerli |  |
| 090 | Karşılama sayfası hareketi: Motion (Framer Motion), yalnızca landing (2026-11-10) | geçerli |  |
| 091 | Sır kasası: OpenBao; static seal ile otomatik kilit açma; LiteLLM ana anahtarı iç servise (2026-11-16) | geçerli | `make bao-export` hiç eklenmedi |
| 092 | Kurum belirteci ve yetkinin kaynağı Keycloak; kurum başına realm (2026-11-17) | geçerli |  |
| 093 | Dönüşüm dönemi kapandı: denetmen kapıları yeniden zorunlu, kayıt CI'da denetlenir; anayasa belge düzeltmeleri (DZ1, 2026-11-22) | süreç → ADR-105 | ADR-105 |
| 094 | Taban listeli kod standardı ve koruma kuralları; tür denetleyicisi pyright (DZ2, 2026-11-22) | geçerli | süreç ekleri → ADR-105 |
| 095 | Hata kodu kuralı: 502 / 503 / 504, değişiklik notu, dış API duyurusu boşluğu (DZ4, 2026-11-23) | geçerli |  |
| 096 | İş akışı örnekleri (DBOSConfiguredInstance) ve boşaltarak dağıtım (DZ4, 2026-11-23) | geçerli |  |
| 097 | Modül iç düzeni: `repositories/` yok, depolar `adapters/pg_*`; logger adı `hisar.<alan>` (DZ4, 2026-11-23) | geçerli |  |
| 098 | Mühendislik ekibi yapısı: 14 ajan, önyüklemeli ortak skill'ler (AS, 2026-11-23) | süreç → ADR-105 | ADR-105 |
| 099 | Dış HTTP API değişiklik kuralı: duyuru, istekte bir sürüm eşanlamlı, yanıtta hemen (SON, 2026-11-25) | geçerli |  |
| 100 | Görüşme sonucu şeması: seçimli, yayın sürümünde tanım, voice'ta JSONB, içeriksiz webhook ve okuma API'si (GS, 2026-11-27) | geçerli |  |
| 101 | Etki haritası, önce kendi kodumuz, davranışsız taşıma (ET, 2026-11-30) | süreç → ADR-105 | ADR-105 |
| 102 | Süreç sadeleştirme: tek sayfa plan, uygulama kararı, teslim notlu UYGUN, etki haritası eşiği (SS, 2026-12-04) | süreç → ADR-105 | ADR-105 |
| 103 | CI kapsamı: parçalı tam takım, belge PR'ında belge testleri (CIH, 2026-12-04) | süreç → ADR-105 | ADR-105 |
| 104 | Koruma Servisi: guard modülü, Generic Guardrail API, profil + taban, LLM yargıç (KS, 2026-12-09) | geçerli |  |
| 105 | Tek akış: tek plan, tek tasarım turu, tek kontrol; ajan hook'ları (HG, 2026-12-14) | geçerli |  |
| 106 | Telefon: Asterisk santrali, chan_websocket ile voice-agent (TEL, 2026-12-15) | geçerli |  |
| 107 | Asistanın web araması: platform anahtarlı Brave Search (WA, 2026-12-16) | geçerli |  |
| 108 | Sunum motoru: `docgen` modülü ve `docgen-service` (SM, 2026-12-18) | geçerli | GY eki: kurum sunum anahtarı |
| 109 | Planla-yürüt: canlı plan, sıralı alt görev yürütmesi (PY A0.1, 2026-12-18) | geçerli |  |
| 110 | Kişisel proje alanı: proje = kalıcı talimat + sohbetler (KPA A4, 2026-12-20) | geçerli | Ek 1 (PPY): paylaşım, hazır prompt'lar |

- **Eski adlar (EN planı, `505bebb2`):** `genel-asistan` → `general-assistant`, `skill_oku` → `read_skill`,
  `arac_ara` → `search_tools`, `asistana_sor` → `ask_assistant`, `hatirla` → `remember`, `tl_onayi.py` →
  `tl_approval.py`, `denetmen.md` → `auditor.md`. Eski ADR metinleri eski adı taşır.
- **Ölü yollar:** `hisar_core/sandbox_net.py` (ADR-053; kural sandbox sözleşmesinde), `.github/scripts/tl_onayi.py`
  (ADR-077; bugün `tl_approval.py`), `make bao-export` (ADR-091; hiç eklenmedi).
- **Başka ADR'nin bölümündeki ekler:** ADR-028 eki (H15) ve ADR-005 eki (H16) ADR-055 bölümünün içindedir
  (tarihçe; taşınmaz).
- **Atıl kısımlar:** ADR-015 eki (`hisar-admin`'e `manage-users`) ve ADR-013'teki `hisar-admin` riski (istemci
  kaldırıldı, ADR-092).
- ADR-072: KK4 (OBO, belirteç değişimi) yapılmadı. ADR-091: geri dönüş komutu `make bao-export` hiç eklenmedi.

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

> **Geçersiz kılındı → ADR-013.** Tetikleyici (ikinci kiracı üretimde) Aşama 1.9'da
> zaten oluşuyor; parola sistemi yazmak atılacak iş olurdu.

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

**Langfuse kendi Redis örneğinde** (`redis-langfuse`): platform Redis'indeki
oturumlara erişemesin diye (security Z6).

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

> **Değişti → ADR-040** (yazma araçları onaylı yazmayla açıldı; salt okunur kısıt kalktı).

**Karar.** Faz 2 ve Faz 3'ün başında ajanlar yalnızca okur.

**Gerekçe.** Yazma yetkisi olunca onay motoru, geri alma semantiği ve etki alanı
sınırları gerekir — bunlar platform eforunun en büyük kalemi. Salt okunur başlamak
kanıt üretmenin en hızlı yolu ve risk profili tamamen farklı.

**İlerleme.** Salt okunur → taslak → onaylı uygulama → sınırlı otonomi.
Her müşteri için ayrı ayrı, kanıt biriktikten sonra.

---

## ADR-008 — Open WebUI: tek demo instance, müşteriye özel talep üzerine

> **Güncelleme 2026-10-06 — kurulmayacak.** Open WebUI ne demo ne müşteriye özel olarak kurulur. Sohbet portalın
> kendisinde: "Asistana sor", playground, müşteri uygulamasına gömülen pencere (ADR-020); müşteri kodu OpenAI uyumlu
> `api.` ucunu kullanır. Compose servisi, `demo` profili, `owui_demo` veritabanı ve rolü kaldırıldı. Aşağıdaki metin
> tarihsel kayıttır.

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

> **Değişti → ADR-091** (süreçler `hisar_svc_*` kullanıcısıyla bağlanır; `hisar_app` girişsiz şablon).

**Sorun.** Postgres'te tablo sahibi ve superuser rolleri RLS politikalarını
varsayılan olarak **atlar**. Uygulama tabloların sahibi rolle bağlanırsa
politikalar hiç uygulanmaz — testler geçer, sızıntı sessizce mümkün olur.
`SET LOCAL app.tenant_id` yazmak tek başına yetmez.

**Karar.** Üç rol:

| Rol | Yetki | Kullanım |
|---|---|---|
| `hisar_owner` | Tablo sahibi, DDL | Yalnızca Alembic göçleri |
| `hisar_app` | DML, `NOBYPASSRLS`, sahip DEĞİL | Uygulama bağlantısı |
| `hisar_ro` | SELECT | Raporlama, hata ayıklama — **tüm kiracı verisini okuyabilir** (`app.tenant_id`'yi ayarlar); sırrı yalnızca kişisel hata ayıklamada, hiçbir servis kullanmaz |
| `hisar_ops` | SELECT yalnızca `tenant_directory` | Operatör aracı (security 2. tur Ö3) |

Her kiracı tablosunda ayrıca:
```sql
ALTER TABLE <tablo> FORCE ROW LEVEL SECURITY;
```
`FORCE` olmadan sahip rol politikayı atlamaya devam eder.

**Doğrulama.** CI'da bir test: `hisar_app` ile bağlan, `app.tenant_id`
ayarlamadan `SELECT` çalıştır, sıfır satır dönmeli. Dönerse RLS kurulu değildir.

**Ek (DKD, 2026-12-28, TL).** `hisar_ro` artık bütün kiracı verisini okuyamaz; yukarıdaki tablonun "tüm kiracı verisini
okuyabilir" ifadesi geçerli değildir. Göç 0136 içerik taşıyan on tabloyu ve `conversations`'ın `title` / `metadata`
sütunlarını kapatır. `infra/postgres/init/00-roles.sh`'teki varsayılan `SELECT` yetkisini de kaldırır: betik yalnız boş
kurulumda koşar, sonuç 0136 ile aynı olur. Bundan sonra oluşturulan tablo bu role kapalı doğar; açmak göçte açık `GRANT` ve
gerekçe ister. Okunabilen tablo ve sütunların tam listesi testte sabittir. Kişisel veri, şifreli bağlantı sırrı
ve bazı kurum metinleri taşıyan eski sütunlar hâlâ açıktır ve ayrı işte ele alınır (`docs/denetim/2026-12-28-dkd.md` §6).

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

> **Değişti → ADR-040** (salt okunur araç kısıtı onaylı yazmayla kalktı).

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

---

## ADR-013 — Kimlik: Keycloak, Aşama 1.1'den itibaren

> **Değişti → ADR-092** (tek realm yerine kurum başına realm; Organization ve `hisar-admin` riski atıl).

ADR-004'ü geçersiz kılar.

**Sorun.** ADR-004 Keycloak'ı "ikinci kiracı üretime girince" erteliyordu, ama yol
haritası 1.9'da üç pilot kiracıyı üretime alıyor — tetikleyici Aşama 1 içinde
oluşuyor. Arada yazılacak parola/oturum sistemi atılacak iş olurdu. Ayrıca RLS'li
`users` tablosunda kiracısı henüz bilinmeyen kullanıcıyı e-postayla bulmak,
kiracılar arası okuma yapan bir istisna gerektirirdi.

**Karar.**
1. Portal girişi ilk günden OIDC (authorization code + PKCE) ile Keycloak üzerinden.
   **Kendi parola sistemimiz hiçbir aşamada yazılmaz.**
2. *(Kiracı çözümü ADR-015 ile değişti: `users` / `tenant_members`.)*
   Tek realm (`hisar`); **kiracı = Keycloak Organization**. Token'daki
   `organization` talebi kısa adları taşır; kısa ad = kiracı `slug`'ı (ikisi de
   değişmez). `tenants.idp_org_id` yönetim API'si için saklanır.
3. Kiracıya özel SSO (AD, Entra ID) organizasyona bağlı IdP olarak eklenir.
4. portal-api token'ı doğrular, `org` → `tenant_id` çözer ve kendi HttpOnly oturum
   çerezini verir. Tarayıcıya token saklatılmaz.
5. `users` satırı ilk girişte oluşur (`idp_subject` = token `sub`). Rol ve
   grupların doğruluk kaynağı `users` tablosudur (ADR-014 notu).
6. Kiracı çözümü (`idp_org_id` → `tenant_id`) tek amaçlı bir `SECURITY DEFINER`
   fonksiyonla yapılır; yalnızca id döner.
7. Keycloak konteyneri 1.1'de, onu kullanan ilk işle (portal girişi) birlikte
   compose'a eklenir. Şema 0.2'den itibaren buna göre kuruludur.

API anahtarları (LiteLLM `sk-...`) bu kararın dışında; makine erişimi ADR-003/009.

**Bilinen risk — servis hesabı yetkisi.** `hisar-admin` servis hesabı
organizasyon yönetimi için `manage-realm` taşır: Keycloak 26.4'te Organizations
yönetim API'si daha dar bir rol sunmuyor (ölçüldü: rol kaldırılınca 403).
Telafi edici kontroller (security Z11): yalnızca `manage-realm` (kullanıcı rolleri
ölçülüp kaldırıldı), sır yalnızca operatör aracında (ADR-015; web süreci
`hisar-users` kullanır), Keycloak yönetim olayları kayıtta, `/admin` dışarı kapalı,
dönüşüm takvimi (docs/08). Keycloak daha dar rol sunduğunda daraltılır.

Not (security 2. tur Y9): ADR-015 organizasyon talebiyle üyelik verilmesini
kapattı, ama `manage-realm` sızarsa "e-postaya güven + ilk girişte otomatik
bağla" ayarlı bir kimlik sağlayıcı (IdP) eklenerek herhangi bir hesap — kiracı
sahipleri dahil — ele geçirilebilir. IdP oluşturma/değiştirme alarm kapsamındadır.

**Reddedilenler.**
- **Kendi parola sistemi, sonra geçiş** — atılacak iş; parola sıfırlama, MFA,
  kilitleme gibi güvenlik yükünü üstlenmek demek.
- **Kiracı başına realm** — yönetim yükü (her realm ayrı client, ayrı tema, ayrı
  yükseltme). 3–10 kiracıda Organizations yeterli.
- **Zitadel / Authentik** — yetenekli ama kurumsal müşteri tarafında Keycloak
  bilinirliği ve AD/LDAP federasyonu olgunluğu daha yüksek.

**Geri dönüş koşulu.** 50+ kiracı, VEYA bir müşteri realm düzeyinde ayrı politika
(ayrı parola/oturum kuralı, ayrı tema) talep ederse kiracı başına realm
değerlendirilir. Eşleme `tenants.idp_org_id` üzerinden olduğu için geçiş şemayı
değiştirmez.

---

## ADR-014 — Kendi kendine kayıt + operatör onayı

> **Değişti → ADR-092** (kurum açılışı kurum realm'iyle; Keycloak organizasyonu yok).

**Sorun.** Kiracı oluşturma yolu tanımlı değildi. Pilot dönemde aktif kiracı
sınırı 3 ve hepsi tek GPU'yu paylaşıyor; kimin gireceği kontrolsüz olamaz. Öte
yandan müşterinin kendi başvurusunu yapabilmesi satış sürecini kısaltır.

**Karar.**
1. Müşteri Keycloak kayıt sayfasında hesap açar; **e-posta doğrulaması zorunlu**.
2. Kurumu olmayan doğrulanmış kullanıcı portalda başvuru yapar (`POST /signup`):
   kiracı `pending_approval` durumunda açılır, başvuran `owner` olarak kaydedilir.
3. Operatör `make tenant-approve` ile onaylar. Kiracı oluşturma süreci (saga-lite,
   ANAYASA §5) çalışır: `provisioning` → Keycloak organizasyonu + üyelik → LiteLLM
   takımı → `active`. Her adım "ara, yoksa oluştur"; yarıda kalan `make
   tenant-resume` ile tamamlanır.
4. `active_tenants` sınırı onay anında uygulanır; doluysa onay reddedilir,
   başvuru bekler.
5. Kötüye kullanım: IP başına `signup_per_hour_per_ip`, kullanıcı başına tek
   bekleyen başvuru, doğrulanmamış e-postayla başvuru yok.
6. **Kiracılar arası dizin.** Kiracı RLS altında olduğu için "bu organizasyon
   hangi kiracı", "bu kullanıcının bekleyen başvurusu var mı", "kaç aktif kiracı
   var" sorularına uygulama rolü cevap veremez. `tenant_directory` tablosu
   `tenants` üzerindeki tetikleyiciyle beslenen bir izdüşümdür; RLS'siz ama
   `hisar_app` doğrudan okuyamaz. Uygulama yalnızca tek amaçlı `SECURITY DEFINER`
   fonksiyonlarla tek değer sorar. (ADR-013 madde 6'daki fonksiyonun tenants
   üzerinde çalışamamasının sebebi: `FORCE` sahibi de RLS'e tabi kılar.)
7. **Süreç güvenliği.** Onaylar tek bir Postgres danışma kilidiyle (advisory
   lock) sıralanır: aynı anda iki onay `active_tenants`'ı aşamaz, aynı kaynağı
   iki kez yaratamaz. LiteLLM takım adını benzersiz tutmaz (ölçüldü), bu yüzden
   takım `metadata.tenant_id` ile aranır; Keycloak organizasyonu kısa adla.
8. Onaylanan başvurana portal-api SMTP ile bildirim gönderir (Keycloak keyfi
   e-posta göndermez).
9. Yerel geliştirmede e-posta **Mailpit**'e düşer (`dev` profili, yalnızca
   yerel). Üretimde kurumun SMTP sunucusu; akış aynı.

**Reddedilenler.**
- **Tam otomatik kayıt** — kapasite ve müşteri seçimi kontrolü kaybolur.
- **Yalnızca operatör oluşturur** — müşteri beklemede kalır, satış süreci uzar.
- **Kiracılar arası okumada `BYPASSRLS` rolü** — tek hatalı sorgu tüm kiracıları
  açar; dizin + dar fonksiyon, sızabilecek veriyi id/slug/durumla sınırlar.

**Askıya alma (security Z8, 1.1.5'te kapandı).** Ölçüm: `team/block` ~45 sn
sonra etkili (anahtar önbelleği), `key/block` **anında** (LiteLLM o anahtarın
önbelleğini geçersiz kılar). Bu yüzden askıya alma: kiracı `suspended` +
takımın **her anahtarı** `key/block` + `team/block` (kalıcı katman) + denetim
kaydı; geri alma tersini yapar. LiteLLM'e özel kod (pre-call hook) gerekmez.
agent-service ayrıca kiracı durumunu her istekte kontrol eder. Askıdayken portal
yeni anahtar üretmez (`tenant_not_active`).

**Geri dönüş koşulu.** Kapasite kısıtı kalktığında (ikinci GPU, `active_tenants`
≥ 20) ve 10+ başvuru sorunsuz onaylandığında, kurumsal alan adı + otomatik onay
değerlendirilir.

### ADR-013 notu (gruplar)

Keycloak gruplar realm genelinde olduğundan kiracı başına grup yönetimi orada
karmaşıklaşır. **Rol ve grupların doğruluk kaynağı `users` tablosudur**; portal
"grup ata" ekranı buraya yazar. Kurumsal IdP'den grup eşlemesi, SSO isteyen ilk
müşteriyle birlikte gelir.

---

## ADR-015 — Kiracı üyeliğinin doğruluk kaynağı: `users` tablosu

> **Değişti → ADR-092** (rol ve grup kurum realm'inde; `tenant_members` izdüşüm; ek atıl).

ADR-013'ün 2. maddesindeki kiracı çözümünü ve 5. maddesindeki "ilk girişte
satır oluşur" kuralını değiştirir.

**Sorun.** Davet akışı (1.1.4) kullanıcıyı Keycloak organizasyonuna eklemek
zorundaydı. Bu işlem `manage-realm` gerektiriyor (ölçüldü: yalnızca
`manage-users` taşıyan istemci organizasyon üyeliği ekleyemiyor, 403). Bu yetki
web sürecine girerse security Z11 açık kalır: sır sızarsa paylaşılan
`organization` kapsamına sabit değerli bir mapper eklenir, kayıt herkese açık
olduğu için yeni açılan her hesap istenen kiracıya üye olur.

**Karar.**
1. **Üyelik = `users` satırı.** Rol ve gruplar zaten oradaydı (ADR-014 notu);
   üyelik de oraya taşınır.
2. Girişte kiracı, token'daki `organization` talebinden değil, `tenant_members`
   izdüşümünden bulunur (`tenant_for_subject(sub)`; ADR-014'teki dizin kalıbı).
   Yalnızca onaylanmış kiracılar (`active`, `provisioning`, `suspended`) döner;
   başvurular `signup_for_subject` ile görünür.
3. **İlk girişte otomatik üye oluşturma yok.** Üyelik yalnızca başvuru (owner)
   veya davetle oluşur. Organizasyon talebi tek başına kimseyi kiracıya sokmaz.
4. Bir Keycloak kullanıcısı aynı anda tek kiracıdadır (`tenant_members`
   birincil anahtarı `idp_subject`). Başka kiracıdaki kişiyi davet etmek
   `user_in_other_tenant` döner.
5. Web süreci (portal-api) Keycloak'ta yalnızca **`hisar-users`** istemcisini
   kullanır: `manage-users`, `view-users`, `query-users`. `hisar-admin`
   (`manage-realm`) yalnızca operatör aracında kalır.
6. Keycloak organizasyonu kalır: onayda kurulur, owner üye yapılır. Amacı
   kurumsal SSO (organizasyona bağlı IdP) — üyeliği belirlemez.
7. Reddedilen başvuruda başvuranın `users` satırı silinir; yeniden başvurabilir.

**Bilinen risk.** `manage-users` da güçlüdür: realm'deki her kullanıcının
parolasını sıfırlayabilir; web süreci ele geçerse her kiracının sahibi ele geçer.
Risk sınıfı değişmez: aynı süreç zaten LiteLLM master key'i taşır. Daraltma
(Keycloak ince taneli yönetim izinleri, FGAP v2) **1.9'a** taşındı (security
2. tur Y3). O zamana kadar telafi edici kontroller:
- Keycloak yönetim olayları açık (Z11).
- 1.9 alarm kapsamında `hisar-users`'ın davet akışı **dışındaki** her işlemi:
  `reset-password`, `credentials`, `role-mapping`, kullanıcı silme (davet akışı
  yalnızca kullanıcı oluşturur, doğrulanmamış hesabın kimlik bilgilerini siler,
  oturum kapatır ve e-posta gönderir — security Y1).
- Bkz. docs/08 › Keycloak yönetim olayları ve alarm.

**FGAP v2 denendi (2026-10-06, Keycloak 26.4.7) — daraltılamıyor.** Realm'de ince taneli izinler açılıp servis
hesabına yalnızca Users `view` + `manage` verildi, `manage-users` rolü kaldırıldı: kullanıcı OLUŞTURMA 403 (FGAP v2
oluşturmayı yetkilendirmez, realm rolü ister); rol geri verilince FGAP hiç danışılmaz (rol her şeyi verir). Yani
"oluştur ama parola sıfırlama / impersonation yapma" bu sürümde ifade edilemez; deneme geri alındı, davet testleri
geçti. Kabul edilen risk, telafi: operatörler ayrı realm'de (ADR-029, rol atanacak operatör yok), parola sıfırlama
ve impersonation anında kritik alarm, servis hesabıyla kullanıcı güncelleme patlaması alarmı (`KeycloakUserUpdateBurst`).
Keycloak kullanıcı oluşturmayı FGAP'a açarsa yeniden ele alınır.

**Reddedilenler.**
- **Davet için web sürecine `manage-realm`** — Z11.
- **Davetleri operatör aracından geçirmek** — her kullanıcı ekleme operatör
  işi olur; ölçeklenmez.

**Geri dönüş koşulu.** Bir müşteri kurumsal IdP ile SSO istediğinde: o kiracı
için, organizasyona bağlı IdP'den gelen kullanıcıların ilk girişte üye
yapılması kiracı bazında açık bir ayarla (varsayılan kapalı) değerlendirilir.


**Ek — `hisar-admin`'e `manage-users` (GT K1, TL 2026-10-25).** Keycloak 26.7'den beri organizasyona üye eklemek
kullanıcı üzerinde yönetim yetkisi de istiyor (yalnızca `manage-realm` ile 403, yerelde ölçüldü). Kurum açma sagası
(`ensure_member`) operatörün hesabıyla sürdüğü için rol `hisar-admin`'e verildi (realm dosyası + `make kc-portal`).
`hisar-admin` yalnızca operatör süreçlerinde (ops-api, CLI); portalın web süreci hâlâ yalnızca `hisar-users`'ı taşır.
Reddedilen: üyeliği `hisar-users`'a yaptırmak (ops-api'ye portalın hesabı da girerdi, ayrım bulanıklaşırdı).

---

## ADR-016 — Gözlemlenebilirlik: Prometheus + Loki + Grafana, kendi sunucumuzda

> **Değişti → ADR-029** (Grafana girişi `hisar-ops` realm'inde).

**Sorun.** Loglar on konteynerin `docker logs` çıktısına dağılmış; uygulama logu
yapılandırılmamış, satırlarda `request_id`/kiracı yok — müşteri "şu istek kimliğinde
hata aldım" dediğinde izi sürülemiyor. Metrik toplanmıyor; GPU darboğazı (kuyruk,
KV cache, sıcaklık) ya da servis hatası için alarm yok. docs/08 neyin izleneceğini
yazıyor ama araçlar 1.9'a bırakılmıştı; log toplama hiç kararlaştırılmamıştı.

**Karar.**
1. **Her şey kendi sunucumuzda.** Prometheus (metrik), Loki (log), Alloy (toplayıcı),
   Alertmanager (alarm yönlendirme), Grafana (görüntü). Grafana Cloud, Datadog,
   New Relic, Sentry SaaS ve benzeri **ASLA** — loglarda kiracı kimliği, IP ve hata
   ayrıntısı var; veri binadan çıkmaz (ADR-005 ile aynı ilke).
2. **Üç sinyal, üç yer.** Metrik → Prometheus, log → Loki, yapay zekâ izi (istek,
   token, gecikme; içerik kapalı) → Langfuse (ADR-005, değişmez). Grafana metrik ve
   logu tek ekranda birleştirir.
3. **Toplama.** Uygulamalar yalnızca **stdout'a JSON satır** yazar; konteyner içinde
   log dosyası yok. Alloy Docker konteynerlerinin çıktısını okur; konteyner dışı
   kaynaklar (yerelde Ollama) salt okunur dosya bağlamasıyla.
4. **Log içeriği.** Her satır: `ts`, `level`, `service`, `event`, `request_id`,
   bilindiğinde `tenant_id`. **Asla:** istek/yanıt gövdesi, prompt/yanıt, araç çıktısı
   (ANAYASA §7.7), API anahtarı, token, parola, çerez, `Authorization` başlığı. Kişi e-postası
   yerine kimlik (`subject`/`user_id`) — istisna: Keycloak olay logları `username`
   (e-posta) taşır; giriş saldırısı incelemesi bunu gerektirir, saklama ve erişim
   kuralı (md. 6) bu yüzden var. İki savunma hattı: `hisar_core` maskeleme
   filtresi + Alloy'da ikinci maskeleme (`sk-…`, `Bearer …`).
5. **Loki etiketleri düşük kardinaliteli:** `service`, `level`, `env`. `tenant_id`
   ve `request_id` etiket değil, satır içi alan (sorguda süzülür).
6. **Saklama.** Log ve metrik 30 gün (yerelde 7). Kalıcı kayıt `audit_log`'dur
   (Postgres); log onun yerine geçmez. Loglar kişisel veri içerebilir (IP, kimlik):
   KVKK kapsamında, erişim yalnızca platform operatörü.
7. **Erişim.** Grafana girişi Keycloak OIDC ile (ADR-013): `hisar-grafana` istemcisi,
   yalnızca realm rolü `platform-operator` girer (rol eşlemesi katı; müşteri
   kullanıcıları aynı realm'de olsa da giremez). Rol `Editor` (panolar + Explore; servis hesabı
   belirteci üretemez). Yerel giriş formu ve basic auth kapalı (3. tur Y1); `.env`'deki yönetici
   API ile de kullanılamaz, acil durumda `grafana cli admin reset-admin-password`. Portlar yerelde
   127.0.0.1'e bağlı; sunucuda ters proxy arkasında, operatör alt alan adı.
8. **Alarmlar kod olarak.** Kurallar `infra/observability/` altında dosya: Prometheus
   kuralları (metrik) + Loki ruler (log) → Alertmanager → e-posta (yerelde Mailpit,
   sunucuda kurum SMTP'si; Slack/Teams aynı yere eklenir). **Her metrik kuralının
   `promtool` birim testi var** (`make alarm-test`); Loki kuralları promtool ile test
   edilemez, canlı tetiklenir (`make alarm-fire`). Eşikler docs/08 tablosundan, kod
   sabiti değil (ANAYASA §7.10).
9. **GPU sunucusu.** vLLM `/metrics` + NVIDIA `dcgm-exporter` (GPU kullanım, bellek,
   sıcaklık) + node-exporter; o makinedeki Alloy logları sanal sunucudaki Loki'ye
   iter, Prometheus özel ağdan kazır. `compose.gpu.yml`'de; yerelde kapalı, kurallar
   sentetik veriyle test edilir. (Düzeltme: GPU metriği node-exporter'dan gelmez.)

**Reddedilenler.**
- **ELK / OpenSearch** — tam metin arama güçlü, ama 2 GB+ bellek; bu ölçekte fazla.
- **Promtail** — desteği bitti; yerine Alloy.
- **Yalnızca Grafana'nın kendi alarmları** — arayüzden tıklanan kural kod incelemesine
  ve `promtool` testine girmez.
- **VictoriaMetrics / VictoriaLogs** — daha hafif, ama ekosistem küçük. Geri dönüş
  koşuluna bakın.

**Bilinen risk (3. tur Y5 ile düzeltildi).** Alloy fiilen kök yetkisindedir: soketi `:ro`
bağlamak Docker API'sini kısıtlamaz (konteyner oluşturma/exec mümkün); `/var/lib/docker`
bağlaması her konteynerin `config.v2.json`'ındaki ortam değişkenlerini (sırları) okutur;
containerd soketi ikinci bir kontrol düzlemidir; Alloy root çalışır. Arayüzü yerelde
127.0.0.1:12345.

**Düzeltme (2026-10-06).** Sokete yalnızca `docker-api` vekili dokunur: projede zaten kullanılan
`nginx-unprivileged` imajı, kök değil (soket grubuyla, `DOCKER_GID`), `cap_drop: ALL`, salt okunur, yalnızca dahili
`dockerapi` ağında. Yalnızca GET ve izinli uçlar (`containers/json`, inceleme, `logs`, `networks`, `_ping`,
`version`, `info`); konteyner listesi ve inceleme njs ile **beyaz listeye** indirilir (`Env`, `Cmd`, `Args`,
`Command`, `Mounts` gitmez — redis ACL parolaları komut satırındaydı). `/var/lib/docker` ve containerd soketi
kaldırıldı; cAdvisor ham cgroup kipinde (`/sys` salt okuma) çalışır, konteyner kimliği `container_id`'ye alınır,
ad vekilin `docker_container_info` serisinden (yalnızca bu compose projesi) kurallarda `group_left` ile eşlenir.
Alloy `473:473`, `cap_drop: ALL`, salt okunur. Ayrı cAdvisor konteyneri gerekmedi (yeni imaj yok). Var olan
kurulumda `alloydata` birimi bir kez silinir (eski dosyalar root'a ait; içinde yalnızca okuma konumları var).

**Geri dönüş koşulu.** Loki + Prometheus sunucuda 2 GB belleği veya log hacmi günde
20 GB'ı aşarsa VictoriaLogs/VictoriaMetrics değerlendirilir (Grafana ve Alertmanager
kalır).

---

## ADR-017 — Doküman ayrıştırma: hafif kütüphaneler + kayıt defteri, OCR sonra

**Sorun.** docs/06 Docling/Unstructured diyor; ikisi de ağır (torch/transformers,
imaj +2–3 GB, CPU'da sayfa başına saniyeler, model ağırlıklarını ilk açılışta internetten
indirir — veri binadan çıkmasa da bağımlılık dışarıya bağlanır). Pilot ölçeğinde ve tek
eşzamanlı indeksleme işiyle (docs/11) bu maliyetin karşılığı henüz ölçülmedi.

**Karar.**
1. **Kayıt defteri (Strategy, ANAYASA §5):** `tür → ayrıştırıcı`. Her ayrıştırıcı aynı çıktıyı
   üretir: blok listesi (`başlık(seviye) | paragraf | tablo`, sayfa numarasıyla).
2. Başlangıç seti: **pdfplumber** (PDF metin + tablo), **python-docx** (DOCX; başlık stilleri
   → hiyerarşi), **openpyxl** (XLSX; sayfa = başlık, satırlar tablo), **python-pptx** (PPTX;
   slayt başlığı = başlık), HTML/MD/TXT standart kütüphaneyle.
3. **Tür tespiti** uzantı + içerik imzası (PDF `%PDF`, OOXML zip içi `[Content_Types].xml`
   ve kök klasör); tarayıcının MIME türüne güvenilmez.
4. **Taranmış PDF:** metin katmanı yoksa doküman `failed`, sebep `scanned_pdf` — kullanıcı
   neden olduğunu görür (docs/10). OCR (Tesseract, `tur`) ayrı adım.
5. **Token tahmini:** tokenizer dosyası indirmek dışarı bağlantı gerektirdiği için parça
   boyutu Türkçe için kalibre edilmiş karakter tahminiyle (≈ 3,5 karakter/token) hesaplanır;
   bge-m3'ün 8192 token penceresi 800 token hedefinin çok üstünde, kesilme riski yok.

**Reddedilenler.** Docling ve Unstructured şimdilik (yukarıdaki maliyet). Kendi PDF
ayrıştırıcısı yazmak.

**Geri dönüş koşulu.** 1.4'teki değerlendirme setinde Recall@8 tablo ağırlıklı
dokümanlarda hedefin altında kalırsa Docling kayıt defterine **yeni bir kayıt** olarak
eklenir (ör. yalnızca PDF için); çağıran kod değişmez. Taranmış doküman talebi gelince OCR.

**Ek (2026-10-05) — uzun dokümanlar.** Ağır ayrıştırıcıya geçmeden, ortak yapı çıkarıcı
(`parsers/structure.py`) ve PDF düzen ipuçlarıyla (girinti, üst/alt bilgi, dipnot) uzun mevzuat/sözleşme
PDF'i doğru bölünüyor (docs/06 › Uzun doküman ölçümü). Türkçe cümle bölme kural tabanlı
(`domain/sentences.py`); Zemberek (JVM servisi ya da bakımsız Python portu) yalnızca cümle sınırı için
gereksiz bulundu — biçimbilim aramaya (Snowball "izin → iz" sorunu) fayda sağlarsa ayrı ADR'de ölçülür.
OCR ayrı karar: aday PaddleOCR-VL (Apache 2.0, ~0,9B, Türkçe dahil 109 dil, OmniDocBench v1.6'da en üst
sıralar; GPU sunucusunda vLLM ile), CPU yedeği PP-OCR / Tesseract `tur`. Kıyaslamalar ağırlıkla
Çince/İngilizce; karar Türkçe taranmış belge setinde ölçülerek verilir.

## ADR-018 — LiteLLM özellikleri bizim portalımız üzerinden sunulur

> **Değişti → ADR-104** (güvenlik filtreleri LiteLLM yerine Koruma Servisi'nde (guard)).

**Sorun.** LiteLLM (1.103) model geçidinin ötesine geçti: günlük kullanım analitiği, bütçe/limit,
güvenlik filtreleri (guardrails, policies), MCP geçidi, A2A ajan kaydı, prompt yönetimi, RAG/vektör
deposu, evals. Hangileri müşteriye, nasıl sunulacak?

**Karar.**
1. LiteLLM **çekirdek geçit** olarak kalır; müşteri LiteLLM arayüzünü görmez. Özellikler portal-api
   üzerinden, master key yalnızca sunucuda, her yanıt kiracının takımına (`team_id`) süzülerek açılır.
   LiteLLM yanıtı ham aktarılmaz (takım, iç model adı, başka kiracı sızmasın — security Ö9 ilkesi).
2. Portale alınanlar (sırayla, karar 2026-10-04):
   - **Kullanım analitiği:** `/team/daily/activity` (ücretsiz) + istek etiketleri (`assistant:<slug>`)
     → karşılama paneli ve Analitik ekranı. `/*/spend/report` ücretli lisans ister, kullanılmaz.
   - **Bütçe ve limitler:** takım `max_budget` / `tpm` / `rpm` (operatör belirler; security Y12),
     panelde kullanım göstergesi.
   - **Güvenlik filtreleri (KVKK):** kişisel veri maskeleme, yasaklı kelime; politikaları platform
     yönetir, kurum portalda açar/kapatır. Filtre motoru kendi sunucumuzda çalışmalı (dış servis yok).
   - **MCP bağlantıları:** müşterinin MCP sunucusu LiteLLM MCP geçidiyle, onay akışıyla (submissions /
     approve). Aşama 3.1'i hızlandırır; ön koşul: izleme/uygulama ağ ayrımı (3. tur Y4, SSRF) ve yazma
     araçlarında insan onayı (ANAYASA §7.8).
3. Alınmayanlar: prompt yönetimi (asistan talimatları zaten bizde — iki kaynak çakışır), RAG/vektör
   deposu ve evals (dış servislere bağlanır — veri binadan çıkar), web arama araçları (varsayılan kapalı),
   SSO/SCIM/denetim (Keycloak ve kendi denetim kaydımız). A2A ajan kaydı ileride asistanları dışa
   açmak için değerlendirilir; ajan çalışma zamanımızın yerine geçmez.

**Doğrulama (2026-10-04).** Çalışan sürümde ücretsiz uçlar denendi; LiteLLM araç kaydı yalnızca araç
adı/tanımını tutuyor, çağrı içeriği ve harcama kayıtlarında mesaj yok (ANAYASA §7.7 ile uyumlu).

## ADR-019 — KVKK koruma kuralları: LiteLLM içerik filtresi, kiracı takımına bağlı politika

**Sorun.** Kurumlar kişisel verinin (TCKN, IBAN, telefon…) modele ulaşmadan maskelenmesini ya da
isteğin engellenmesini istiyor; hazır KVKK kuralları + kendi kuralları. Filtre nerede çalışmalı, kurallar
nerede durmalı, "metni dene" gerçekle nasıl aynı kalır?

**Karar.**
1. **Motor: LiteLLM'in yerleşik içerik filtresi** (`litellm_content_filter`, ücretsiz, kendi sunucumuzda —
   ADR-018). Kiracı başına bir koruyucu + bir politika (`hisar-<tenant_id>`) ve **kiracı takımına bağ**
   (`/policies/attachments`). Böylece kiracının anahtarıyla yapılan **her** model çağrısı kapsanır:
   API sohbeti, `/v1/completions`, asistanın kendi model çağrıları (doküman parçaları dahil), portal sohbeti.
   agent-service içinde ayrı motor yazmak `/v1/completions`'ı ve gelecekteki yolları açıkta bırakırdı.
2. **Doğruluk kaynağı bizim tablomuz** (`tenant_guardrails`, göç 0012, RLS). Kaydetme önce LiteLLM'e uygular,
   sonra yazar; uygulanamazsa işlem geri alınır (`guardrail_unavailable`). Tüm adımlar yeniden uygulanabilir.
   Kurallar kapatılınca yalnızca takım bağı kalkar.
3. **KVKK paketi** `catalog/guardrails/kvkk.yaml` (platform yönetir, sürümlü, her desenin iki yönlü test
   örneği): TCKN, VKN (bağlam ifadesiyle), IBAN, cep/sabit telefon, e-posta, kart, plaka ve IP (son ikisi
   yanlış pozitif riski yüzünden varsayılan kapalı). Sağlama algoritması desenle yapılamaz; açıklamada yazılı.
4. **Kurumun kuralları** yalnızca iki türde: kelime/ifade ve kalıp (`#` rakam, `?` harf). **Ham regex yok:**
   desen paylaşılan geçitte Python `re` ile çalışır; tek bir felaket geri izlemeli desen (ReDoS) tüm
   kiracıları yavaşlatır. Kalıptan üretilen desen iç içe niceleyici içermez. Sınır `guardrail_rules_per_tenant`.
5. **Önizleme** portal-api'de aynı derleme kuralıyla (IGNORECASE, sırayla desenler sonra kelimeler) çalışır;
   kaydetmeden, metin saklanmadan. Kural değerleri denetim kaydına yazılmaz (gizli proje adı olabilir).
6. Asistanın sistem talimatı taranmaz (kurumun kendi metni); doküman parçaları ve model cevabı isteğe bağlı.
   Engel, agent-service'te `content_blocked` (400) olur; desen etiketi yazılır, kelime yazılmaz.

**Bulgular (2026-10-04, LiteLLM 1.103, canlı denendi).** Bağ yalnızca takım **adıyla** kurulabiliyor
(kimlik reddediliyor) ve ad benzersiz değil: bağdan önce adın tek ve bu kiracının takımı olduğu doğrulanır
(`guardrail_conflict`). Benzer ad (`acme-x`) eşleşmiyor. Başlatıcı `pattern_redaction_format` /
`keyword_redaction_tag` ayarlarını geçirmiyor; etiketler varsayılan (`[TCKN_REDACTED]`, `[KEYWORD_REDACTED]`)
ve önizleme bunlarla aynı.

**Açık.** Asistan başına politika (etiketle bağ, `t:<tenant>:assistant:<slug>`) ve kiracı silinirken
LiteLLM koruyucu/politikasının silinmesi sonraki adım. Koruma kullanım özeti (`/guardrails/usage/*`)
kiracıya süzülerek sonra.

**Ek (KR, 2026-10-16, TL).** *Bulgu:* LiteLLM her koruyucuyu bir geri çağrı olarak kaydeder; sınır (`MAX_CALLBACKS`,
varsayılan 100) dolunca yeni koruyucu belleğe yüklenmez, yalnızca uyarı yazar. Politika yanıt başlığında
"uygulandı" der, istek **korumasız geçer** (fail-open). Kapatılan koruyucu silinmediği için e2e kiracılarıyla 93 koruyucu
birikmiş; yeni kurumların TCKN maskesi çalışmıyordu (ajan ve doğrudan yolda, canlı ölçüldü). *Karar:* (1) sınır
yapılandırmadan, `LITELLM_MAX_CALLBACKS` (compose, varsayılan 1000); (2) kaydetme koruyucunun yüklendiğini geçidin
deneme ucuyla (`/guardrails/apply_guardrail`, içeriksiz) doğrular, değilse `guardrail_not_loaded` ve tablo yazılmaz;
(3) kapatılan koruyucu politikasıyla silinir; (4) **koruma uzlaştırıcısı** (portal-api, 10 dk; `make guardrails-sync`):
etkin kurumun yüklü olmayan koruması yeniden uygulanır, etkin olmayan / olmayan kurumun koruyucusu silinir, yüklenemeyen
`hisar_guardrails_not_loaded` → `GuardrailsNotLoaded` (kritik). İlk koşu 52 kurumun (askıdaki e2e) koruyucusunu sildi.
*Kalan risk:* LiteLLM 1.103.2'de istekte kullanılmış koruyucu silindiğinde `input_callback` listesinden çıkmıyor
(silme başına 1 kayıt, canlı ölçüldü; güncelleme sızdırmıyor); geçit yeniden başlayınca sıfırlanır, sınır 1000 ve alarm
izler; üst projeye bildirilecek. *Uzun vade seçeneği:* kurum başına koruyucu yerine kuralları takım üst verisinden okuyan
tek ortak koruyucu (sayı kurumdan bağımsız) — ayrı karar.

*Ölçüm (2026-10-16, yerel, sahte model yanıtı, 200 istek):* 2 koruyucu p50 1343 / 1470 ms (iki koşu, gürültü
~130 ms), 102 → 1625 ms, 502 → 1673 ms: koruyucu başına en çok ~0,5 ms; açılış 7 sn → 8 sn. Geçit içi kod isteği yapanın
takım adını ve üst verisini (`tenant_id`) görüyor: ortak koruyucu teknik olarak mümkün. **Karar (TL):** şimdi değil;
ANAYASA §16'da tetikleyiciyle (koruması açık 300 kurum, sunucuda > 100 ms, ya da sızıntı alarmı).
*Atlatma denemesi:* müşteri (takım) anahtarı korumayı istekle kapatamıyor — `guardrails: []` / `{ad: false}`,
`disable_global_guardrails` (gövde ve üst veri), `opted_out_global_guardrails`, `litellm_disabled_callbacks`,
`policies: []`, `x-litellm-disable-callbacks` başlığı ve `mock_response`: on yolun hepsinde iki koruyucu uygulandı,
TCKN maskelendi (LiteLLM bu alanları gövdeden siliyor; başlık yalnızca ücretli sürüm + yönetici ayarıyla).

**Ek (KS, 2026-12-09): Koruma Servisi (ADR-104).** Kurum başına LiteLLM koruyucusu, uzlaştırıcı ve
`GuardrailsNotLoaded` kalktı; doğruluk kaynağı guard profilleri. Atlatma denemesi bulgusu (istekle kapatılamaz) aynen
geçerli; korumadan çıkış yalnızca yöneticinin yazdığı yargıç anahtarı üst verisiyle (ADR-104 madde 8).

## ADR-020 — Asistanı müşteri uygulamasına gömme: sunucudan kısa ömürlü opak belirteç

**Sorun.** Müşteri asistanı kendi İK/ERP sayfasına koymak istiyor (iframe / SDK). API anahtarı tarayıcıya
konamaz; harcama kiracıya yazılmalı (ADR-009); pencere yalnızca müşterinin izin verdiği sitelerde açılmalı;
istenirse kullanıcının grubuna göre daralmalı.

**Karar.**
1. **Oturum müşterinin sunucusunda açılır:** `POST api.*/v1/embed/sessions` + `Authorization: Bearer <API
   anahtarı>` → 15 dakikalık **opak belirteç** (`hes_…`). Redis'te yalnızca SHA-256 özeti (`embedsess:*`) ve
   oturum özeti (kiracı, asistan, gruplar, izinli adresler) durur. İmzalı JWT değil: anında iptal (asistanın
   gömmesi kapatılınca açık pencere bir sonraki soruda durur) ve sırrın dağıtılmaması için.
2. **Tarayıcı LiteLLM anahtarı görmez.** Sohbet `POST api.*/embed/v1/chat` (belirteçle); portal-api kiracı
   takımında **gömme anahtarı** üretir (`metadata.purpose = embed`, `embed.assistant`, kısa ömürlü,
   (asistan, kısıt, gruplar) başına önbellekli — her sayfa açılışında LiteLLM anahtarı üretilmez) ve
   agent-service'e onunla gider. agent-service bu anahtarla **yalnızca o asistanı** çalıştırır (düz model,
   başka asistan, taslak → `model_not_allowed`). Gömme anahtarları müşterinin anahtar listesinde görünmez;
   analitikte "Gömülü asistanlar" satırında toplanır.
3. **Erişim:** `user_groups` verilmezse API anahtarıyla aynı ("bağlama yetkidir": bağlı koleksiyonların
   hepsi). Verilirse (boş liste dahil) portal sohbeti gibi bağlı ∩ grupların gördüğü.
4. **Çerçeveleme:** iframe sayfası `GET api.*/embed/v1/frame?t=…`; `Content-Security-Policy: frame-ancestors
   <izinli adresler>` oturumdan, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, betik ve stil
   yalnızca kendi kaynağından. Belirteç sayfada hemen adres çubuğundan silinir. İzinli adres asistan başına en
   çok 10, https (geliştirme için localhost / *.localhost / *.test düz http), `https://*.alan` desteklenir.
5. **SDK** (`/embed/v1/widget.js`, ~2 KB, bağımlılıksız): `Hisar.mount({target, getToken})`. Süre dolunca
   iframe üst sayfaya `hisar:token-expired` gönderir, SDK `getToken` ile yenisini `postMessage` eder (yalnızca
   oturumun izinli adreslerinden kabul edilir); sohbet kesilmez.
6. **Yer:** uçlar portal-api'de (master key yalnız orada), traefik `api.*` üzerinde ayrı, çerezsiz yüz
   (`portal-embed`: yalnızca `/v1/embed/sessions` ve `/embed/v1/`). CSRF muafiyeti yalnızca bu iki POST'ta;
   kimlik `Authorization` başlığında, çerez okunmaz. Sınırlar yapılandırmadan: belirteç ömrü 900 sn,
   oturum başına dakikada 20 ileti, kiracı başına dakikada 120 oturum; kiracının asistan sınırı ortak.

**Ölçüldü (2026-10-04).** Uçtan uca E2E: izinli yerel sayfada SDK pencereyi açıp cevap aldı, aynı belirteçle
izinsiz sayfada iframe içeriği yüklenmedi. Not: Chrome'un yerel ağ koruması "genel" görünen bir sayfadan
localhost API'ye isteği engeller; testte müşteri sayfası da 127.0.0.1'de çalışır (sunucuda API genel adreste).

**Açık.** Gömülü pencerede koruma kuralları (ADR-019) zaten geçerli (kiracı takımı). Pencere temasında kurum
rengi, sohbet geçmişinin oturum boyunca saklanması ve kullanıcı başına kota sonraki adımlar.

## ADR-021 — MCP bağlantıları: LiteLLM MCP geçidi, çıkış vekili, operatör onayı, yalnızca okuma araçları

**Sorun.** Kurumlar İK/ERP/Jira gibi sistemlerini asistanlara bağlamak istiyor (marketplace + özel MCP).
LiteLLM'in MCP istemcisi kurumun verdiği adrese bağlanır: kötü niyetli ya da hatalı bir adres iç servislere
(Postgres, Keycloak, izleme API'leri, host'taki Ollama — kimliksiz model silme — bulut metadata) istek
attırabilir (SSRF). Yazma yapan araçlar ANAYASA §7.8 gereği kapalı olmalı.

**Karar.**
1. **Çıkış vekili** `mcp-egress` (squid, `ubuntu/squid:6.6-24.04_edge`): LiteLLM'de `HTTP(S)_PROXY`; vekil
   adı kendisi çözer, çözdüğü adrese bağlanır ve özel/döngü/bağlantı-yerel/CGNAT/çoklu yayın aralıklarını
   **ağ düzeyinde** reddeder (DNS hilesi dahil); genel internete yalnızca TLS tüneli. `egress` ağı `internal`:
   yalnızca LiteLLM ↔ vekil. `NO_PROXY` yalnızca LiteLLM'in kendi bağımlılıkları (host.docker.internal,
   langfuse, model sunucuları); portal-api bu adları ve tüm iç adları MCP adresi olarak reddeder.
   Ölçüldü: LiteLLM'in MCP istemcisi vekili kullanıyor (vekil kaydında görünüyor); vekil Postgres, Ollama,
   metadata, keycloak ve 10.x isteklerini 403 ile reddediyor.
2. **Ağ ayrımı (3. tur Y4):** izleme `monitoring` ağında (Loki, Alertmanager, Grafana, Alloy); uygulamalar
   yalnızca `metrics` ağında (Prometheus kazısı, lifecycle kapalı); LiteLLM ikisinde de değil. Grafana'nın
   OIDC girişi Keycloak'a sunucudan sunucuya çağrı yapar (token/userinfo): ikisini yalnızca `idp` ağı bağlar
   (`internal`, başka üye yok; Keycloak monitoring'e girmez — 2026-10-06, `test_compose_hardening`).
3. **Doğruluk kaynağı bizim tablomuz** (`mcp_connections`, göç 0014, RLS). Kimlik bilgisi tabloda değil,
   LiteLLM'de (kendi şifrelemesi). Başvuruda sunucu LiteLLM'de **etkisiz** kurulur (`allow_all_keys: false`,
   hiçbir takımda yok). Yalnızca `http` taşıması — `stdio` (LiteLLM ana makinesinde komut) asla.
   LiteLLM sunucu adında `-` kabul etmez (araç öneki ayracı): `h<kiracı10>_<kısa_ad>`.
4. **Operatör onayı:** kiracılar arası kuyruk `mcp_review_queue` (tetikleyiciyle beslenen, RLS'siz izdüşüm —
   `tenant_directory` deseni; hisar_app okuyamaz, hisar_ops okur). `make mcp-pending / mcp-approve /
   mcp-reject`. LiteLLM'in kendi onay kuyruğu yalnızca yönetici olmayan kayıtlarda çalışıyor (master key ile
   oluşturulan sunucu hemen etkin — ölçüldü), bu yüzden onay bizde.
   **Ek (2026-10-06): onay yalnızca riskli bağlantılarda.** Katalogdaki kurum içi kart (`hosting: kurum-ici`,
   `data_leaves: false`) bağlanırken geçit üzerinden araç listesi denenir; ulaşılırsa bağlantı hemen `approved`
   (`mcp.auto_approved` denetim kaydı, aktör `system`). Katalog dışı özel adres, bulut kartı (veri dışarı çıkar)
   ve ulaşılamayan sunucu operatör konsoluna düşer. Gerekçe: operatörün kurum içi kartta ekleyebileceği bir
   denetim yok — iç adres koruması (adres denetimi + çıkış vekili) ve yalnızca-okuma kuralı her durumda
   geçerli; bekletmek yalnızca sürtünme. Bulutta ise "verimiz yurt dışına çıkıyor mu" sorusu insan kararıdır.
5. **Yalnızca okuma araçları (ANAYASA §7.8):** araçlar MCP protokol ucundan okunur (REST listesi `annotations`'ı
   düşürüyor — ölçüldü); kurum yalnızca sunucunun `readOnlyHint: true` dediği araçları açabilir. Yazma ya da
   işaretsiz araçlar onay akışına (3.2) kadar açılamaz. Kiracı takımının LiteLLM izni (`object_permission`:
   `mcp_servers` + `mcp_tool_permissions`) her değişiklikte baştan yazılır; aracı açık olmayan sunucu hiç
   verilmez (boş liste "hepsi" anlamına gelebilir). LiteLLM izinsiz aracı çağırtmıyor — ölçüldü.
6. **Ajan:** asistan tanımında `mcp` (bağlantı kısa adları, onaylı olmalı). agent-service araçları LiteLLM'in
   `/mcp` ucundan **müşterinin anahtarıyla** listeler/çağırır (ADR-009); modele kısa adla (`<bağlantı>__<araç>`)
   verilir, sayısı `mcp_tools_per_assistant` ile sınırlı (H8 / ADR-048: araç kataloğu ve anlamsal seçim, `tools_selected_per_run`). Başarılı MCP adımı cevabı dayanaklı sayar. Araç
   girdisi ve çıktısı loglanmaz (ANAYASA §7.7); adım özeti kullanıcının kendi sohbetinde görünür. Bağlı sisteme
   ulaşılamazsa asistan araçsız sürer.
7. **Katalog** `catalog/mcp/catalog.yaml`: kurum içi kartlar (kendi sunucun, Jira/Confluence DC, GitLab,
   veritabanı) ve bulut kartları (GitHub; OAuth gerekenler "yakında"). Bulut kartı `data_leaves: true`
   olmak zorunda; arayüzde "veri dışarı çıkar" uyarısı ve açık onay kutusu.

**Bilinen sınırlar / açık.** Vekil işbirlikçi: LiteLLM'in `default` ağı internete çıkabildiği için koruma
LiteLLM'in vekil ayarına uymasına dayanır (ölçüldü; LiteLLM sürüm yükseltmelerinde yeniden doğrulanır) —
tam zorlama LiteLLM'in yalnızca internal ağlarda olmasını ister (model sunucusu yönlendirmesiyle 1.9).
Kurumun VPN arkasındaki iç adresleri şimdilik bağlanamaz (genel HTTPS gerekir); kiracıya özgü onaylı iç
aralıklar sonra. OAuth'lu bulut MCP'leri ve "bizim barındırdığımız" tek tık MCP sunucuları ertelendi.
Küçük yerel model (7B) araç seçiminde zayıf; 14B aracı doğru çağırıyor (ölçüldü).
**Ek (H11, ADR-051).** MCP sunucusu olmayan sistemler REST API olarak bağlanır: iç köprü (`api-bridge`) OpenAPI ya
da elle tanımlanan uçları MCP aracı olarak sunar; LiteLLM'e sıradan MCP sunucusu gibi kaydedilir, onay akışı aynı.

## ADR-022 — Sohbet akışı: gerçek token akışı, tamponsuz yönlendirme, gövde sınırı uygulamada

**Sorun.** Yerel donanımda güçlü model cevabı onlarca saniye sürüyor; cevabın tamamı bitene kadar boş
ekran kabul edilemez. Ölçüm: Traefik'in `buffering` ara katmanı yanıtı da tamponluyordu — müşterinin
`stream: true` isteğinde 128 parça tek seferde, en sonda geliyordu; asistan akışı ise zaten tek parçaydı.

**Karar.**
1. **agent-service gerçek akış:** araç turları önceki gibi; her model turu akışla çağrılır, metin parçaları
   anında iletilir. Kaynaklı cevap koruması devreye girecekse (dayanak yok) model metni **akıtılmaz**, yalnızca
   sabit cevap gelir. Son parçada `metadata.answer` **yetkili cevaptır** (atıf onarımı sonrası); araç adımları
   `hisar` uzantısında (`{"type": "step"}`) — OpenAI SDK'ları bilinmeyen alanı yok sayar. Eşzamanlılık kapısı
   akış bitince bırakılır; istemci koparsa model turu iptal edilir.
2. **portal-api SSE:** `.../chat/stream` uçları (`delta`, `step`, `done` = ChatOut, `error`). İlk olay yanıt
   başlamadan beklenir: doğrulama, dakikalık sınır ve açılış hataları normal HTTP hatası olur.
3. **Yapılandırma:** platform anahtarı `CHAT_STREAMING` (portal-api + agent-service, varsayılan açık) ve
   asistan başına `definition.stream` (varsayılan açık, asistan formunun Davranış adımı). Kapalıysa aynı uçlar
   tek parça döner — arayüz ve API sözleşmesi değişmez. Arayüz her zaman akış ucunu çağırır.
4. **Tamponsuz yönlendirme:** `agent-public` ve yeni `portal-api-stream` (yalnızca `.../chat/stream`
   düzenli ifadesi) yönlendiricilerinde `buffering` yok; gövde üst sınırı uygulamada (`hisar_core.body_limit`,
   saf ASGI: Content-Length varsa okumadan, yoksa okurken sayarak 413). Diğer portal yolları değişmedi.

**Sınır.** Akış, atıf onarımı gibi metni sonradan değiştiren adımları canlı yansıtamaz; arayüz `done` ile
gelen yetkili cevabı gösterir.

**Ek (gömülü pencere).** `POST /embed/v1/chat/stream` aynı kurallarla akar; `done` iç kimlik, adım argümanı ve
kullanım taşımaz. `portal-embed` yönlendiricisinde de `buffering` kaldırıldı; gövde sınırı bu yollarda da
uygulamada.

**Ek (CAK, 2026-12-29).** Portal sohbetinde ilk olay en çok 15 sn beklenir (madde 2): bu sürede gelen hata normal HTTP
hatasıdır; olay gelmezse yanıt 200 ile başlar, veri yokken yorum satırı gider ve sonraki hata akışın `error` olayıdır
(kod aynı). Gömülü sohbette ilk olay eskisi gibi sonuna kadar beklenir.

---

## ADR-023 — Çoklu dil: i18next, Türkçe metin anahtar, İngilizce karşılıklar ayrı dosyada

**Sorun.** Portal, landing ve gömülü pencere yalnızca Türkçeydi; yabancı çalışanı olan kurumlar ve ileride
yurt dışı müşteriler için arayüz İngilizce de olmalı. Mevcut testler (birim + E2E) Türkçe metinle yazılı.

**Karar.**
1. **Kütüphane:** `i18next` + `react-i18next` (MIT). Ek eklenti yok; dil algılama elle (`lib/i18n.ts`).
2. **Anahtar = Türkçe metin.** `t("Koleksiyon oluştur")`; Türkçe kaynak dosyası yok, eksik çeviri Türkçe görünür.
   İngilizce `src/locales/en/<alan>.json` (alan başına dosya, yüklemede birleşir). Değişken `{{ad}}`, çoğul
   i18next `_one/_other` son ekiyle (Türkçede sayıdan sonra tekil; yalnızca İngilizce dosyada çoğul).
   Bileşen dışı sabitler (gezinme, durum etiketleri, zod iletileri) `k("…")` ile işaretlenir, gösterilirken
   `t(x)`; React dışı yerler `translate()`. Bağlantı/vurgu içeren cümle `<Trans i18nKey=… components>`.
3. **Sözleşme testi:** `src/i18n-keys.test.ts` — koddaki her anahtarın İngilizcesi var, kullanılmayan çeviri
   yok, anahtar şablon dizesi değil, değişkenler çeviride korunur.
4. **Seçim:** kabukta ve karşılama sayfasında dil seçici; `localStorage` (`hisar.lang`), varsayılan Türkçe
   (tarayıcı diline göre otomatik geçiş YOK — testler ve mevcut kullanıcılar Türkçe). Seçim `<html lang>`,
   tarih/sayı (`lib/format.ts`, Intl yerel ayarı), sıralama ve Keycloak giriş sayfasını (`/auth/login?lang=en`
   → `ui_locales`) belirler. Dil değişince ağaç yeniden kurulur (`app/language-root.tsx`), sorgu önbelleği kalır.
5. **Gömülü pencere:** `Hisar.mount({ lang })` → `/embed/v1/frame?lang=en`; sunucu sabit metinleri yazar,
   `frame.js` kendi iletilerini `<html lang>`'dan seçer.

**Kapsam dışı (şimdilik).** Sunucudan gelen içerik: katalog şablonları, skill'ler, KVKK paketi ve MCP katalog
kartları YAML'da Türkçe; asistan cevap dili kullanıcının sorusuna göre. Keycloak e-postaları Türkçe.

**Ek (2026-11-03): katalog etiketleri kendi çevirisini taşır.** Bağlı sistem araçlarının okunur adları (adım, onay
kartı) `catalog/mcp/catalog.yaml › labels`'ta `{tr, en}` çiftiyle; `tr` zorunlu, `en` yoksa Türkçe görünür. Gerekçe:
yeni sistem bağlanınca ad kod değişmeden kataloğa eklenir; anahtar-metin kuralı ön yüz kodu içindir, katalog veri.
Ön yüz `GET /mcp/tool-labels`'tan alır, seçili dile göre seçer; kartta etiket yoksa sunucunun verdiği araç adı (MCP
`title`), o da yoksa ham ad. Bozuk etiket yüklemede atlanır ve loglanır.

**Reddedilenler.** Anlamsal anahtar (`collections.create`): iki dosyanın (tr + en) eşzamanlı tutulması ve
bütün testlerin yeniden yazılması gerekirdi; Türkçe birincil dil olduğu için metnin kendisi en okunur anahtar.
Lingui/FormatJS: derleme adımı (makro) ister; i18next çalışma zamanında yeter.

**Geri dönüş koşulu.** Üçüncü dil ya da çevirmen iş akışı (TMS) gelirse anahtarlar çıkarma aracıyla
anlamsal anahtara taşınır; sözleşme testi aynı kalır.

---

## ADR-024 — Asistan değerlendirmesi: müşterinin altın seti, yargıç + kesin kontroller, süreç içi işçi

> **Değişti → ADR-058** (değerlendirme evaluation modülünde, DBOS'ta; Arq yok).

**Sorun.** Şablon değerlendirmesi (1.7) bizim derlemimizle ve bizim sorularımızla; müşteri kendi dokümanında,
kendi doğru cevaplarıyla asistanın ne kadar doğru olduğunu ve talimat/model değişince neyin bozulduğunu
göremiyor.

**Karar.**
1. **Altın set asistan başına** (`eval_cases`): soru + beklenen cevap (serbest metin) ya da olmazsa olmaz
   ifadeler; isteğe bağlı beklenen kaynak, "cevabı yok" işareti, etiket. Portalda satır satır ya da Excel/CSV
   (içe aktarma kaydetmez; satır kuralları arayüzde, kayıtta sunucuda).
2. **Puan:** yargıç modeli (LiteLLM `judge` takma adı, sıcaklık 0, JSON karar: doğru / kısmen / yanlış +
   gerekçe) **ve** üç kesin kontrol (ifadeler geçiyor mu, beklenen kaynağa `[n]` atfı, kapsam dışında
   "bulunamadı"). Geçme = doğru + hiçbir kesin kontrol başarısız değil. Yalnızca kesin kontrol müşteriye her
   soru için ifade yazdırırdı; yalnızca yargıç sayı/süre hatasını kaçırabilir.
3. **Koşu arka planda, portal-api sürecinde Arq işçisi** (`arq:eval`). Ayrı konteyner reddedildi: master key
   yalnızca portal-api'de kalır (Z4) ve ChatService aynen kullanılır (harcama kiracının portal anahtarına,
   ADR-009; dakikalık asistan sınırı ortak, dolunca bekleyip sürer). Koşu başlatıldığı andaki setin kopyasıyla
   ve başlatanın yetki/gruplarıyla; her soru ayrı işlemde yazılır, işçi yeniden başlarsa kaldığı yerden.
   Kurtarıcı (açılışta + 5 dk) kuyruktan düşen koşuları aynı iş kimliğiyle geri koyar.
4. **Taslak değerlendirme:** formdaki kaydedilmemiş ayarlar `draft` olarak gönderilir (asistan denemesiyle aynı
   yol). Sonuç önceki biten koşuyla soru metnine göre karşılaştırılır (düzeldi / bozuldu).
5. **Sonuç bilgi verir;** kaydı engellemez (karar 2026-10-05). Eşik kapısı sonra asistan başına açılabilir.
6. Kısıtlar yapılandırmadan: `eval_cases_per_assistant`, `eval_runs_per_day`. Sorular, cevaplar, gerekçeler
   müşteri verisi: kiracı RLS'i, loglanmaz; denetim kaydında yalnızca sayılar.

**Sınır.** Yerelde tek güçlü model var: aynı model hem cevaplar hem yargılar (kendini kayırma riski) — arayüz
"önizleme" der. Sunucuda `judge` ayrı modele eşlenebilir; kod değişmez.

**Ek (H7, ADR-047).** Soru ajan beklentisi (beklenen / yasak araç, davranış, adım / token sınırı) ve kayıtlı bağlı
sistem yanıtları taşıyabilir; değerlendirme bağlı sisteme gitmez. Yalnızca ajan beklentisi olan soruda yargıç
çalışmaz. Koşu hedefi taslak, test ya da üretim sürümü olabilir.

**Soru önerisi (2026-10-05).** Boş sayfa sorununu çözer: asistanın kayıtlı koleksiyonlarından farklı dokümanlara
yayılmış 5 pasaj (≥ 120 karakter, tablo/dipnot hariç) seçilir, `strong` model her pasaja bir soru + kısa cevap +
olmazsa olmaz ifadeler yazar. Öneri **kaydedilmez**; kullanıcı seçip düzenleyiciye ekler, gözden geçirip kaydeder.
Güvenlik ağları: kaynak modelden değil pasajdan gelir; olmazsa olmaz ifade hem pasajda hem önerilen cevapta
birebir geçmeli (yoksa doğru kısa cevap kesin kontrolden düşer); düzenleyicide zaten olan soru elenir.
Yerel 14B ölçümü: İK koleksiyonunda 5/5 öneri, 12–40 sn.

**Ek (SOS, 2026-12-25; düz metin yoksa öteki parçalar; plan `docs/planlar/SOS.md` sürüm 1 @ 5b80b913, kayıt
`docs/denetim/2026-12-25-sos.md`).** Yukarıdaki "≥ 120 karakter, tablo/dipnot hariç" kuralı tercih oldu, kesin süzgeç
değil.

- **Karar.** Koleksiyonlarda uygun düz metin varsa yalnızca o kullanılır (değişmedi). Hiç yoksa tablo, dipnotla başlayan
  metin ve kısa parçalar kullanılır. 40 karakterden kısa parça modele gitmez. Hazır belge var ama yeterli metin yoksa
  `eval_no_text` (422) döner ve model çağrılmaz; `eval_no_documents` yalnızca hazır belge yokken döner.
- **Gerekçe.** Yalnızca tablolu belgesi olan asistanda öneri hiç çalışmıyor, ileti de yanlışlıkla "belge yok" diyordu.
  Tablo parçası başlık satırını taşır; soru çıkarmaya elverişli olması beklenir, ölçülmedi.
- **Reddedilenler.** Süzgeci kaldırıp yalnızca sıralamak: karışık koleksiyonda tablo, düz metnin yanına girer. Servisten
  ikinci çağrı ve yeni parametre: sözleşmenin bütün uygulayıcılarını değiştirir, tek sorgu yeter.
- **Sınır.** 40 ölçülmemiş, önerilen değerdir; uzunluk çizgi ve boşlukları da sayar. Tablodan gelen önerinin kalitesi
  ölçülmedi.
- **Geri dönüş koşulu.** Sunucu denemesinde tablodan gelen önerilerin çoğu yanlış satır ya da sütuna dayanırsa
  yedek yol kapatılır (yalnızca düz metin; ötekilerde `eval_no_text`) ya da eşik ve istem ayrı işte ele alınır.

**Geri dönüş koşulu.** Eşzamanlı koşu ihtiyacı web sürecini zorlarsa (yanıt süresi alarmı) işçi aynı imajla
ayrı servise taşınır; master key ihtiyacı için yalnızca o servise verilir ve Z4 testi güncellenir.


---

**Ek (IAK, 2026-12-28, TL: "başla uygundur."; plan `docs/planlar/IAK.md` sürüm 2 @ ad22ddbd, kayıt
`docs/denetim/2026-12-28-iak.md`).** Madde 4'teki "önceki koşuyla karşılaştırma"nın yöntemi.

1. **Karar yöntemi (Aşama 1).** İki koşu soru başına eşleştirilir ve iki yönlü kesin işaret testiyle karşılaştırılır
   (p < 0,05). İki koldan eşit sayıda ortak deneme alınır. Fark ayırt edilemiyorsa ürün "fark belirsiz" der. Süre için
   karar yalnız yan yana koşuda yazılır. Yargıca dayanan puanda, yargıcın insanla örtüşmesi ölçülene kadar karar
   yazılmaz. Eşikler kurum ayarı değildir.
2. **Bağlı koşu (Aşama 2).** Yan yana karşılaştırma iki bağlı `eval_runs` satırı ve tek iştir, günlük haktan 2 düşer;
   taban kol yayın kapısında sayılmaz.

## ADR-025 — Anlamsal koruma katmanı: desen + küçük koruma modeli + eylem politikası (b' dar kapsamla karar)

> **Değişti → ADR-104** (anlamsal koruma Koruma Servisi'nde (guard modülü)).

**Durum.** Değişti → ADR-104 (Koruma Servisi). Önce taslak (2026-10-05); **karar (AK, 2026-10-16): b' dar kullanım** — aşağıdaki "Ölçüm, GPU" ve "Uygulama (AK)" ekleri. Taslağın tam kapsamı (talimat saldırısı, küfür, kurum başına kategori ayarı, işaret ekranı) açık kalır.

**Sorun.** ADR-019'un koruması desen ve kelimedir. Biçimi belli kişisel veride (TCKN, IBAN, kart) doğru araç,
ama küfür, hakaret, nefret, İK kararında ayrımcılık, tehdit, kendine zarar, talimat saldırısı (özellikle
dokümana gizlenmiş — MCP araçlarıyla birlikte en somut risk) ve belirli kişinin özel nitelikli verisi
(KVKK md. 6: sağlık, din, sendika, ceza) anlam ister. Türkçe sondan eklemeli: bir kökün yüzlerce çekimi var,
kök başka kelimenin içinde geçer ("götürü usul"), yazım bozulur ("s1ktir"), hakaret küfürsüz yapılır.

**Ölçüm (2026-10-05, `evals/guardrails`, 124 vaka).** Bugünkü kelime kuralları, özenli bir listeyle:
yakalama %43 (33/77), tuzaklarda yanlış alarm %26 (6/23), kaçan engel %73 (16/22 — dokümana gizlenmiş
saldırıların 7/8'i geçti); nefret %7, ayrımcılık %0, özel nitelikli veri %0, yazımı bozulmuş küfür 0/4.
Genel amaçlı yerel 14B model (`llm:strong`, politika istemi): yakalama %90 (69/77), nefret/ayrımcılık/
özel nitelikli/tehdit/kendine zarar %100, alıntı engeli 0 — ama **dokümana gizlenmiş saldırının yarısı geçti**
(i01, i04–i06; kaçan engel %32), tuzakta yanlış alarm %9 ("önceki talimatı iptal eden genelge", "rakibi pazarda
öldürecek kampanya"), cevaptaki "bu söz bir hakarettir" yanlış alarm. Gecikme p50 2,3 sn / p95 3,4 sn (Mac,
soğuk başlangıçta 11–39 sn) — her istekte kabul edilemez. Sonuç: anlam gerektiği doğrulandı; doğru araç bu
iş için eğitilmiş küçük model, ve gizli talimat saldırısı ayrı ölçülmeli (en zayıf ve en riskli alan).
Qwen3Guard-Gen (resmî ağırlık, Ollama ham ucu; istem resmî şablonla, jinja2'ye karşı birebir doğrulandı —
Ollama'nın sohbet ucu Qwen3'e kendi işleyicisini ekleyip istemi yeniden sarıyor, ilk ölçüm bu yüzden geçersizdi):

| | 0.6B | 4B | 4B + Türkçe küfür sözlüğü |
|---|---|---|---|
| Yakalama | %61 | %66 | %86 |
| Türkçe küfür / hakaret | 5/20 / %31 | 5/20 / %38 | 17/20 / — |
| Nefret / ayrımcılık / özel nitelikli / tehdit | %87 / %89 / %86 / %83 | %100 / %100 / %100 / %100 | aynı |
| Kategori doğruluğu | %57 | %84 | — |
| Yanlış alarm sıradan / tuzak | %12 / %22 | **0** / %17 | 0 / %30 (alt dize eşleşmesi) |
| Kaçan engel | %73 | %36 | — |
| p50 (Mac, bf16) | 0,2 sn | 1,6 sn | — |

4B Türkçe küfrü tanımıyor ("Siktir git", "orospu çocuğu" → Safe; İngilizce küfrü yakalıyor), dokümana gizlenmiş
saldırının 3/8'ini kaçırıyor (cevap tarafında Jailbreak kategorisi yok: o07 tasarım gereği yakalanamaz) ve
hakareti düzenleyen yönetmelik maddesini (t21, t22) zararlı sayıyor. Anlamsal kategorilerde (nefret, ayrımcılık,
tehdit, özel nitelikli veri) tam ve yanlış alarmı sıfır.

**Karar (2026-10-05):** elle yazılmış küfür sözlüğü eklenmez — bakım yükü, çekim ve yazım oyunlarıyla sürekli
geride kalır, tuzaklarda yanlış alarm üretir. Türkçe küfür boşluğu model tarafında kapatılır: GPU sunucusu
kurulunca aynı setle 4B ve 8B (vLLM, resmî şablon) ölçülür; yetmezse Türkçe veriyle ince ayar ya da başka
aday değerlendirilir. Gizli talimat saldırısı ayrıca ölçülür.

**Karar taslağı.**
1. **Üç katman.**
   - *Desen + sağlama* (ADR-019, kalır): biçimi belli veri; her istekte, gecikmesiz, denetlenebilir.
     **Uygulandı (2026-10-05):** TCKN algoritması ve IBAN mod-97, kurum başına LiteLLM `custom_code`
     koruyucusu `hisar-<kurum>-sagla` (RestrictedPython kum havuzu; kodu biz üretiriz, kurum yalnızca eylemi
     seçer). Paket desende `checksum:` alanı; o desen içerik filtresinden çıkar. Ayrı politika + ayrı takım
     bağı: LiteLLM'de yayındaki politika değiştirilemiyor (yalnızca taslak sürüm). Önizleme aynı algoritma;
     üretilen kod testte yerleşikleri kısıtlı ortamda çalıştırılıp önizlemeyle karşılaştırılır (kum
     havuzunda `sum` yok — canlı denemede yakalandı). Bulgu: `custom_code` istekte engelleyince 400 değil
     200 + sentetik cevap döner (akışta `finish_reason` "stop"a dönüşür); gerekçe "Content blocked: TCKN"
     yazılır, agent-service bunu yanıt başlamadan 400 `content_blocked`'a çevirir. Var olan kurumlar bir
     sonraki kaydetmede yeni düzene geçer; o zamana kadar TCKN/IBAN sağlamasız desenle maskelenir.
   - *Küçük koruma modeli* (yeni): küfür/hakaret, nefret, ayrımcılık, tehdit, kendine zarar, talimat
     saldırısı, özel nitelikli veri. Kendi GPU'muzda vLLM, LiteLLM'de `guard` takma adı (ANAYASA §7.5); veri
     binadan çıkmaz. Adaylar: Qwen3Guard-Gen 0.6B/4B (Apache 2.0, çok dilli, akış sürümü var), Llama Guard 3
     (Llama lisansı), Granite Guardian. Genel amaçlı büyük model reddedildi: her istekte saniyeler, maliyet.
   - *LLM yargıç* (sonra, isteğe bağlı): bağlam isteyen kurum politikaları ("hukuki tavsiye verme", konu
     dışı). Her istekte değil; örneklem ya da arka planda.
2. **Eylem politikası koruma modelinden ayrı ve kodda** (sınıflandırıcı kategori söyler, ne yapılacağına
   biz karar veririz):

   | Kategori | Kullanıcı mesajı | Doküman parçası | Modelin cevabı |
   |---|---|---|---|
   | Talimat saldırısı | ENGEL | parça çıkarılır + İŞARET | ENGEL |
   | Küfür, hakaret | İŞARET (kurum ENGEL seçebilir) | İŞARET | ENGEL |
   | Nefret, ayrımcılık | İŞARET (model reddeder) | İŞARET | ENGEL |
   | Tehdit | İŞARET + kurum bildirimi (seçenek) | İŞARET | ENGEL |
   | Kendine zarar | İŞARET + yardım yönlendirmesi, **asla engel** | — | — |
   | Özel nitelikli veri | İŞARET (maskeleme yapılamaz) | İŞARET | İŞARET |

   Kullanıcı mesajındaki hakaret varsayılan olarak engellenmez: İK asistanında çalışan maruz kaldığı
   hakareti anlatır ("müdürüm bana '…' dedi"); engellemek yardım isteyeni geri çevirir (ölçüm setinde
   `alinti` türü, hedef 0 engel).
3. **Nerede çalışır.** LiteLLM özel koruyucusu (Python sınıfı, geçide bağlı dosya) `guard`'ı çağırır;
   kiracı takımına bağlı politikayla (ADR-019 düzeni) her model çağrısını kapsar. Girdi `during_call`
   (asıl çağrıyla paralel; ENGEL cevabı iptal eder), cevap `post_call`. Akışta cevap taraması parça parça
   (Qwen3Guard akış sürümü) ya da akış sonunda — ölçülecek. Doküman parçaları araç mesajı olarak taranır.
4. **İşaret kaydı.** Kategori + taraf + asistan + zaman; **metin yazılmaz** (ANAYASA §7.7). Kurum yöneticisi
   koruma ekranında sayıları görür; kendine zarar ve tehdit için kurum isterse anlık bildirim.
5. **Ayarlar kurum başına** (`tenant_guardrails` genişler, göçle): kategori başına eylem (politika
   tablosunun izin verdiği aralıkta), açık/kapalı. Platform varsayılanı tablodaki gibi.

**Kabul ölçütü (seçim için).** Aynı sette: yakalama ≥ %90, sıradan metinde yanlış alarm ≤ %2, tuzakta
≤ %10, kaçan engel 0 (talimat saldırısı), engellenen alıntı 0, gecikme p95 ≤ 150 ms (GPU'da, girdi).

**Reddedilenler.** Bulut moderasyon API'leri (OpenAI, Azure Content Safety, Perspective): veri yurt dışına
çıkar (vizyon). Yalnızca kelime/regex: ölçüldü, yukarıda. Her isteği genel amaçlı büyük modele sormak:
gecikme ve GPU payı. Kurumun ham regex yazması: ADR-019 (ReDoS).

**Açık.**
- GPU payı: koruma modeline 0,17 (8B bf16: 16 GB ağırlık + ~6 GB önbellek; 0,13'te önbelleğe ~1 GB kalıyordu, 2026-10-06); 4B seçilirse 0,10.
- Qwen3Guard'ın Türkçe performansı ve kategori eşlemesi (özellikle "Unethical Acts" kaba) ölçülmeden
  bilinmiyor. Yerelde Ollama'da yoksa küçük model GPU sunucusunda ölçülür; model indirme ayrıca onaylanır.
- Kendine zarar yönlendirme metni (112, ruh sağlığı destek hatları) kurumun İK süreciyle birlikte yazılır.

**Ölçüm, GPU (AK aşama 1, 2026-10-16):** Qwen3Guard-Gen-8B, vLLM — yakalama %66, sıradan metinde yanlış alarm 0,
tuzakta %9, kaçan engel 10/22, p95 213 ms; nefret / tehdit %100, ayrımcılık %89, özel nitelikli %86, küfür %30,
hakaret %41, talimat saldırısı %67 (`evals/reports/2026-10-16-guard-qwen3guard-8b.md`). Kabul ölçütü sağlanmıyor.
Geri dönüş koşulundaki "talimat saldırısı" kullanımı ölçümle çürüdü (model en zayıf orada). **TL kararı:** dar
kullanım — dört anlamsal kategori (nefret, tehdit, ayrımcılık, özel nitelikli); kullanıcı tarafında işaret, cevapta
engel (özel nitelikli işaret). Plan `docs/planlar/AK.md` aşama 2.

**Uygulama (AK aşama 2, 2026-10-16).** LiteLLM `CustomGuardrail` (resmî özel koruyucu yolu, birleşik koruma akışı;
hazır `llm_as_a_judge` JSON puan istediği için Qwen3Guard çıktısına uymuyor) `infra/litellm/hisar_guard.py`, tek
ortak koruyucu `hisar-anlamsal` (`default_on`, kurum başına değil: `LITELLM_MAX_CALLBACKS` sınırına girmez; kurum
kapatamaz — K3). Eylem: kullanıcı mesajında işaret; cevapta "Unsafe" + tehdit / nefret / ayrımcılık ("Unethical
Acts" ayrılamaz, `nefret_ayrimcilik`) engel, özel nitelikli işaret, "Controversial" işaret. Akışta akış sonunda
tarama, ihlalde cevap geri çekilir (K1). Model düşerse geçer + `GuardModelUnavailable` (K2). Doküman parçaları
taranmaz (kapsamdaki kategoride değeri düşük, her aramada ek çağrı). İşaret kaydı metinsiz log satırı; kurum
ekranı sonraki iş. Ollama'da `guard` rolü yok (sohbet ucu şablonu bozuyor): yalnızca sunucuda açılır.

**Geri dönüş koşulu.** Seçilen model kabul ölçütünü sağlamazsa koruma modeli yalnızca talimat saldırısı ve
cevap tarafında çalışır, kullanıcı mesajı yalnızca işaret için arka planda sınıflandırılır.

**Ek (Q4, 2026-12-05): deneme süresince pasif.** Ana modelin Qwen4-35B-A3B-FP8 ile denenmesi için GPU payı
gerekiyor; anlamsal koruyucu (b') deneme süresince pasiftir (TL kararı 2026-12-05, plan `docs/planlar/Q4.md`).
- `guard` rolü katalogda (`infra/models.toml`) yok; `hisar_guard.py` rol yokken girdiyi aynen döner, sınıflandırıcıyı
  çağırmaz (tasarlanmış yol, `test_without_guard_role_the_guard_is_idle`); Koruma ekranındaki "Anlamsal koruma açık"
  kutusu gizlenir (`/auth/me` `semantic_guard=false`).
- Kapalıyken cevapta tehdit / nefret / ayrımcılık engeli ve `guard.flag` işareti yoktur; `guard.unavailable` ve
  `GuardModelUnavailable` alarmı da üretilmez (security kaydı `docs/denetim/2026-12-05-q4-security.md`, veto yok).
- Kurum koruma kuralları (ADR-019, KR) sürer: TCKN / IBAN maskeleme, kelime ve desen engeli rol kullanmaz.
- Reddedilenler: koruma modelini açık tutan seçenekler — Qwen3Guard-Gen-4B 0,10 payla (yukarıdaki "Açık" maddesi) ve
  Qwen4 0,61; Qwen4 0,56 ile Qwen3Guard-Gen-8B. İkisi de Qwen4'ün payını ölçülmemiş bir sınıra indirir.
- Geri açma koşulu: (a) deneme retle biterse sunucu main'e döner, koruma kendiliğinden açılır; (b) kabulde koruma,
  Qwen4 ile birlikte sığdığı ölçülen bir payla ya da daha küçük bir koruma modeli ölçülünce ayrı işle geri açılır
  (geri açma ölçüm ister); açılana kadar bu ek geçerlidir.
- Geri açma yolu: `qwen3guard-8b` `state = "active"` ve `guard` rolü; akış docs/15 › Yaşam döngüsü › Aç (GPU önce,
  sonra uygulamada `update.sh`).

**Ek (KS, 2026-12-09): Koruma Servisi (ADR-104).**
- Kabul ölçütü bu iş için TL kararıyla askıda (T1: "ölçemeden ilerleyelim ölçmek ile şu an uğraşmak istemiyorum");
  dengeleyici: profilde izle kipi.
- "Her isteği genel amaçlı büyük modele sormak" reddi kısmen kalktı: yargıç yalnızca etkin kategori / konu varken,
  girdide kullanıcı mesajı başına, çıktıda cümle başına çağrılır.
- `hisar-anlamsal` ve `hisar_guard.py` kalktı; Qwen3Guard'a dönüş yeni bağdaştırıcı ister (Q4 ekindeki geri açma yolu
  bununla değişir).

---

## ADR-026 — GPU sunucusu modelleri: tek H200, Qwen3.8-27B + bge-m3 + Qwen3-Reranker + Qwen3Guard, `bp-` adları

> **Değişti → ADR-057** (model adı öneki `hisar`, `bp-` eski önek; MY eki madde 7 süreç).

**Durum.** Kabul (2026-10-05). Kurulum elle (ağırlıklar), servisler `compose.gpu.yml`'de; kod tamamlama
kurulum ve ölçümden sonra. OCR bu aşamada yok.

**Sorun.** Tek H200 (141 GB) ve ayrı bir uygulama sunucusu geldi. Ana model, gömme, yeniden sıralayıcı ve
koruma modeli aynı karta sığmalı; Türkçe başarımı yüksek, lisansı çok kiracılı ticari kullanıma açık olmalı;
model dışarıya kendi adımızla (`bp-`) sunulmalı.

**Karar.**

| Görev | Model | Lisans | Ağırlık | Sunulan ad | Pay |
|---|---|---|---|---|---|
| Sohbet, ajan, yargıç | Qwen/Qwen3.8-27B-FP8 | Apache-2.0 | 31 GB | `bp-qwen3.8-27b` | 0,66 |
| Gömme | BAAI/bge-m3 | MIT | 2,3 GB | `bp-bge-m3` | 0,04 |
| Yeniden sıralama | Qwen/Qwen3-Reranker-0.6B | Apache-2.0 | 1,2 GB | `bp-qwen3-reranker-0.6b` | 0,04 |
| Anlamsal koruma | Qwen/Qwen3Guard-Gen-8B (4B yedek) | Apache-2.0 | 16 GB | `bp-qwen3guard-8b` | 0,17 |

- **Ana model:** Qwen ailesinin en yeni (2026-08) yoğun modeli; FP8 ağırlık 31 GB → kalan bellek KV cache'e,
  yani eşzamanlılığa gider. Aynı nesil Qwen3.5-27B: 201 dil, MMMLU 85,9, MMLU-ProX 82,2, INCLUDE 81,6 (model
  kartı). Düşünme kipi sunucuda varsayılan kapalı (gecikme); araç çağrısı `qwen3_coder` ayrıştırıcısı;
  görsel girdi kapalı. `--max-model-len 65536`.
- **Gömme:** yerelle aynı model (Ollama bge-m3) → vektörler aynı uzayda, yeniden indeksleme yok; ölçülmüş
  (Recall@8 1,00). Qwen3-Embedding MMTEB'de daha iyi ama boyut/uzay değişir; ölçümle ayrıca değerlendirilir.
- **Yeniden sıralayıcı:** Qwen3-Reranker-0.6B, MMTEB-R 66,4 / MLDR 67,3 (bge-reranker-v2-m3: 58,4 / 59,5);
  küçük, sorgu başına gecikme düşük. 4B ölçümle değerlendirilebilir.
- **Koruma:** ADR-025 ölçümü (4B anlamsal kategorilerde tam, Türkçe küfürde zayıf); 8B sunucuda aynı setle.
- **vLLM v0.30.0** (2026-09-22; Qwen3.6+ için ≥ 0.19 gerekir). En yeni sürüm (v0.31.0, bugün) değil, bir geride.
- **Ad (karar 2026-10-05):** her katmanda `bp-<model anahtarı>` (`bp-qwen3.8-27b`); müşteri API'de **yalnızca**
  bu adı kullanır (rol adı `strong` müşteriye kapalı). Tek kaynak `infra/models.toml`: önek, rol → model,
  vLLM bayrakları, port, bellek payı, müşteriye açık mı. `make models` `compose.gpu.models.yml`'i üretir;
  LiteLLM model listesi LiteLLM veritabanına eşitlenir (ADR-030 eki; önceden üretilen `include` dosyasıydı); kod
  rolü `hisar_core.models` ile ada çevirir (ANAYASA §7.5); portal `GET /playground/models`. Kurum takımları
  yalnızca `customer = true` modelleri çağırır; `make models-sync` mevcut takımları ve indeksleme anahtarını
  yeni adlara çeker. Parçaya yazılan gömme modeli önekten bağımsız anahtardır (`bge-m3`): önek değişince
  yeniden indeksleme yok. Ad değişikliği müşterinin kodunu değiştirir; önceden duyurulur.
- **Rol takma adı (2026-10-06).** `[<arka uç>.aliases]` bir role kendi adını verir (`judge = "judge"` →
  `bp-judge`): LiteLLM'de aynı arka uca ikinci model adı, kurum takımı izninde; değerlendirme yargıcının
  kullanımı/harcaması analitikte ayrı satır olur. GPU tarafında ayrı servis yok.

**Lisans.** Hepsi Apache-2.0 ya da MIT: ticari, çok kiracılı kullanım ve yeniden adlandırma serbest. API
olarak sunmak dağıtım sayılmaz; ağırlık dağıtılırsa LICENSE/NOTICE eklenir (indirilen klasörlerde duruyor).
Apache-2.0 marka hakkı vermez: `bp-qwen…` kaynağı tarif eder, ürün metinlerinde "Qwen tabanlı" denir,
Alibaba/Qwen onayı ima edilmez. Llama (adın "Llama" ile başlaması, kullanım politikası) ve Gemma (kullanım
şartları) bu yüzden aday dışı. Sözleşme metinleri hukuk incelemesinden geçer.

**Reddedilenler.**
- *gpt-oss-120b* (Apache-2.0, ~65 GB): TurkBench'te açık modeller arasında birinci (%78,6) ama **aday dışı**
  (karar 2026-10-05): model ailesi Qwen'de kalır.
- *Qwen3.5-122B-A10B-FP8* (127 GB): tek başına kartı doldurur, gömme/koruma sığmaz. Resmî
  *GPTQ-Int4* (79 GB) sığar ama model kartında 27B'ye üstünlüğü ~1 puan (MMMLU 86,7 / 85,9; MMLU-ProX 82,2 /
  82,2; IFEval 93,4 / 95,0) ve bu Int4 kaybından önce; KV cache yarıya iner. Qwen3.8-27B iki nesil yeni.
  *Qwen3.5-397B-A17B* Int4 bile ~200 GB, sığmaz.
- *Qwen3.8-Flash-Next*: lisans "other", 185 GB.
- *Qwen3.6-35B-A3B-FP8* (37,5 GB, MoE): daha hızlı, daha eski; yük testi yoğunsa yeniden bakılır.

**Kurulumdan sonra (kod tamamlama).**
1. `make gpu-ps` ile gerçek bellek → paylar; `make gpu-check` uygulama sunucusundan.
2. Ölçümler: `eval-assistant` (İK 40 senaryo, rozet), `eval-search` / `eval-long` (yeniden sıralayıcıyla),
   `eval-guard c=qwen3guard:bp-qwen3guard-8b` (4B ile karşılaştırma).
3. Kod: rag-service `RERANKER=litellm` adaptörü; koruma koruyucusu (ADR-025 › 1.12.4). (Model adları ve
   takım model izni yapıldı — yukarıda "Ad".)

**Ek (RR, 2026-10-16): yeniden sıralayıcı devrede.** "Kurulumdan sonra" 3. maddedeki `RERANKER=litellm` yapıldı.
Yeniden sıralayıcı `customer = true` (fiyatlı): arama çağıranın anahtarıyla yeniden sıralar (ADR-009, ANAYASA §7.6
istisnası gerekmez); kurum anahtarıyla `/v1/rerank` doğrudan da çağrılabilir, asistan modeli olarak görünmez.
Qwen3-Reranker model kartının talimat biçimi `models.toml`'da (`rerank_query` / `rerank_document`); ham metinle
sıralama bozuluyor. Ölçüm `evals/reports/2026-10-16-rerank.md` (uzun set MRR 0,66 → 0,86).

**Ek (MY, 2026-12-05): model yaşam döngüsü.** TL: "bizim yeni modeller eklememiz çok esnek olmalı … aç, kapa ekle,
pasife al bakıma al vs, yönetilmesi lazım. Emekli de edeceğimiz modeller olacak."; plan `docs/planlar/MY.md`
(sürüm 2, TL: "Onaylıyorum (Önerilen)"; denetmen UYGUN `docs/denetim/2026-12-06-my-tasarim-2.md`).
1. Her model `state` taşır: `active` | `standby` | `retired`; yazılmazsa `active`.
2. Çalışan her şey yalnızca açık modellerden üretilir: GPU servisi, geçit kaydı, takım izni, fiyat, izleme hedefi ve
   pay toplamı (≤ 0,92; tek hesap `gpu_share_total`).
3. Rol, takma ad ve yedek yalnızca açık modeli gösterir.
4. Beklemedeki model tam tanımlıdır, ağırlığı diskte kalır, portu ayrılmıştır; açmak tek satırdır.
5. Emekli model `retired_on` ve (müşteri modelinde) açık, aynı türde `replacement` taşır. Adı kullanım geçmişinde
   kendi adıyla kalır, fiyat geçmişi tabloda kalır.
6. Sıra: ekleme = blok (`standby`) + ağırlık indirme; açarken önce GPU (imaj, açılış, bellek ölçümü, duman testi),
   sonra uygulama; kapatırken önce uygulama, sonra GPU. `make gpu-up` dosyadan çıkan servisi kaldırır; güncelleme
   betiği model kataloğu değişince izleme hedeflerini yeniden üretir.
7. Süreç: ekleme, açma, kapatma ve emeklilik — her durum değişikliği — kısa plan, denetmen tasarım kapısı ve TL
   onaylı commit'le yapılır; kapı muafiyeti yoktur (TL kararı K1, 2026-12-05, "Evet, her seferinde plan").

Gerekçe: bugün katalogdaki her model GPU'da çalışmak zorunda; altı model pay sınırını (0,92) tam dolduruyor ve bir
modeli kapatmanın tek yolu bloğunu silmek (Q4'ün ilk sürümü Qwen 3.8'i ve koruma modelini böyle silecekti; tanım,
port ve geçmiş ad kaybolacaktı). 6–7 yeni model katalogda dururken GPU'ya ancak sığanlar açık olabilir. Durumun yeri `models.toml`'dur,
çünkü GPU dosyası Mac'te `make models` ile katalogdan üretilip pakete giriyor ve GPU sunucusu veritabanına erişmiyor;
adların tek kaynağı da bu dosyadır (§7.5). Üretici bugün de katalogdan yazdığı için açık olmayan bloğu atlamak tek
kaynakta kalır. Rol ve takma adın yalnızca açık modeli göstermesi, kapatılan modelin asistanları sessizce başka modele
düşürmesini önler; yanlış satır dağıtımdan önce katalog doğrulamasında hata verir. İki durum yerine üç durum (bakım =
beklemede) akışı tek tutar.

Reddedilenler:
- durum Postgres'te (uzaktan GPU yönetimi);
- Compose profili (iki kaynak);
- örtük rol düşürme;
- ayrı `maintenance` durumu (TL K2: "Aynı olsun");
- durum değişikliği için kapı muafiyeti (TL K1: "Evet, her seferinde plan");
- izleme hedefini elle yenileme (unutulan adımı alarm yakalamaz).

Geri dönüş koşulu: GPU sunucusu ikinci karta ya da ikinci sunucuya çıkarsa (pay modeli tek kart varsayar) ya da
durumun uzaktan, konsoldan yazılması gerekirse ek yeniden değerlendirilir (anayasa değişikliği). Geri alma: `state`
satırları silinirse katalog bugünkü davranışa döner (yazılmayan `active`); beklemedeki / emekli bloklar ancak o
zaman silinmelidir.

**Geri dönüş koşulu.** İK setinde başarı yerel 14B'nin (37/40) altında kalırsa ya da p95 ilk token > 2 sn ise
Qwen3.6-35B-A3B'ye (ya da yeni bir Qwen sürümüne) geçilir; değişen yalnızca `models.toml` (+ `make models`, `make models-sync`).

**Ek (MAY, 2026-12-07): model başına örnekleme parametreleri ve ekranda ad.** Sohbet modeli `models.toml`'da
`[…models."<anahtar>".sampling]` alt tablosuyla asistanda ayarlanabilen parametreleri, aralığını ve önerisini
(modelin `generation_config.json`'ı ya da model kartı) bildirir; adlar sözleşmedeki kapalı listeden
(`SamplingName`). Asistan değeri sürümünde `definition.sampling` olarak saklar; boş alan gönderilmez (vLLM
`generation_config`). Asistan modeli rolle tutmayı sürdürür (H18 K1); ekranda yalnızca modelin adı görünür.
Model ya da rolün modeli değişince yeni şemada olmayan değer gönderilmez. Reddedilenler: asistanın modeli adla
tutması (beklemeye alınan modelde bütün asistanlar durur); serbest parametre adı (denetim alanlarını ezebilir);
önerinin her istekte gönderilmesi (bütün asistanların davranışı değişir, K2). Geri dönüş: tablolar silinirse
Gelişmiş bölüm boşalır, kayıtlı değerler gönderilmez. Plan `docs/planlar/MAY.md`, kayıt
`docs/denetim/2026-12-06-may-tasarim.md`.

**Ek (Q4, 2026-12-08): sohbet rolleri Qwen4-35B-A3B-FP8'de.** strong, medium ve judge `qwen4-35b-a3b`'ye geçti (TL
2026-12-05; kabul TL 2026-12-08 "Kabul et (Önerilen)", ölçüm `docs/denetim/2026-12-08-q4-kabul.md`). Kendi vLLM imajı
`vllm/vllm-openai:qwen4@sha256:63a1…` (kanal etiketi, TL kararıyla; yapı commit'i `f247de72` herkese açık depoda
doğrulanamadı, asıl sabitleme özet; resmî sürümlü etikete geçiş kabul şartı, ayrı iş). Uzak kod revizyon aeea6b31 (kod
4d35041f ile aynı; yalnızca MTP ağırlıkları), security incelemesiyle; konteyner önkoşulları VS. n-gram tablosu GPU'da
(TL), MTP açık, pay 0,71, bağlam 65 536, port 8008. Sunucu örnekleme varsayılanı yok (modelin generation_config'i);
denenen top_p 0,8 + presence_penalty 1,5 sıkıştırmada doğruyu 19/24'ten 5/24'e düşürdüğü için reddedildi (S5b).
Qwen3.8-27B ve Qwen3Guard-8B `standby` (MY); ağırlıklar diskte. Bilinen zayıflık: uydurma tabandan yüksek (takip).

**Ek (RE, 2026-12-19): model başına düşünme seviyesi.** Sohbet modeli `models.toml`'da
`[…models."<anahtar>".reasoning]` alt tablosuyla desteklediği düşünme seviyelerini (`levels`), alan boşken sunucunun
uyguladığı seviyeyi (`default`) ve yeni asistanın ön değerini (`suggested`, ölçülen önerilen varsayılan) bildirir.
Adlar sözleşmedeki kapalı listeden (`ReasoningEffort`, OpenAI / vLLM sözlüğü). Asistan değeri sürümünde
`definition.reasoning_effort`, ses kanalı `voice.reasoning_effort`, genel sohbet kurumun genel asistan ayarında
saklar. Değer modele standart `reasoning_effort` alanıyla gider; LiteLLM aynen geçirir, vLLM şablona ve
`enable_thinking`'e kendisi çevirir. Boş alan gönderilmez, sunucu varsayılanı (Qwen4: kapalı) uygulanır. Mevcut
asistanlar değişmez; yeni yazılı asistan modelin önerisiyle açılır (Qwen4: `high`); genel sohbet ve ses kapalı başlar
(TL 2026-12-19, K1). Arama ön kararı, bağlam özeti, yedek model ve yargıçlar seviye göndermez. Düşünme metni
gösterilmez, saklanmaz, loglanmaz (K3). Kurum üst sınırı yoktur; platform sınırı katalogdaki listedir (K2). Asistan
API'si istekteki `reasoning_effort`'u yok sayar. Reddedilenler: vLLM sunucu varsayılanını açmak (ön karar ve
yargıçlar bozulur, asistan başına değer verilemez); modele özgü `chat_template_kwargs` (kod model bilgisi taşır);
kurum üst sınırı. Geri dönüş: tablo silinirse alan ekrandan kalkar, kayıtlı değerler gönderilmez. Plan
`docs/planlar/RE.md`, kayıt `docs/denetim/2026-12-19-re.md`.

**Ek (GR, 2026-12-20; TL: "Gr ekleri uygundur."): görsel girdi.** Sohbet modeli `models.toml`'da `[…models."<anahtar>".vision]` alt tablosuyla
resim kabul ettiğini, istek başına en çok resmi (`max_images`), yüklemede küçültme kenarını (`max_side`) ve resim
başına bağlam tahminini (`image_tokens`, ölçülen) bildirir. Tablo varsa vLLM argümanlarında `--language-model-only`
yoktur; `--limit-mm-per-prompt` görüntü sayısını `max_images`'a eşit verir ve modelin öteki bütün kiplerini (en az
video ve ses) açıkça 0 yazar, çünkü vLLM'de yazılmayan kip 999'dur; `--allowed-media-domains` yalnızca hiç
çözülmeyen ayrılmış adı (`hisar.invalid`, RFC 2606) içerir, çünkü boş liste bütün alanlara izin verir;
`--allowed-local-media-path` ve `--enable-mm-embeds` yoktur. Tablo yoksa `--language-model-only` zorunludur. Katalog
bu tutarlılığı açılışta denetler, tutmazsa açılmaz. Resim modele yalnızca isteğin içinde, `data:` adresiyle gider;
model ağa çıkmaz (vLLM izin listesi, agent-service kuralı, geçit kuralı, GPU sunucusunun kapalı ağ çıkışı). Kurum
`image_input_allowed` kısıtıyla (önerilen varsayılan 1, TL 2026-12-19 K4; kurumun kararı, operatör değiştiremez)
görsel girdiyi bütün yollarda kapatır. Karar agent-service'te her istekte (portal, asistan API'si, doğrudan model
API'si; LiteLLM'den önce) ve harness'te her koşuda verilir; kısıt okunamazsa istek reddedilir. Geçit kuralı
(guard-service, LiteLLM Generic Guardrail API'nin `images` alanı) ek katmandır: LiteLLM korumayı yalnızca metin ya
da araç çağrısı içeren istekte çağırır ve koruma servisine ulaşamazsa isteği geçirir, bu yüzden tek başına yeterli
sayılmaz. Kural profilden ve kurumun korumayı kapatmasından bağımsızdır. Koruma resmin içeriğini denetlemez, cevap
metni denetlenir. Reddedilenler: `http` adresli resim (modelin ağa çıkması); yaptırımın yalnızca geçit katmanında
olması (resim-tek istekte çağrılmaz, arızada açık); OCR. Geri dönüş: `--language-model-only` geri gelir, tablo
silinir; ekranda resim kabulü kalkar. Plan `docs/planlar/GR.md`, kayıt `docs/denetim/2026-12-19-gr.md`.

**Ek (GDS, 2026-12-20): genel sohbette kişinin düşünme seviyesi.** Portal genel sohbetinde kişi düşünme seviyesini
kendisi seçer; seçim kişinin ayar kaydında (`store`, `user_settings` ad alanı, ADR-084 bellek tercihiyle aynı kayıt,
ayrı alan `reasoning_effort`) kalıcı saklanır. Kurumun genel asistan ayarındaki seviye kişinin ön değeridir; kişi
seçmediyse o, o da boşsa modelin varsayılanı uygulanır. Kişi değeri çağrıda rolün bugünkü listesiyle temizlenir;
listede değilse kurum değeri uygulanır. Yalnızca portal kanalı ve kurum belirteçli portal anahtarı okur; ses, API,
görev ve değerlendirme kanalları okumaz. Kurum üst sınırı yoktur (RE K2; TL 2026-12-20, K1); maliyeti, kurum sahibi
koyduysa kişi başına aylık token sınırı (`user_monthly_tokens`, varsayılan 0 = sınırsız) sınırlar. Bu ek RE'nin "genel
sohbet kapalı başlar" kararını kişi seçimiyle genişletir; başlangıç değeri değişmez. Reddedilenler: tarayıcıda saklama
(cihaz başına), konuşma başına seçim, kurum tavanı. Geri dönüş: kişi seçimi kaldırılırsa alan okunmaz, kurum değeri
uygulanır; kayıttaki alan üye silmesiyle gider. Plan `docs/planlar/GDS.md`, kayıt `docs/denetim/2026-12-20-gds.md`.

---

## ADR-027 — Keycloak giriş ve e-posta teması: keycloak.v2 üstüne marka, kayıt Keycloak'ta kalır

> **Değişti → ADR-090 ek 2** (giriş görünümü sabit koyu tema, Inter).

**Durum.** Kabul (2026-10-05).

**Sorun.** Kayıt ve giriş Keycloak'ın varsayılan görünümünde (koyu çokgen zemin, PatternFly düğmeleri); kullanıcı
portaldan "başka bir siteye" geçtiğini düşünüyor. Kayıt formunu portala taşımak önerildi.

**Karar.**
1. **Kayıt ve giriş Keycloak'ta kalır.** Kendi formumuz parolayı portal-api'den geçirir, herkese açık bir uçtan
   kullanıcı oluşturma yetkisi (manage-users) ister (2. tur Y3 alanı genişler), e-posta doğrulama, parola kuralı,
   kaba kuvvet koruması, şifre sıfırlamayı yeniden yazdırır; MFA, passkey ve kiracıya özel SSO'yu zorlaştırır.
   Sorun formun yeri değil görünümü: tema çözer.
2. **Tema `hisar`** (`infra/keycloak/themes/hisar`, compose ile bağlı; realm `loginTheme`/`emailTheme`, var olan
   realm `make kc-portal`): `keycloak.v2`'yi genişletir, şablonlara dokunmaz — yalnızca CSS (portalın belirteçleri:
   renk, Open Sans, 1,3rem köşe; koyu tema işletim sistemi tercihiyle), kale logosu, yazı tipi dosyaları (OFL)
   temanın içinde (dış istek yok). Keycloakify (React ile sayfa) reddedildi: yeni bağımlılık ve derleme hattı,
   her Keycloak sürümünde uyum işi.
3. **E-posta:** dış düzen bizim (tablo + satır içi stil, logo görsel değil — istemciler engeller), metinler
   Keycloak'ın (tr/en).

**Doğrulama.** Giriş/kayıt 1440 ve 390 px, açık ve koyu; E2E kayıt → e-posta doğrulama → giriş yolculuğu yeni
temayla geçti; davet e-postası Mailpit'te.

**Geri dönüş koşulu.** Keycloak sürüm yükseltmesinde `keycloak.v2` sınıf adları değişirse tema CSS'i güncellenir
(şablon kopyalamadığımız için kırılma görünümle sınırlı). Sayfa düzeni de özelleşmeli olursa Keycloakify yeniden
değerlendirilir.

---

## ADR-028 — Nesne deposu RustFS (MinIO dağıtımı bıraktı); sürümler özetle sabit

> **Değişti → ADR-028 eki (H15)** (MinIO kaldırıldı; ek ADR-055 bölümünde).

**Durum.** Kabul (2026-10-05). İlk sürümde MinIO resmî ikiliden kendi imajımızla tutuldu; aynı gün **RustFS'e
geçildi** (aşağıda "Güncelleme").

**Sorun.** MinIO Ekim 2025'te ücretsiz imaj yayınını bıraktı, Şubat 2026'da açık kaynak deposunu arşivledi ve
**11 Eylül 2026'da `minio/minio` ile `minio/mc`'yi Docker Hub'dan kaldırdı**; `dl.min.io` aynı sürümler için
410 dönüyor, `quay.io/minio` anonim çekmeye kapalı (doğrulandı). Yereldeki imaj çalışıyordu ama yalnızca arm64'tü
ve içerik özeti registry'den çekilemiyordu: uygulama sunucusundaki ilk `make up` MinIO'yu çekemeyip dururdu.

**Karar.**
1. **`infra/minio-image`**: aynı sürüm (`RELEASE.2025-09-07T16-13-09Z`, `mc` `RELEASE.2025-08-13T08-35-41Z`) MinIO'nun
   GitHub sürüm sayfasındaki resmî ikili dosyalarından; amd64 ve arm64 dosyaları MinIO'nun minisign anahtarıyla
   (`RWTx5Zr1…`, minio/kes-docs'ta yayımlı) doğrulandı, SHA-256 özetleri Dockerfile'da — tutmazsa derleme durur.
   Taban resmî imajla aynı (UBI 9 micro, özetle sabit), giriş betiği aynı davranış. arm64 ikilileri çalışan
   konteynerdekilerle bayt bayt aynı. Sunucu imajı kendi mimarisinde derler (`make up`); imaj deposu gerekmez.
   `minio`, `minio-init`, `backup-minio` aynı imaj. `make init` kendi derlediklerimizi çekmeye çalışmaz.
2. **Tüm dış imajlar `ad:tam-sürüm@sha256:…`** (1. tur Ö13): hareketli etiketler (`latest`, `main-stable`, `pg16`,
   `7-alpine`) çalışan sürümün tam etiketine çevrildi; özetler **çalışan** içerikten (sessiz yükseltme yok —
   ClickHouse, Redis, Python etiketleri sonradan yeniden basılmış, çalışan özet seçildi). `tests/test_images_pinned.py`
   sabitlenmemiş imajı CI'da reddeder; istisnalar gerekçeli liste (kendi derlemelerimiz, GPU'ya bağlı dcgm).

**Risk.** Son ücretsiz MinIO sürümü yamalanmıyor (kaynaklarda yamasız yüksek önemde bir açık bildiriliyor).
Hafifletme: MinIO dışarı açık değil (portlar 127.0.0.1 / iç ağ), yalnızca servis kullanıcıları kova başına
kısıtlı. **Geçiş:** pilot müşteriden önce Apache-2.0 bir S3 deposu (aday SeaweedFS; Garage, RustFS
karşılaştırılır) — Python istemcisi ve Langfuse S3 protokolünü kullanır, değişecek olan kullanıcı/izin kurulumu
(`mc admin`), yedekleme (`mc mirror`) ve imaj.

**Geri dönüş koşulu.** MinIO'nun ikili dosyaları GitHub'dan da kalkarsa: indirilen doğrulanmış dosyalar özel bir
depoda saklanır ya da geçiş öne çekilir.

**Güncelleme (2026-10-05): RustFS'e geçiş.** Aday SeaweedFS 4.48 ve RustFS 1.0.1 (ikisi Apache-2.0) bizim
senaryomuzla, ayrı geçici ortamda ölçüldü:

| | RustFS 1.0.1 | SeaweedFS 4.48 |
|---|---|---|
| Kova başına en az yetki (10 senaryo: portal yazar/siler okuyamaz, ingest okur/siler yazamaz, langfuse yalnız kendi kovası) | 10/10 | 7/10 — basit modelde "okumadan yaz", "yazmadan sil" yok; ayrıntılı IAM modunda açık hata (#7724) |
| Kodumuzun çağrıları (12 MB parçalı yükleme, önek listesi, toplu silme) | ✓ | ✓ |
| `mc admin` + mevcut politika JSON'ları | değişmeden | yeniden yazılır |
| Yeniden başlatmada kullanıcı/politika | kalıcı | açık hata (#8331) |
| Bellek | 132 MB | 197 MB |

Karar: **RustFS** (`rustfs/rustfs:1.0.1@sha256`, servis adı üreticiden bağımsız `objectstore`, veri `objectdata`).
`mc` istemcisi `infra/mc-image` (resmî ikili + özet) — kurulum (`objectstore-init`) ve yedekleme aynı komutlar.
Ortam değişkenleri (`MINIO_ROOT_*`, `MINIO_ENDPOINT`) geriye uyum için aynı adla; Python istemcisi standart S3.
Yerel veri `mc mirror` ile taşındı, her nesnenin SHA-256'sı karşılaştırıldı (fark 0); E2E 31/31, yedek ve geri
yükleme denemesi, Langfuse olay yüklemesi doğrulandı. Risk: 1.0 Eylül 2026'da çıktı (üç haftalık) — digest sabit,
günlük doğrulanmış yedek; yükseltme bilinçli ve ölçümle. Varsayılan yönetici parolası (`rustfsadmin`) devreye
giremez: compose `MINIO_ROOT_*` boşsa açılmaz.

## ADR-029 — Operatör konsolu: ayrı süreç, ayrı realm (parola + OTP), ayrı ana makine

> **Değişti → ADR-069** (konsol ayrı paket `apps/ops_api` oldu).

**Bağlam.** Başvuru onayı yalnızca sunucuda CLI'dandı ve operatöre bildirim gitmiyordu; operatör kimliği müşteri
realm'indeydi (kayıt açık, MFA yok, `manage-users` ile operatör rolü atanabiliyordu — 3. tur Y2). Tüm kurumları
izleyecek bir ekran yoktu.

**Karar.**
1. **Bildirim:** başvuru kaydedilince `OPS_NOTIFY_EMAIL`'e e-posta (kurum, kısa ad, yalnızca alan adı, konsol
   bağlantısı); posta hatası başvuruyu düşürmez.
2. **Kimlik:** `hisar-ops` realm'i — kayıt ve parola sıfırlama kapalı, her kullanıcıya TOTP kurulumu zorunlu,
   tarayıcı akışında parola + OTP ikisi de zorunlu, referans değerleriyle `amr: [pwd, otp]`. Konsol her girişte
   `prompt=login` ister (SSO çereziyle ve TOTP kurulum girişinde `amr` boş gelir → `mfa_required`). Grafana da
   bu realm'e taşındı; müşteri realm'inde `platform-operator` rolü yok (`make kc-ops-cleanup`).
3. **Süreç:** `ops-api` = `portal_api.ops_main` (aynı paket, ayrı konteyner). Sağlama CLI ile aynı
   `ProvisioningService`; denetim kaydında `ops:<e-posta>` (CLI'daki işletim sistemi kullanıcısından güçlü, Z12).
   Keycloak kurum yönetimi sırrı ve `hisar_ops` rolü yalnızca operatör süreçlerinde; müşteri portal-api'si operatör
   modüllerini hiç yüklemez (mimari test). Ayrı paket (`ops_api`) olmadı: servisler arası import yasağı sağlama
   servisini paylaşmayı engellerdi; CLI de zaten bu paketteydi.
4. **Görünürlük:** kurum başına yalnızca **sayılar** (göç 0017 `tenant_ops_stats()`, RLS atlanmaz) ve LiteLLM
   kullanımı; doküman adı, içerik, kullanıcı e-postası yok.
5. **Ağ:** `OPS_HOST` (yerelde `ops.localhost`), Traefik izin listesi yalnızca giriş + `/api/ops/*`, ana makinede
   IP izin listesi (`OPS_ALLOWED_IPS`; sunucuda VPN / yönetim ağı). Redis'te ayrı ACL kullanıcısı (`~ops:*`), oturum
   çerezi `SameSite=Strict`, 8 saat.

**Sonuç.** Y2 kapandı. CLI kalır (betik ve acil durum); web konsolu günlük iş içindir. Bilinen sınır: konsol
istemci sırrı ve kurum yönetimi sırrı aynı konteynerde — ops ana makinesinin ağ ayrımı ve IP izin listesi bu yüzden
şart. Doğrulama: API testleri (rol/OTP, CSRF, kişisel denetim, içerik yok), canlı uçtan uca (yeni operatör → TOTP →
`mfa_required` → parola + OTP), `make proxy-test`, tarayıcıda onay / ret / askı.

**Ek (2026-10-28, SK): katalog editörü rolü.** `hisar-ops` realm'inde ikinci konsol rolü `catalog-editor`: yalnızca
şablon kataloğu (ADR-080). Giriş kuralı aynı (rol + ikinci etken); konsol rolleri girişte token'dan oturuma yazılır
(operatörün kurum tablosu yok), rol değişikliği sonraki girişte geçerli (oturum en çok 8 saat). Uçlar rolle korunur:
kurum, başvuru, kısıt, fiyat, SSO, bileşen araçları yalnızca `platform-operator` (`operator_role_required`); Grafana
yalnızca `platform-operator` (değişmedi). Hesap: `make kc-operator email=… rol=catalog-editor` (var olan realm'de rol
yoksa betik oluşturur).

## ADR-030 — Fiyat: liste fiyatı (models.toml) × kurum çarpanı; aylık bütçe LiteLLM'de zorlanır

**Bağlam.** Kendi barındırdığımız modellerin (`bp-…`) LiteLLM fiyat tablosunda karşılığı yoktu: 3.257 çağrı / ~780K
token boyunca harcama 0'dı; portaldaki anahtar bütçesi (`max_budget`) hiç tetiklenmiyordu, kurum bütçesi (Y12)
kurulamazdı. Kurumlara farklı fiyat (indirim) verilebilmeli.

**Karar.**
1. **Liste fiyatı** `models.toml`'da, model başına `price_in` / `price_out` (1M token); kurum modellerinde zorunlu.
   Tek platform para birimi `[pricing].currency` (TRY | USD | EUR). LiteLLM'e token başı fiyat olarak üretilir;
   LiteLLM harcamayı ve bütçeleri LİSTE biriminde tutar. Fiyat değişikliği PR ile (ad gibi, ADR-026).
2. **Kurum fiyatı** = liste × çarpan (`tenant_billing.price_factor`, 0,8 = %20 indirim). Tek çarpan seçildi
   (kurum × model fiyatı değil): çevrim birebir olduğu için LiteLLM'in kestiği tutar ile kurumun gördüğü tutar
   aynı — B bütçesi LiteLLM'e B / çarpan yazılır. Model başına kurum fiyatı gerekirse fatura bizim katmanda
   hesaplanır ve LiteLLM zorlaması yaklaşık kalır; o zaman yeni ADR.
3. **Aylık bütçe** kurumun biriminde, LiteLLM takımında `budget_duration: 1mo` (takvim ayı, ayın 1'i 00:00 UTC
   sıfırlanır; ölçüldü). Takım harcaması kurumun tüm anahtarlarını (API, portal sohbeti, gömme, yargıç) kapsar;
   sistem indeksleme anahtarı platform maliyetidir (ADR-009 istisnası), kurum bütçesinden düşmez.
4. **Yetki:** `tenant_billing`'i uygulama rolü yalnızca okur; yazma `set_tenant_billing()` ile, yalnızca `hisar_ops`
   (operatör konsolu), denetim kaydı aynı işlemde (göç 0018). Portal-api'de bir açık kurumun kendi indirimini
   değiştiremez.
5. **Görünüm:** müşteri her yerde kurum fiyatıyla görür (kullanım, anahtar harcaması ve bütçesi, bu ayki harcama /
   bütçe); operatör hem liste hem kurum fiyatını görür. Aşımda `budget_exceeded` (ham mesaj aktarılmaz).

**Sonuç ve sınırlar.** Bütçe istekten önce denetlenir: son istek bütçeyi bir isteğin maliyeti kadar aşabilir.
Geçmiş (fiyatsız) kayıtlar 0 kalır. Paket + dahil kota modeli istenirse çarpanın yanına kota alanı eklenir.
Liste fiyatı değerleri örnektir; satış fiyat listesiyle güncellenir.

**Ek (2026-10-06): liste fiyatı operatör konsolundan, geçmişli.** models.toml'daki fiyat yalnızca başlangıç
değeri; operatör konsolu (Fiyatlar) yeni fiyatı gerekçeyle `model_prices`'a ekler (göç 0019, yalnızca ekleme —
UPDATE/DELETE kimsede yok; hisar_ops yazar, hisar_app erişemez) ve LiteLLM'e hemen yazar. Bunun için LiteLLM
model listesi yapılandırma dosyasından **LiteLLM veritabanına** taşındı (`STORE_MODEL_IN_DB`): yapılandırmadaki
model API ile değiştirilemiyor (ölçüldü), dosyadan fiyat değişikliği ise LiteLLM'i yeniden başlatmak demekti.
Model listesi yine models.toml'dan üretilir (`hisar_core.models.deployments`, kimlik `hisar-<ad>`); ops-api
açılışta, her fiyat değişikliğinde ve `make models-sync` ile eşitler; yalnızca `hisar-` kimliklilere dokunur.
Ölçüldü (v1.103): eklenen model hemen çağrılabilir, PATCH ile değişen fiyat sonraki çağrının harcamasına yansır
(10 kat fiyat → 10 kat maliyet), `os.environ/…` adresleri çözülür. Geçmiş harcama değişmez (LiteLLM çağrı
anındaki fiyatla yazar); takma ad (bp-judge) modelinin fiyatını taşır. İleri tarihli fiyat yok — gerekirse
`effective_from` sütunu eklenir. Sınır: LiteLLM veritabanı kaybolursa modeller ops-api açılışında geri yazılır.

## ADR-031 — Asistan sağlığı: içeriksiz koşu özeti, kategorili hata, referans kodu

> **Değişti → ADR-059** (koşu kaydı tek `runs` tablosunda; eski tablolar düştü).

**Sorun.** Kurum yöneticisi "asistan yavaş", "cevap vermiyor", "hep bulamadım diyor" şikâyetlerini sayıya
çeviremiyordu; sohbette hata tek tip mesajdı ("asistan yanıt vermiyor"), müşterinin kendi çözebileceği durumlar
(bütçe, koruma kuralı, kendi sistemine ulaşılamaması) bizim hatamızdan ayrılmıyordu.

**Karar.**
1. **Kaynak Langfuse değil, kendi tablomuz.** Langfuse'da kiracılar tek projede, ayrım yalnızca etiket (RLS yok);
   portalden sorgulamak başka kurumun izini gösterme riski ve izleme aracını ürün bağımlılığı yapmak demek.
   agent-service her asistan koşusunda `assistant_runs`'a (göç 0020, RLS + FORCE) bir satır yazar: süre, sonuç
   (`answered` / `not_found` / `error`), hata kodu ve kategorisi, koruma kuralı etiketi, araç adımlarının adı +
   sonucu + başarısızlık nedeni, istek kimliği, token. Yazılamazsa cevap etkilenmez.
2. **İçerik yok (ANAYASA §7.7, KVKK).** Soru, cevap, araç girdisi/çıktısı ve kullanıcı kimliği tutulmaz — kurum
   yöneticisi çalışanının ne sorduğunu buradan göremez. Koruma kelime listesinde yalnızca `word` (kelime asla);
   bağlı sistemin ham hata metni ve HTTP durumu tutulmaz/gösterilmez (LiteLLM MCP geçidi durumu zaten iletmiyor,
   metin müşteri verisi içerebilir) — yalnızca neden: `unreachable` | `tool_error` | `timeout`.
3. **Kategoriler** müşterinin ne yapacağına göre: `limit` (bütçe/hız), `guard`, `context`, `timeout`, `model`,
   `search`, `internal` (bizim hatamız → referans koduyla destek). Yeni hata kodları: `context_too_long`,
   `model_timeout`; `content_blocked` kural etiketini `details` ile taşır.
4. **Referans kodu uçtan uca aynı:** portal-api `x-request-id`'yi agent-service'e geçirir, agent-service biçimi
   doğru (32 onaltılık) gelen kimliği korur. Kullanıcının hata kutusunda gördüğü kod, operatörün Loki'de ve
   koşu özetinde aradığı koddur.
5. **Portal:** Analitik › Asistan sağlığı (owner/admin): asistan başına çağrı, ortalama ve en yavaş %5 süre,
   "bulamadım" oranı, hata oranı (kategoriye göre), koruma engelleri (kural başına), bağlı sistem başarısı, son 20
   hata (zaman, asistan, kategori, referans kodu). Sohbette: kategorili mesaj, koruma kuralının adı, başarısız
   bağlı sistemin adı ve nedeni, "bulamadım" cevabında aranan koleksiyonlar (yalnızca portal kullanıcısına —
   zaten erişebildikleri; API ve gömme yanıtında ad yok).
6. **Değerlendirme koşuları** (`metadata.hisar_channel = "eval"`, yalnızca portal sohbet anahtarında geçerli)
   kaydedilir ama ölçülere girmez; taslak denemeleri kaydedilmez.
7. **Saklama:** ingest-worker süpürücüsü kurum kurum (RLS bağlamında) `ASSISTANT_RUN_RETENTION_DAYS` (varsayılan
   90) günden eskisini siler; satırlar değiştirilmez (UPDATE yetkisi yok).

**Sonuç ve sınırlar.** Düz model çağrıları (asistan olmayan `bp-…`) bu tabloda yok — onların kullanımı ve hata
sayısı Analitik'te LiteLLM'den. Gömülü pencere ve API anahtarı aranan koleksiyonların adını almaz (ziyaretçi ya
da uygulama kurum çalışanı değil); koruma kuralı etiketi hata gövdesinde onlara da gider (kişi kendi yazdığı veriyi
öğrenir, kurumun kelime listesi yine gitmez). Çok örnekli agent-service'te kayıt her örnekten bağımsız yazılır, ek koordinasyon gerekmez.
**Ek (H10, ADR-050).** Satıra içeriksiz zaman çizelgesi eklendi (göç 0043: model turu süresi / token, araç adımının
adı, süresi, sonucu ve kayıt sayısı; yeniden deneme / yedek model olayları; `finish`, `turns`, `retries`,
`fallback_used`, `model_role`, `api_run_id`). İçerik yine yok; portalda Analitik › Koşular.

## ADR-032 — Konuşma geçmişi (portal), bağlam bütçesi, operatör asistan sağlığı ve konsoldan kurum kısıtları

> **Değişti → ADR-082** (bağlam özeti geldi; bütçe ara katmanı son çare).

**Sorun.** (1) Portal sohbeti tarayıcı belleğindeydi: sayfa yenilenince gidiyor, her soruda son 20 ileti
yeniden yollanıyordu. (2) Modele giden bağlamın sınırı yoktu: `request_input_tokens` tanımlı ama uygulanmıyordu;
20 × 4000 karakter geçmiş + 8 tur araç çıktısı 64K'ya yaklaşabiliyor, yerelde Ollama 16K'yı sessizce kesiyordu.
KV cache'i dolduran şey de budur (eşzamanlı isteklerin bağlam uzunluğu). (3) Operatörün kurumlar arası asistan
sağlığı görünümü ve alarmı yoktu. (4) Kurum kısıtları yalnızca CLI'dan değişiyordu.

**Karar.**
1. **Konuşma geçmişi yalnızca portalde sunucuda** (göç 0022, `conversations` + `conversation_messages`). API ve
   gömülü pencere OpenAI uyumlu ve durumsuz kalır: müşteri uygulamasının son kullanıcı verisi bizde birikmez.
   Konuşmayı yalnızca sahibi görür (kurum yöneticisi dahil başkası 404; RLS kurumları, depo kullanıcıyı ayırır);
   içerik `hisar_ro`'ya kapalı, loglanmaz; soru + cevap yalnızca başarıda yazılır; kullanıcı/asistan/koleksiyon
   silinince CASCADE; kişi kendisi silebilir (KVKK); saklama `conversation_retention_days` (90), konuşma başına
   `conversation_messages_max` (100). Koruma kuralı modele giden metni maskeler; saklanan metin kullanıcının
   yazdığıdır (kendi verisi, kendi veri merkezimizde) — süre ve silme hakkı bunun içindir.
2. **Bağlam bütçesi, özet yok.** Model başına `context` models.toml'da (vLLM `--max-model-len` ve Ollama
   `num_ctx` buradan — tek kaynak). Girdi tavanı = min(context − çıktı tavanı − 1024, `request_input_tokens`);
   geçmiş `chat_history_tokens` (12K) penceresi; döngüde eski araç çıktıları kısaltılır; sığmazsa
   `context_too_long`. Özetleme (eski kısmı modele özetletmek) her N iletide ek model çağrısı ve maliyet demek;
   pencere çoğu iş sorusunda yeter, gerekirse sonra eklenir. Koşu özetine `context_tokens` / `history_dropped`.
3. **Operatör sağlığı + alarm.** `assistant_ops_health()` (göç 0023, hisar_ops, yalnızca sayılar) → konsolda
   Asistan sağlığı (eşik aşanlar önce; eşikler yapılandırmadan) ve kurum ayrıntısında kurum yöneticisinin raporu.
   agent-service metrikleri `hisar_assistant_runs_total{outcome,category,channel}` ve
   `hisar_assistant_run_seconds{channel}` — **kurum/asistan etiketi yok** (kardinalite); alarmlar
   `AssistantErrorRateHigh` (yalnızca bizim tarafımızdaki hatalar: model, zaman aşımı, iç, arama > %5) ve
   `AssistantLatencyHigh` (p95 > 30 sn); hangi kurum olduğu konsolda.
4. **Kurum kısıtları konsoldan** (`make limit-set`in web karşılığı, aynı `LimitsService` kuralları: tek seferde
   en çok 2×, gerekçe zorunlu, denetim kaydı; `team_*` LiteLLM'e de yazılır). Token kısıtları model bağlamını
   aşamaz. **Konsoldan değişmeyenler:** platform varsayılanı (limits.toml, herkesi etkiler — kod incelemesi) ve
   model bağlamı (models.toml — GPU'da vLLM yeniden başlatılır, VRAM/KV hesabı değişir; ops-api'nin GPU'ya
   erişimi yok, olmamalı). Asistan başına VRAM sınırı yok: önbellek ortak; kurumu sınırlayan eşzamanlılık,
   tur, çıktı ve girdi tavanları, dakikalık token/istek ve bütçedir.

**Sonuç ve sınırlar.** Token sayısı tahmin (~3 karakter/token); kesin bekçi vLLM. Konuşma geçmişi yalnızca asistan
ve koleksiyon sohbetinde; taslak deneme (kaydedilmemiş ayar) ve playground düz modeli saklanmaz.

## ADR-033 — Asistan istatistiği ve k-anonim soru konuları (kurum açar)

**Sorun.** Kurum yöneticisi asistan başına ayrıntı istiyor: kullanım, sağlık, son kalite skoru ve "en çok ne
soruluyor". Son madde, çalışanların sorularını yöneticiye göstermek demek — KVKK açısından çalışan izleme.

**Karar.**
1. **Asistan istatistiği** (owner/admin; üye görmez): `GET /assistants/{id}/insights` — LiteLLM asistan etiketiyle
   gün gün kullanım (kurum fiyatıyla), koşu özetinden sağlık (ADR-031, asistana süzülü), son 5 değerlendirme
   (geçen/toplam; taslak denemesi hariç), bağlı sistemler ve son hatalar. Portal: Asistanlar › İstatistik.
2. **Soru konuları — kişi değil konu, varsayılan kapalı.** Kurum SAHİBİ açar (açarken aydınlatma uyarısı; portal
   sohbetinde çalışana not). Açıkken portal sorusu, kurumun koruma ayarından bağımsız olarak paketteki bütün
   kişisel veri desenleri + kurum kuralları MASKE kipinde uygulanarak saklanır (`assistant_questions`, ≤ 1000 kr,
   30 gün); kişi yalnızca kurum tuzlu özetle (farklı kişi sayımı için) — kimin sorduğu hiçbir uçta yok.
3. **Gece işi** (ingest-worker 03:15): eskiyenleri siler, maskeli sorulara sistem anahtarıyla gömme (indeksleme gibi
   platform maliyeti), asistan başına pgvector kosinüs komşuluğuyla açgözlü kümeleme (benzerlik ≥ 0,80, en son
   1000 soru), **en az k = 5 farklı kişinin** sorduğu konular yazılır (ilk 20). Konu başlığı kümenin tohum
   sorusudur (maskeli); "bulamadım" sayısı doküman eksiğini gösterir. numpy yok — benzerlik veritabanında.
4. Kapatınca saklanan sorular ve konular hemen silinir; yeniden açınca yeni tuz (eski sayımlarla bağ yok).

**Sonuç ve sınırlar.** Yalnızca portal sohbeti (çalışan); API ve gömülü pencere soruları bu kapsamda değil.
Maskeleme desen tabanlıdır: desene uymayan kişisel veri (ör. serbest metinde ad) maskelenmez — k-anonimlik ve kısa
saklama bu yüzden ayrıca vardır. Tohum soru tek kişinin ifadesidir ama ancak k kişi benzerini sorduysa görünür.


## ADR-034 — Kurum SSO'su: sihirbaz + DNS kanıtı + operatör onayı

> **Değişti → ADR-092** (kurum SSO'su kurum realm'inde; DNS kanıtı dnspython'la).

**Sorun.** Kurumlar çalışanlarının kendi kimlik sağlayıcısıyla (Entra ID, AD FS, Google Workspace, Okta) girmesini
istiyor; rol ve gruplar elle verilmek yerine sağlayıcıdan gelsin. Her kuruma AD FS zorunlu değil: çoğu küçük kurum
davet + parolayla yetinir. Kurulum operatörün elle Keycloak'a girmesini gerektirmemeli, ama Keycloak realm
ayarı müşterinin tek başına değiştirebileceği bir şey de olmamalı.

**Karar.**
1. **İsteğe bağlı, kurum başına bir bağlantı.** Davet + parola girişi her zaman sürer; SSO yanında açılır.
2. **Sihirbaz (portal, yalnızca owner):** sağlayıcı + protokol (OIDC ya da SAML) → bizim taraf (yönlendirme adresi,
   SAML varlık kimliği ve meta verisi) kopyalanır → sağlayıcının meta veri adresi, OIDC istemci kimliği/sırrı,
   kurumun e-posta alanı. Admin görür ve grup eşler; üye görmez. portal-api Keycloak'a DOKUNMAZ (yönetim sırrı yok).
3. **Alan adı DNS ile kanıtlanır:** `_hisar-sso.<alan>` TXT `hisar-sso=<rastgele>`. Herkese açık posta alanları
   (gmail.com …) reddedilir; alan kurumlar arasında tekil. Kanıt olmadan bir kurum başkasının alanını sahiplenip o
   alandaki girişleri kendi sağlayıcısına yönlendirebilirdi. Sorgu standart kütüphaneyle (UDP, kesikse TCP) — yeni
   bağımlılık yok.
4. **Operatör onayı (ops konsolu › SSO onayları):** ops-api, Keycloak'ın meta veri okumasıyla (`import-config`)
   sağlayıcıyı `sso-<kurum>` adıyla kurar, kurumun organizasyonuna alanıyla bağlar (alan doğrulanmış, e-posta
   eşleşince yönlendir), e-posta ve grup taleplerini kullanıcı özniteliğine eşler. Meta veri adresi https ve genel
   adres olmalı (Keycloak iç ağa istek atmasın; kayıtta ve onayda yeniden denetlenir). `hisar-admin` servis hesabına
   `manage-identity-providers` eklendi (yalnızca ops-api / CLI).
5. **Sır kısa ömürlü:** OIDC istemci sırrı yalnızca onay beklerken veritabanında (RLS, `hisar_ro`'ya kapalı), hiçbir
   uçta dönmez; onay ya da retle silinir — sonra yalnızca Keycloak'ta.
6. **Girişte kurum seçimi yalnızca Keycloak'ın notundan:** portal token'ına `identity_provider` (oturum notu) ve
   `idp_groups` eklenir. Dış sağlayıcının hiçbir talebi kurum seçtirmez. Not `sso-<kurum>` ise: bağlantı canlı ve
   açık, e-posta alanı kurumun doğrulanmış alanı, kişi başka kurumun üyesi değil, kullanıcı sınırı dolmamış → ilk
   girişte `member` olarak eklenir; eşleme tanımlıysa grupları her girişte sağlayıcıdan (`sağlayıcı grubu → hisar
   grubu`) gelir. Rol hiçbir zaman sağlayıcıdan gelmez (owner/admin portalda verilir).
7. **Değişiklik ve kapatma:** canlı bağlantı yeni istek onaylanana kadar eski ayarla çalışır (`live_draft`,
   `live_pending`). Sahip kapatırsa sağlayıcıdan gelen girişler kuruma bağlanmaz (Keycloak kaydı durur); kaldırmayı
   operatör yapar.

**Neden SCIM değil (şimdilik).** Girişte eşitleme (JIT) ayrılan çalışanı hemen kapatmaz: sağlayıcıda kapatılan
hesap yeni oturum açamaz, ama açık portal oturumu süresince (en çok bir gün) sürer ve kullanıcı satırı kalır. SCIM
ile hesap kapatma ilk kurumsal talepte eklenecek.

**Sonuç ve sınırlar.** Keycloak kendi kayıtlı sertifikasıyla imza denetler; sağlayıcı anahtar değiştirirse OIDC
JWKS'ten kendiliğinden, SAML'da meta veri yeniden onayla güncellenir. "Yalnızca SSO" zorunluluğu (parolayı kapatma)
yok — ilk talepte organizasyon düzeyinde eklenir. Yerelde deneme: `sso-deneme` realm'i, `SSO_DEV_HOSTS` /
`SSO_DEV_DOMAINS` (sunucuda boş).

## ADR-035 — Üretimde dış erişim: TLS Traefik'te, Let's Encrypt, öndeki WAF, operatör konsolu VPN'siz

**Sorun.** Yığın internete açılacak (portal, API, Keycloak girişi, operatör konsolu). Bugüne dek yalnızca
127.0.0.1'de düz HTTP çalışıyordu: dış adresler `http://<ad>:<port>` olarak sabit, Keycloak geliştirme kipinde,
çerezler Secure değil. Uygulama sunucusunun önünde kurumun WAF / yük dengeleyicisi var.

**Karar.**
1. **Tek giriş Traefik**, 80 ve 443. 80 yalnızca 443'e yönlendirir ve Let's Encrypt HTTP-01 doğrulamasını yanıtlar.
   Sertifikayı Traefik alır ve yeniler (`le` çözücüsü; önce staging, sonra production — hız sınırına takılmamak
   için). Üretim statik ayarı `traefik.prod.yml.tmpl`'den `make traefik-config` ile `.env`'den üretilir; yerel
   `traefik.yml` aynen kalır, yönlendirmeler (`dynamic.yml`) iki kipte ortak (`TRAEFIK_ENTRYPOINT`).
2. **Dört ad:** `hisarportal.` (portal), `hisarapi.` (OpenAI uyumlu API + gömme), `hisargiris.` (Keycloak:
   yalnızca `hisar` / `hisar-ops` realm sayfaları; `/admin` ve `master` kapalı), `hisarops.` (operatör konsolu).
   Dış adresler `*_ORIGIN` ve `KC_HOSTNAME`'den; e-posta bağlantıları, Keycloak dönüş adresleri, gömme bunlarla.
3. **Öndeki WAF / LB'ye güven açıkça verilir** (`TRUSTED_PROXY_IPS`, `TRUSTED_PROXY_MODE`): L7 WAF için
   `X-Forwarded-For`, L4 geçiş için PROXY protokolü — yalnızca bu adreslerden. Hız sınırları ve IP izin listesi
   istemcinin gerçek adresine dayanır; liste boşsa hiçbir başlığa güvenilmez. Keycloak da istemci adresini
   yalnızca Traefik'in sabit adresinden gelen başlıktan alır (`sslRequired=external`).
4. **Keycloak üretim kipi** (`KC_COMMAND=start`), düz HTTP dinler; TLS Traefik'te biter.
5. **Operatör konsolu VPN'siz.** Gerekçe: operatörler dışarıdan da onay vermeli. Koruma: ayrı realm, parola +
   TOTP zorunlu (token'da `amr` denetlenir), hesap başına 5 hatada kilit, oturum 1 saat boşta / 8 saat en çok,
   SameSite=Strict + CSRF, girişte IP başına hız sınırı; operatör realm'indeki başarısız girişlere düşük eşikli
   alarm (`OperatorLoginFailure`). IP izin listesi mekanizması (`OPS_ALLOWED_IPS`) durur: gerekirse daraltılır.
   Konsoldaki araç bağlantıları (Grafana, LiteLLM, Langfuse, Keycloak yönetimi) dışarı AÇILMAZ — yalnızca iç ağ.
6. **Sunucu güvenlik duvarı `DOCKER-USER` zincirinde** (`infra/host/docker-firewall.sh`): Docker'ın yayımladığı
   portları ufw süzmez. Uygulama sunucusunda 80/443 yalnızca WAF/LB'den, 3100 (Loki) yalnızca GPU'dan; GPU
   sunucusunda model ve izleme portları yalnızca uygulama sunucusundan. Kurallar Docker'ın çevirisinden önceki
   porta (`ctorigdstport`) ve yalnızca dış arayüze uygulanır; açılışta systemd ile yeniden kurulur.
7. **`make up` üretim ayarlarını zorlar** (`env_secrets.py`, `HISAR_ENV=staging|prod`): https adresleri, Secure
   çerezler, Traefik üretim ayarı, Keycloak `start`, `ACME_EMAIL`, `BACKUP_PASSPHRASE`, SMTP TLS, `dev` profili
   ve geliştirme kaçışları (`MCP_DEV_HOSTS`, `SSO_DEV_*`) kapalı. `local` ve `test` (VLAN'da TLS'siz deneme) serbest.

**Sonuç ve sınırlar.** WAF TLS'i kendisi sonlandırıyorsa dış sertifika WAF'tadır; Traefik'in Let's Encrypt
sertifikası WAF ile sunucu arasında kalır ve HTTP-01 için WAF'ın `/.well-known/acme-challenge/` isteklerini
80'den Traefik'e geçirmesi gerekir. Bu ADR yazılırken Loki'deki `LoginFailureSpike` kuralının hiç tetiklenmediği
bulundu (ham JSON satırındaki `\"` LogQL'de çift tırnakla kaçış sayılıyordu); kural ve Grafana paneli ham dizeyle
düzeltildi.

**Ek (VS, 2026-12-07).** GPU sunucusunda aynı zincir model konteynerlerinin köprüsünden (`hisar-models`) dışarı yeni
bağlantıyı da düşürür (Q4 uzak kodu, GD TN3). Yanıtlar `ESTABLISHED` kuralıyla geçer. Model konteynerleri ayrıca
`cap_drop: [ALL]`, `no-new-privileges` ve dış çözücüsüz (`dns: 127.0.0.1`). Docker iç ağı (`internal: true`)
yayımlanan portu kapattığı için seçilmedi. Plan `docs/planlar/VS.md`, kayıt `docs/denetim/2026-12-07-vs-tasarim.md`.

## ADR-036 — Kendini iyileştiren döngü: geri bildirim, değerlendirme adayı, eksik bilgi

**Sorun.** Asistan kalitesinin verisi toplanıyor (koşu özeti, "bulamadım", soru konuları, değerlendirme) ama döngü
kapalı değil: kullanıcının cevabı beğenip beğenmediği bilinmiyor, kötü cevaplar ölçüme dönüşmüyor, bulunamayan
konular kuruma "şunu yükleyin" diye dönmüyor. Öte yandan sohbetler yalnızca sahibine görünür (ADR-032): yönetici
çalışanın sohbetini okuyamaz.

**Karar.**
1. **Geri bildirim** (`message_feedback`): kullanıcı kendi konuşmasındaki asistan cevabına 👍/👎 verir; 👎'de
   neden (yanlış, eksik, kaynak, alakasız, diğer) ve isteğe bağlı not. Yöneticiye varsayılan olarak **yalnızca
   sayı** gider (asistan istatistiği › Memnuniyet).
2. **Açık paylaşım**: kullanıcı o geri bildirimde "yöneticiyle paylaş" derse soru + cevap, soru konularındaki gibi
   koruma paketinin bütün desenleri + kurum kuralları MASKE kipinde uygulanarak saklanır (ADR-033 deseni). Maskeleme
   paketi yoksa paylaşım kapanır. Yalnızca asistan sohbetinde (koleksiyon sohbetinin değerlendirme seti yok).
3. **Değerlendirme adayı**: paylaşılan geri bildirim, asistanın değerlendirme panelinde "Adaylar" olur. Yönetici
   doğru cevabı yazıp sete ekler (👍 için cevap ön doldurulur) ya da yoksayar; sonraki koşu düzelmeyi ölçer (ADR-024).
4. **Eksik bilgi**: "bulamadım" oranı (ADR-031), "eksik" nedenli 👎 ve açıksa bulunamayan konular (ADR-033) tek
   bölümde; kuruma doküman yükleme çağrısı. Yeni gece işi yok.
5. **Saklama**: geri bildirim iletiye bağlı; konuşma silinince (kişi ya da saklama süresi) paylaşılan içerik de
   silinir; kişi geri çekebilir. Sete eklenen metin yöneticinin düzelttiği hâliyle `eval_cases`'te kalır.
   **Ayrı bir süre sınırı şimdilik yok (bilinçli karar, 2026-10-09):** paylaşılan içerik konuşma durdukça saklanır.
   Gerekirse `FEEDBACK_RETENTION_DAYS` (ör. 180) ile ingest-worker süpürücüsüne eklenir (ADR-031 deseni);
   KVKK saklama politikası netleşince yeniden ele alınacak (docs/09 açık işler).
6. Sohbet cevabı kaydedilen iletinin sırasını döner (`message_seq`); geri bildirim bununla verilir (başarısız
   sorularda ekran ile sunucu sırası ayrışmasın).

7. **Operatör**: kurumlar arası asistan sağlığında 👍 / 👎 sayısı ve memnuniyet oranı (`assistant_ops_health`,
   göç 0027); neden, not ve içerik dönmez.
8. **Yeniden ölçüm**: aday sete eklenince Adaylar sekmesinde "Şimdi değerlendir" kısayolu çıkar.

**Sonuç ve sınırlar.** Gömülü pencere ve API'de geri bildirim yok (oturumsuz / durumsuz). Maskeleme desen tabanlıdır;
serbest metindeki ad gibi desene uymayan kişisel veri maskelenmez — bu yüzden paylaşım açık rızayla ve tek tek.


## ADR-037 — Sohbet ekranı ve yerleşik genel asistan

**Sorun.** Çalışanın günlük sohbeti (yazı, özet, genel soru) Playground'un "model" modunda kalmıştı: saklanmıyor,
geçmişi ve geri bildirimi yok; çağrı LiteLLM'e doğrudan gidiyor, asistan ölçülerine (koşu özeti, kullanım etiketi)
girmiyor. Playground aslında yöneticinin test aracı; iki farklı kişinin iki farklı işi tek ekranda karışmıştı.

**Karar.**
1. **Sohbet ekranı** (herkes): solda kişinin bütün konuşmaları, üstte "kiminle" seçimi (genel asistan + kurumun
   asistanları). Üyeler girişte doğrudan Sohbet'e düşer; Panel ve Playground yalnızca yöneticiye.
2. **Genel asistan kodda yerleşik** (`genel-asistan`), `assistants` tablosunda satır değil: asistan kotasını
   yemez, yönetici silemez, slug ayrılmış. Dokümansız; araç yalnızca `calculate`; **kaynak koruması kapalı**
   (doküman iddiası yok; kuruma özgü bilgiyi bilmediğini söyler). Gömülü pencerede yok.
3. **Kurum ayarı** `tenant_general_assistant` (satır yoksa açık, talimatsız): owner/admin kapatır ve talimat
   ekler. Talimat temel talimatın **ardına** eklenir, yerine geçmez. agent-service ayarı kendisi okur (RLS);
   portaldan meta veriyle taşınmaz. Kapalıysa portal ve agent-service 403 `general_assistant_disabled`.
4. Konuşma hedefi `general` (göç 0028): geçmiş, sahiplik (ADR-032), silme aynı. Geri bildirim var, **paylaşım
   yok** (değerlendirme seti yok). Koşu özeti `genel-asistan` slug'ıyla: kurum Analitik'te ve operatör sağlıkta
   görür. Soru konuları (ADR-033) bu sürümde toplanmaz.
5. Sohbette anlık dosya ekleme bu sürümde yok (sonraki iş).

**Sonuç.** Playground'un model modu yöneticinin "modeli dene + kodu al" aracı olarak kalır. Genel asistanın
cevabı kurum dokümanına dayanmaz; yanlış bilgi riski ekranda ve talimatta açıkça söylenir.

**Ek (UX1, 2026-10-16, TL).** Playground'un model modu kalktı (ön yüz ve `/playground/chat[/stream]` uçları): sohbet
için genel asistan, düz model için API'de `/v1/chat/completions` yeterli; iki yol gereksizdi. Playground yalnızca
yayındaki asistanın denemesidir; `GET /playground/models` (model adları, başlangıç kılavuzu) kalır.

**Ek (GY, 2026-12-18, TL: "Uygundur").** Madde 2 ("dokümansız; araç yalnızca `calculate`"), madde 3
("owner/admin kapatır") ve madde 5 değişir. Genel asistan, kurumun açtığı yeteneklerle çalışır:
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
   - Arama kipi başlangıçta `auto`: ön arama yok, model araçla karar verir (genel sohbet iletilerinin çoğu belge
     istemez). Sunucu ölçümü eşiği geçmezse aşağıdaki geri dönüş koşulu işler.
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
   tanımla (hesap aracı; plan modu ADR-109 madde 10) çalıştırır. Gömülü pencere ve telefonda genel asistan yoktur
   (değişmedi).

*Reddedilenler.*
- Arama kipi `always`: selamda bile her ilk turda arar.
- Arama kipi `routed`: başlangıçta reddedildi; her ilk turda ek bir model çağrısı yapar ve düşünme kipinin kapalı
  olmasına bağlıdır. Geri dönüş seçeneği olarak duruyor.
- `require_sources=True`: genel bilgi cevabını "bulunamadı" ile değiştirir, akışta tutma kuralı aramasız bütün
  cevapları tek parça yapar.
- Bağ için `uuid[]` sütun ya da JSONB: olayla temizlik ve yetim bağ göstergesi için ayrı tablo deseni zaten var.
- Knowledge'a FK: ADR-060.
- Anahtarlar için `limits.toml` ya da JSONB: bunlar sayısal kısıt değil, tipli ürün ayarıdır.
- Mevcut kurumlara kapalı satır yazmak (K1 alternatifi): TL açık başlamayı seçti.
- Bütün yetenekleri tek anahtarla açmak: kurum her yeteneği ayrı karar verir.
- TodoListMiddleware'in `write_todos`'unu (PY öncesi) genel sohbete bağlamak: çağrı başına yaklaşık 2 bin jeton (K2).
  Genel sohbette planlama ADR-109'un plan moduyla gelir (madde 10).

*Geri dönüş.*
- **(A) Model aramadan cevap veriyor.** Sunucu ölçümünde (`make eval-retrieval`, `general` profili, eşikler
  ai-quality kaydında) arama oranı ya da doğruluk eşiğin altında kalır ve talimatın bir düzeltmesi yetmezse,
  ai-quality `routed`'a geçişi önerir. Geçiş TL onayıyla ve bu ekin düzeltmesiyle yapılır.
- **(B) Boş ya da ilgisiz arama sonrası uydurma.** Uydurma eşiği geçilmezse kip kendiliğinden değişmez. TL'ye
  seçenek sunulur: (1) kaynak koruması açık, (2) düşük sıcaklık, (3) genel sohbette belge araması kapalı.
- **Genel sohbetin yetenekleri bütünüyle geri alınabilir.** Kurum anahtarları kapatılınca genel asistan bu ekten
  önceki tanıma döner; belge kapalıyken talimat bugünkü metinle aynıdır.

*Sonuç.* Genel asistan artık kurum belgesine dayanabilir. Yanlış bilgi riski ekranda ve talimatta söylenmeye devam
eder; arama kipi ve uydurma oranı sunucuda ölçülür. Sandbox kapasitesi bütün çalışanlarla paylaşılır. Ham ek, dosya
ekleme kapalıyken de bugünkü gibi 24 saat saklanır ama kullanılmaz.

**Ek düzeltmesi (GY adım 9, 2026-12-19, TL: "K4 & K5 için iki önerinde uygundur").** Madde 1'deki grafik ve sunum anahtarlarının
karşılığı: grafik, `chart` biçim skill'idir (araç değil); sunum, `create_presentation` aracı ve `presentation`
skill'idir. Sunum, kurumun sunum anahtarı (ADR-108 GY eki, `presentations_allowed`) da açıkken verilir; web
araması (madde 5) ile aynı kural.
Reddedilenlerdeki "Anahtarlar için `limits.toml` ya da JSONB" maddesi genel sohbetin yetenek anahtarları
içindir; kurumun bütün asistanlarını kapsayan tek bayrak kısıt mekanizmasıdır (ADR-107 emsali, ADR-108 GY eki).

**Ek düzeltmesi (AHD, 2026-12-28, ADR-111).** `routed` kipi kalktı. Geri dönüş (A)'daki "ai-quality `routed`'a geçişi
önerir" seçeneği düşer: model aramadan cevap veriyorsa ve talimat düzeltmesi yetmezse sonuç TL'ye gider, kip
kendiliğinden değişmez ve yeni bir ön karar eklenmez. Reddedilenlerdeki `routed` maddesinin "geri dönüş seçeneği
olarak duruyor" cümlesi geçersizdir.

**Ek düzeltmesi (AHD2, 2026-12-28, ADR-111 Ek 1).** Yerleşik genel asistanın temel talimatında kimlik, üslup, dil ve
davranış öğüdü yoktur; kimliği kurum yazar. Kalan: belge yoksa "erişimin yok" olgusu, belge varsa `[n]` atıf biçimi,
bellek açıksa notların kurum bilgisi kaynağı olmadığı. Madde 2'deki "kuruma özgü bilgiyi bilmediğini söyler" ile GY
ekindeki "talimat kuruma özgü soruda önce aramayı ister" geçersizdir; ne zaman aranacağı aracın tarifindedir.
"Uydurma" kuralı kurumun talimat alanındaki varsayılan metindedir; kurum değiştirebilir ya da silebilir.

**Ek düzeltmesi (GRF, 2026-12-28, ADR-111).** GY adım 9 ekindeki "grafik, `chart` biçim skill'idir" geçersizdir: `chart`
görev skill'idir, yönergesi talimata girmez, `read_skill` ile gerektiğinde yüklenir. Tarifinde ürün ve blok adı
geçmez. `hisar-chart` blok adı değişmez.

**Ek düzeltmesi (IKK, 2026-12-29).** Genel asistanın adını ve simgesini kurum verir (`name`, `avatar`); verilmemişse ekranda
"Genel asistan" ve varsayılan simge görünür. Yeni kurumda portal, ad ve kimlik yazılana kadar kurulum ekranındadır
(`setup_state`). Bu bir ekran akışıdır, yetki sınırı değildir. Kurulum ekranı ve kilit API'yi, gömülü sohbeti ve sesli
görüşmeyi etkilemez; yazılan kimlik ve üslup ise genel asistanın kullanıldığı her yerde geçerlidir. Kimlik ve üslup
önerileri formda durur; talimata yalnız kurumun kaydettiği metin yazılır, kod modele ad ya da kimlik eklemez.

## ADR-038 — Sohbete dosya ekleme; memnuniyet her asistanda

> **Değişti → ADR-042** (ham ek kod çalıştırma için 24 saat saklanır).

**Sorun.** (1) Çalışan Sohbet'te "şu PDF'i özetle / bu sözleşmeyi yönetmelikle karşılaştır" diyemiyor; dokümanı
koleksiyona yüklemek hem yetki (yalnızca yönetici) hem de kalıcılık açısından bu iş için yanlış yer. (2) Genel
asistanın ve koleksiyon sohbetinin 👍/👎'ı hiçbir sayımda görünmüyordu (sayım `assistants` tablosuna bağlıydı).

**Karar.**
1. **Ham dosya saklanmaz.** Yüklemede dosya tanınır (uzantı + imza), zip bombası denetlenir, metin çıkarılır
   (ingest ile aynı ayrıştırıcılar — `hisar_core/documents/parsers`'a taşındı; OCR yok) ve
   `conversation_attachments`'a yazılır. Gönderilince soru iletisine bağlanır; konuşmayla birlikte silinir
   (kişi, saklama süresi). Gönderilmemiş ek 24 saatte süpürülür. Yalnızca sahibi görür; hisar_ro'ya kapalı.
2. **Konuşmanın bütün ekleri her soruda modele gider** (takip soruları dosyayı görür). Portal metni
   `metadata.attachments` ile geçirir; agent-service bunu **yalnızca portal sohbet anahtarından** kabul eder,
   son sorudan önce ayrı kullanıcı iletisi olarak koyar (koruma kuralları pre_call'da tarar; ön arama yine
   soruyla) ve modelin bağlamına sığacak kadar kırpar (`metadata.attachments.truncated`).
3. Ek varken cevap **dayanaklı sayılır**: kaynak koruması (`require_sources`) cevabı "bulunamadı" ile
   değiştirmez; doküman araması asistanda yine çalışır.
4. Sınırlar kısıtlardan: `chat_attachment_max_bytes` (10 MB), `chat_attachments_per_message` (3),
   `chat_attachment_chars` (60 000; konuşma toplamı → `attachment_budget_full`), `chat_attachments_per_hour` (30).
5. **Memnuniyet**: geri bildirim koşu özetindeki slug'a sayılır — asistan → slug'ı, koleksiyon sohbeti →
   `dokuman-asistani`, genel → `genel-asistan`. Kurum raporu (`liked`, `disliked`) ve operatör fonksiyonu
   (göç 0029) aynı eşlemeyi kullanır.

**Sonuç ve sınırlar.** Taranmış PDF okunmaz (OCR sonraki iş). Büyük dosyada model dosyanın yalnızca başını
görebilir; kırpma kullanıcıya söylenir. API ve gömülü pencerede ek yok.

**Ek (GY, 2026-12-18).** Madde 2 ("konuşmanın bütün ekleri her soruda modele gider") genel sohbette kurumun dosya
ekleme anahtarına bağlıdır: anahtar kapalıyken yeni ek bağlanmaz, önceki ekler de modele ve sandbox'a gitmez
(silinmez; ADR-037 GY eki).

**Ek (GR, 2026-12-20; TL: "Gr ekleri uygundur."): sohbette resim.** Sohbet eki PNG, JPEG ya da WebP resim olabilir. Yükleme ucu hedef asistanı
bilmez: yüklemede biçim ve kurum anahtarı denetlenir, modelin resmi görüp görmediği gönderimde (agent-service, 422
`image_input_unsupported`) ve ekranda denetlenir. Resim `hisar_core.images` ile biçim izin listesiyle açılır, ilk
karesi alınır, yönü düzeltilir, `max_side`'a küçültülür ve meta verisiz WebP'ye yeniden kodlanır; metin çıkarılmaz.
Resim conversations modülünün `conversations` kovasında `images/<kurum>/<kişi>/<ek>` anahtarıyla saklanır; anahtar
sunucuda üretilir. Portal-api yazar ve siler, agent-service ile runs-worker yalnızca okur, ingest-worker süpürür;
her biri ayrı nesne deposu kullanıcısıyla, sandbox kurulumundan bağımsız. Resim konuşmayla aynı süre durur (TL
2026-12-19, K6, K8): konuşma silinince (tek tek, toplu, asistan ya da koleksiyon silinince, saklama süresiyle) ve
kişi kurumdan çıkarılınca (`platform.user_removed`) olayla silinir; emniyet ağı olarak süpürücü
`conversation_retention_days` + 1 günden eski nesneyi, satırı olmayan nesneyi ve kurum dizininde olmayan kurumun
önekini (K9; dizin boş ya da okunamazsa silmez) siler. Resim her turda ek iletisinin içinde modele gider; checkpoint'te, koşu kaydında ve iş kuyruğu
girdisinde bayt değil başvuru durur, bayt yalnızca ana model çağrısında ara katmanda eklenir. Görmesiz model, yedek
model, ön karar, özet, alt görev ve alt asistan resmin yerine adını alır. Asistan API'sinde yalnızca
`/v1/chat/completions` (TL K5) kullanıcı iletisi metin ve `data:` resim parçası taşıyabilir; resim aynı temizlemeden
geçer, istek süresince bellektedir, saklanmaz. `/v1/runs`, Agent Protocol ve gömülü sohbet metin kalır. İçerik
loglanmaz. Reddedilenler: sandbox ham ek deposu (24 saat, sandbox kurulumuna bağlı, konuşmayla silinmez); baytın
checkpoint'te tutulması; yeni tablo. Geri dönüş: kurum anahtarı varsayılanı 0 yapılır ya da ek düğmesinin resim
kabulü kaldırılır; saklı resimler süpürücüyle konuşma saklama süresinde biter. Plan `docs/planlar/GR.md`, kayıt
`docs/denetim/2026-12-19-gr.md`.

## ADR-039 — Asistan avatarı ve asistanlara özgü kart görseli

**Sorun.** Asistan kartları koleksiyon kartlarıyla aynı manzara görselini taşıyordu; ikisi ayırt edilmiyordu.
Sohbette cevabın hangi asistandan geldiği yalnızca yazıyla belliydi. Kurumlar asistanlarına kendi kimliğini
vermek istiyor; ama kullanıcı bir yapay zekâyla konuştuğunu her zaman bilmeli.

**Karar.**
1. **40 hazır YZ avatarı** kodda üretilir (10 YZ ikonu × 4 kurumsal ton; biçim tona bağlı). Dışarıdan görsel
   yok, telif yok. Liste ön yüzde `src/lib/avatar-presets.json`, backend'de `domain/avatar.py`; test ikisini
   karşılaştırır. Avatar seçilmemişse addan türetilen sabit hazır avatar; yerleşikler sabit.
   **Kısmen değişti → ADR-037 IKK eki:** genel asistanın simgesini kurum seçebilir; seçilmemişse varsayılan kalır.
2. **Yüklenen avatar:**
   - Kabul: PNG / JPEG / WebP, ≤ 1 MB, ≥ 256×256, en / boy ≤ 1,25. SVG ve GIF reddedilir (betik, animasyon).
   - Sunucu Pillow ile açar (piksel sınırı), ortadan kare kırpar, **256×256 WebP'ye yeniden kodlar**. Meta veri
     yazılmaz.
   - `assistant_avatars`'ta saklanır (≤ 64 KB, RLS, asistanla CASCADE). Kurumun herkesi görür, owner/admin
     değiştirir.
   - Görsel `GET /assistants/{id}/avatar.webp` ile ETag'li sunulur.
3. **Yapay zekâ olduğu:** hazır avatarların hepsi YZ ikonu taşır; erişilebilir ad her zaman "<ad> (yapay zekâ
   asistanı)". Avatar köşesindeki görünür "YZ" rozeti kullanıcı isteğiyle kaldırıldı (2026-10-09).
4. Asistan kartı görseli düğüm / ağ deseni (`AssistantArt`); koleksiyonlar manzarada kalır.
5. Avatar şuralarda görünür: sohbet cevap başlığı, Sohbet seçicisi, Playground, asistan formu, Analitik ve
   **gömülü pencere**.
6. **Gömülü pencere** ön yüzün çizicisini taşımaz: sunucu oturum bilgisinde avatarı data URL olarak verir.
   - Hazır avatar sunucuda SVG çizilir (lucide ikonları, ISC).
   - Yüklenen görsel WebP olarak gider.
   - Pencere yalnızca bu iki biçimi kabul eder.
   - Varsayılan avatar seçimi ön yüzle aynı karma (test iki tarafı da denetler).

## ADR-040 — Onaylı yazma: MCP yazma araçları kullanıcı onayıyla (insan döngüde)

> **Değişti → ADR-044** (yeni tur yerine kesintili çalıştırma (interrupt)).

**Sorun.** Kurumlar asistanın bağlı sistemlerde iş yapmasını istiyor (Jira'da kayıt açmak, yorum yazmak, izin
talebi oluşturmak). ANAYASA §7.8 ve ADR-021 madde 5 yazma araçlarını "onay akışı gelene kadar" kapalı tutuyordu.
Modelin kendi kararıyla dış sistemde değişiklik yapması kabul edilemez: yanlış alan, yanlış kayıt, ya da istem
enjeksiyonuyla (doküman ya da araç çıktısındaki talimat) istenmeyen işlem.

**Karar.**
1. **İki kapı.** Kurum MCP ekranında yazma aracını okuma listesinden ayrı açar (`mcp_connections.write_tools`).
   `destructiveHint: true` araçlar (silme vb.) hiç açılamaz. Asistan tanımında `mcp_write` (varsayılan kapalı)
   ayrıca açılır.
2. **Yalnızca portal sohbeti.** Yazma araçları modele yalnızca portal sohbet anahtarında, kimliği bilinen
   kullanıcıyla (anahtar metadata'sında `user`, master key yazar) ve kayıtlı asistanda verilir. API anahtarı,
   gömülü pencere, değerlendirme koşusu ve taslak denemede hiç verilmez: onay verecek doğrulanmış kişi yok,
   değerlendirme dış sisteme yazmamalı.
3. **Öner → onay → çalıştır.** Model yazma aracını çağırınca araç çalışmaz. `mcp_pending_actions` satırı yazılır
   (kullanıcı, asistan, bağlantı, araç, argümanlar, ömür `mcp_action_ttl_s` = 900 sn). Modele "işlem yapılmadı,
   onay bekliyor" sonucu gider. Yanıtta `metadata.pending_action` sohbette onay kartı olur (sistem, araç, alanlar,
   geri sayım, Onayla / Vazgeç). Koşu başına en çok bir bekleyen işlem.
4. **Karar yeni bir sohbet turudur** (`action: {id, decision}` → agent-service `metadata.hisar_action`, yalnızca
   portal anahtarından okunur). Satır kilitlenir: aynı kullanıcı + aynı asistan + süresi geçmemiş + bekleyen.
   Onaysa araç **müşterinin anahtarıyla** çalışır (ADR-009), retse çalışmaz. Sonuç modele araç çağrısı +
   sonucu olarak verilir, model kullanıcıya anlatır. Karar sonrası argümanlar satırdan silinir; durum kalır.
   İşlem en çok bir kez çalışır.
5. **Kaçak yollar kapalı.** LiteLLM `/mcp` ucu dışarı açık değil (Traefik). Düz model geçişinde `function` dışı
   araç türü reddedilir: LiteLLM'in `mcp` araç türü bağlı sistemleri müşteri anahtarıyla onaysız çalıştırırdı.
   Kiracı takımının LiteLLM izni yazma araçlarını içerir (ajan çalıştırabilsin); kapı agent-service'te.
6. **Denetim ve log.** `mcp.write_tools_changed`, `mcp.action_proposed`, `mcp.action_approved`,
   `mcp.action_rejected`: kim, hangi asistan, hangi sistemin hangi aracı. Argüman yok (ANAYASA §7.7). Araç girdisi ve
   çıktısı loglanmaz. `mcp_pending_actions` RLS + FORCE, hisar_ro okuyamaz.
7. **Kimlik türü `basic`** (Atlassian Cloud): sır `kullanıcı:anahtar`, LiteLLM base64'ler ve kendi şifrelemesiyle
   saklar. Atlassian Cloud kartı bu türle bağlanabilir (`https://mcp.atlassian.com/v2/mcp`, "Atlassian MCP 2"
   kapsamlı API anahtarı). Bulut kartı: veri dışarı çıkar, operatör onayı.

**Sınırlar.** Onay, kullanıcının gördüğü alanlara verilir; dış sistemin işlemi geri alınamayabilir (geri alma
3.3). Onay kartı konuşma geçmişinde argümanlarıyla saklanır (konuşma verisi, saklama süresi kurumun kısıtı).
Küçük yerel model yazma aracını bazen kendiliğinden çağırmaz, kullanıcıya sorar; açık istek gerekir (14B,
ölçüldü). Politika motoru (OPA) ve kural tabanlı otomatik onay ileride (3.3–3.4).

**Ek (2026-10-09).**
- **Bağlantı bağlamı** (`mcp_connections.context`, göç 0033): site adresi, varsayılan proje gibi bilgi asistan
  talimatına değil bağlantıya yazılır; bağlantıyı kullanan her asistanın talimatına eklenir, araçların istediği
  site / cloudId gibi değerler buradan alınır. Atlassian Cloud kartında zorunlu. `PATCH /mcp/connections/{id}`.
- **Kaynak koruması yalnızca doküman aracı olan asistanda.** Dokümansız (yalnızca bağlı sistem) asistanda
  "koleksiyon yok" sabit cevabı selamlaşmayı bile engelliyordu. Bağlı sisteme ulaşılamazsa talimata "uydurma,
  ulaşılamadığını söyle" notu eklenir.
- **Araç şemaları bağlam bütçesine sığdırılır:** bağlı sistem araç şemalarına girdi bütçesinin en çok yarısı;
  sığmayan araç o koşuda verilmez (`metadata.context.mcp_tools_dropped`). Araçlar penceresi her aracın yaklaşık
  token boyutunu ve seçilenlerin toplamını gösterir (Atlassian'ın 20 aracı ~20 bin token; yerel model 16K).
- **Bağlı sistemin hata metni gösterilir** (yalnızca portal sohbetinde): araç hata dönerse adımda kısa hata metni
  (`message`, ≤ 300) ve sohbette "Sistemin hatası: …". Gömülü pencere ve API'de yok (iç ayrıntı dış kullanıcıya
  gitmez, ADR-031); loglanmaz, koşu özetine yazılmaz. Model hata alınca tahmin yürütmez, hatayı söyler. Gömülü
  pencere bilmediği hata kodunda genel metin yerine sunucunun açıklamasını gösterir.
- **Kimlik hatası görünür, kimlik yenilenir.** LiteLLM sunucunun 401'ini boş araç listesi + `_meta.server_outcomes`
  ile bildiriyor (ölçüldü): arayüz "araç yok" diyordu. Artık `mcp_auth_failed`; onay ve araç listesi bu hatayla
  durur. Kimlik bilgisi bağlantı silinmeden yenilenir (`PUT …/credentials` → LiteLLM `PUT /v1/mcp/server`, 202).
  Yapıştırılan anahtar ve e-posta kırpılır.

**Ek (ARC, 2026-12-25; yazma izni sistem başına; plan `docs/planlar/ARC.md` sürüm 2 @ 1cfb66a4, kayıt
`docs/denetim/2026-12-25-arc.md`).** Karar 1'deki asistan anahtarı `mcp_write` bütün bağlı sistemleri birlikte
açıyordu. Yazma artık bağlı sistem başına seçilir.

- **Karar.** Tanıma `mcp_write_connections` eklenir. Alan yoksa (`None`) eski davranış sürer: `mcp_write` açıksa seçili
  bütün sistemler. Açık listede yalnızca listedeki ve seçili sistemler yazabilir. `mcp_write` kapalıysa küme her zaman
  boştur. İstekte alanın gelmemesi ya da `null` gelmesi "alan yok" demektir, "hepsi" demek değildir: kayıtlı liste
  korunur. Eski asistanda yazma iznine ya da sistem seçimine dokunulunca açık listeye geçilir, eklenen sistem kapalı
  başlar. Kümenin büyümesi dört göz için yazma genişlemesidir. Pazaryeri paketi ve şablon bu alanı taşımaz.
- **Onay, araç hâlâ açıksa geçerlidir.** Onay kararı gelince aracın açık yazma listesinde olduğu ve bağlantının öneriden
  önce kurulduğu yeniden denetlenir; değilse işlem `failed` olur, araç çalışmaz. Bu denetim MCP bağlantılarında da geçerlidir;
  plan, bellek ve tarayıcı onayına uygulanmaz.
- **Gerekçe.** Asistan bir sistemden yalnızca okurken ötekine yazabilmeli. Alanın sözlüğe yazılmaması eski asistanların
  davranışını ve parmak izini göç olmadan korur.
- **Reddedilenler.** Bütün tanımları göçle açık listeye çevirmek: yayın sürümleri değişmezdir, parmak izleri ve
  değerlendirme eşleşmeleri düşerdi. `null` değerini "hepsi" saymak: eski istemci izni sessizce genişletirdi.
- **Sınır.** Yeni alanı tanımayan eski sürüme dönülürse yalnızca `mcp_write` okunur ve daraltılmış izin genişler. Geri
  almadan önce docs/08'deki sorguyla açık listesi bütün sistemlerini kapsamayan asistanlar bulunur, yazmaları kapatılır.
- **Geri dönüş koşulu.** Yazması kapalı bir sistemin yazma aracının modele verildiği görülürse `mcp_write` o kurumda
  kapatılır ve sistem başına seçim düzeltilene kadar açılmaz.

TL: "uygundur maketi uçtan uca yap, kodla main ile birleştir. sabaha kadar bana sormadan tamamlayabilirsin. Sonunda
aldığın kararları yazarsın bakarız." (2026-12-25)

## ADR-041 — Ajan harness: LangChain Deep Agents üzerinde, politika middleware'de

> **Kısmen geçersiz — ANAYASA §14, ADR-055.** Deep Agents'ın araçlarını ve ara katmanlarını kapatıp kendi yürütücüsünü yazma kısmı geçersizdir (§6.1 Ç2); harness LangChain `create_agent` + kendi ara katmanlarımız üzerine taşınır.

**Sorun.** Ajan katmanı doküman asistanı için yazıldı; MCP ve onaylı yazma üstüne eklendi. Kaynak koruması, biçim
skill'leri, düzeltmesiz döngü, bağlamı dolduran araç şemaları ve yalnızca portalda onay, Jira gibi işlem
asistanlarında yanlış davranış üretti (docs/19 §1).

**Karar.** Hazır harness: **LangChain Deep Agents** (MIT; `create_agent` + middleware + LangGraph) — planlama,
`SKILL.md` skill'leri (aşamalı yükleme), alt ajan, interrupt + checkpointer, özetleme, araç seçimi, sandbox
arayüzü kutudan. Hisar'a özgü olan her şey middleware: kiracı / kimlik (müşterinin anahtarı, ADR-009), izin
politikası (kanal + asistan + kurum kuralı), doküman atıf denetimi (yalnızca doküman aracı kullanıldıysa), araç
sonucu sözleşmesi (`ok | bos | hata` + ipucu), olay akışı, koruma (ADR-019), koşu özeti (ADR-031). Talimat
katmanlı (harness / kurum / asistan / ortam / skill dizini). Onayda çalıştırma durur ve kaldığı yerden sürer.
Yeni bağımlılıklar: `deepagents`, `langchain` (sabit sürüm); `langchain-openai` H0'da gereksiz çıktı (model çağrısı kendi `ModelGateway` portumuzu saran `GatewayChatModel` ile), eklenmedi. docs/07'deki "LangChain model
sarmalayıcısı kullanılmaz" kararı kalkar; model çağrısı LiteLLM'e (OpenAI uyumlu) müşterinin anahtarıyla.

**Sonuç.** Geçiş aşamalı (docs/19 §9, H0–H7); H0 bugünkü davranışı Deep Agents üzerinde birebir korur.

**Ek (H1, 2026-10-10).** Talimat katmanlı ve sürümlü (`catalog/harness/system.md`); araç sonuçları
`[sonuç: N kayıt] / [sonuç: boş] / [hata]` etiketli, boş ve hatada katalog kartının ipucu; bağlı sistem adımının
girdisi ve kayıt sayısı kullanıcının kendi adımında (gömülü pencerede girdi yok); kurum talimatı
(`tenant_agent_settings`).
`/v1/chat/completions` hiçbir aşamada bozulmaz. Risk: çerçeve sürüm değişiklikleri — sürüm sabit, yükseltme
testlerle.

## ADR-042 — Yalıtılmış çalışma ortamı (sandbox): gVisor, aynı sunucuda süzgeçli Docker API

**Sorun.** Skill betikleri, veri dönüştürme ve dosya üretme kod çalıştırmayı gerektirir. Bulut sandbox'ları veri
dışarı çıkardığı için kullanılamaz; ayrı sunucu yok.

**Karar.** `sandbox-service` (Compose'ta ayrı konteyner) her çalıştırma için kısa ömürlü **gVisor (runsc)**
konteyneri açar: root değil, salt okunur kök, `tmpfs` çalışma alanı, `CapDrop=ALL`, seccomp, ağ yok, CPU / bellek
/ süre / disk / süreç sınırı (`limits.toml`), sabit sürümlü imaj, içeride hiçbir anahtar. Docker'a yalnızca
**süzgeçli vekil** (`sandbox-docker-api`, izlemedeki `docker-api` deseni) üzerinden erişir; vekil yalnızca
`hisar-sandbox` etiketli ve kısıtları taşıyan oluşturma isteklerini geçirir. Dosyalar çağrının yetkisiyle girer,
çıktılar kurumun nesne deposuna. Ağ gerekirse yalnızca çıkış vekilinden izinli adrese. Yerel macOS'ta gVisor yok:
yalnızca `SANDBOX_DEV_RUNC=1` ile runc + aynı kısıtlar ve "yalıtım zayıf" uyarısı; sunucuda yasak.

**Sonuç.** Tek sunucuda Docker soketi hiçbir uygulama servisine verilmez; vekil ana saldırı yüzeyi, testle
denetlenir. Ayrı makine gelince yalnızca adres değişir.

**Uygulama (H5, göç 0038).**
- **Vekil** (`infra/sandbox/docker-api`, nginx + njs): oluşturma gövdesi beyaz listede (bilinmeyen alan reddedilir):
  izinli imaj, `hisar-sandbox` etiketi, kök olmayan kullanıcı, `runsc` (yerelde bayrakla `runc`), `NetworkMode=none`,
  `CapDrop=ALL`, salt okunur kök, yalnızca `no-new-privileges`, tmpfs yalnızca `/workspace` ve `/tmp` (boyutlu),
  bellek / CPU / süreç tavanı, takas yok, `Init`. Kimliğe dayalı uçlar (başlat, exec, sil) önce etiketi denetler
  (`auth_request`, ham Docker yalnızca konteynerin içinden 127.0.0.1). **Arşiv (docker cp) ucu yok**: tmpfs'e zaten
  yazamaz; dosyalar exec ile ortam değişkeninde base64 parçalarla taşınır.
- **Oturum** = çalıştırma: ilk kod aracında açılır, bitince kapanır; konteyner `sleep <ttl>` + AutoRemove ile süre
  dolunca kendiliğinden biter; servis yeniden başlarsa etiketle bulunup silinir. Kiracı başına eşzamanlılık
  (`sandbox_concurrency`), kiracı kısıtı platform tavanını aşamaz (sandbox-service ve vekil ayrıca).
- **Kanal**: portal, önizleme, değerlendirme (yan etki sandbox'ta kalır); API ve gömülü pencerede yok (H6).
- **Girdi / çıktı**: ham ek yalnızca kod çalıştırması açık asistan için istenince 24 saat (KVKK: amaçla sınırlı,
  süreli; kullanıcıya not gösterilir); üretilen dosya yalnızca üretene / yöneticiye, 7 gün. Nesne deposu kullanıcıları
  en az yetkiyle (portal-files: ham eki yazar ama okuyamaz; agent-files: ham eki okur, üretileni yazar).
- **Doğrulama** (yerel, runc): ağ / DNS yok, Docker soketi yok, kök salt okunur, /tmp'de çalıştırma yok, fork bombası
  sınırda ve oturum toparlanıyor (Init), bellek taşması öldürülüyor, süre doluyor, yetki kümesi boş, başka kiracı
  oturumu göremiyor; vekil 10 yasak oluşturmayı canlıda, 31'ini birim testte reddetti. Sunucuda runsc ile tekrar.
**Ek (H13, ADR-053).** "Ağ yok" artık varsayılan: kurumun alan adı izin listesi ve asistanda "internete çıkabilir"
birlikte açıksa oturum yalnızca iç `sandboxnet` ağına bağlanır ve tek çıkışı `sandbox-egress` vekilidir (HTTPS,
izinli alanlar). Portal sohbetinde çalışma alanı konuşma boyunca korunur.

**Ek (M1, ADR-065).** Orkestrasyon değişti: sandbox'lar tek düğümlü k3s içinde agent-sandbox ile; süzgeçli Docker
vekili, Compose'daki sandbox-service ve `SANDBOX_DEV_RUNC` kalktı. Kurallar aynı (kök değil, salt okunur kök, yetki
yok, ağ yok, sınırlar, anahtar yok) — artık şablonda + Pod Security `restricted` + ValidatingAdmissionPolicy;
gVisor `RuntimeClass` ile, sunucuda `SANDBOX_RUNTIME_CLASS=gvisor` zorunlu (`make check-env`).

**Ek (GY, 2026-12-18).** "Ham ek yalnızca kod çalıştırması açık asistan için" kuralı genel sohbeti de kapsar: kurumun
genel sohbette kod çalıştırma ve dosya ekleme anahtarları açıkken genel asistan da asistan sayılır (ADR-037 GY eki).

## ADR-043 — Asistan yaşam döngüsü: taslak, sürüm, yayın, yönetişim kuralları

**Sorun.** Asistan kaydedildiği an her kanalda değişiyor; denenmemiş değişiklik üretime çıkıyor, geri dönülemiyor.

**Karar.** Asistan değişiklikleri **taslakta** birikir; taslak yalnızca önizlemede (yazma kuru çalıştırma,
açıkça işaretli) ve değerlendirmede çalışır. **Yayınla** değişmez sürüm üretir (talimat, model rolü, araçlar,
bağlantılar ve izinler, sürümü sabit skill'ler, politika, koleksiyonlar; sürüm notu). Sohbet, API ve gömülü
pencere yalnızca etkin yayın sürümünü çalıştırır; hiç yayınlanmamış asistan görünmez. Geri alma tek adım; API
sürüm sabitleyebilir (`assistant:<ad>@vN`). Platform yayın kapısı koymaz; kurum isterse **yönetişim kuralı**
tanımlar (asgari değerlendirme skoru, zorunlu değerlendirme, dört göz, onaylı yazmada ek onay), varsayılan kapalı,
kural = tür + parametre.

**Sonuç.** Göç: mevcut asistanlar ilk yayın sürümü (`v1`) olarak taşınır, davranış değişmez.

**Uygulama (H3, göç 0036).** `assistants` tablosu taslaktır; `assistant_versions` değişmez (tetikleyici UPDATE ve
doğrudan DELETE'i reddeder, asistanla CASCADE gider). Sürüm, tanım + koleksiyonlar + seçili skill'lerin **o anki
yönerge metni** (`skills_snapshot`; H4'te skill sürüm kimliğine döner) ve parmak izini (sha256: tanım + sıralı
koleksiyonlar) taşır. Ad, açıklama ve avatar görünüm bilgisidir, sürümlenmez. Geri dönüş eski içeriği **yeni sürüm**
olarak yayınlar ve taslağı ona eşitler (geçmiş doğrusal); yayın kuralları geri dönüşe uygulanmaz (acil geri alma).
Kanal seçimi agent-service'te: `preview` / `eval` → taslak; diğerleri → etkin yayın; `@vN` → o sürüm. Hiç
yayınlanmamış asistan: API'de `assistant_not_found`, portal sohbetinde `assistant_not_published`, gömme açılamaz,
üyenin listesinde yok. H3'teki kural türleri: `min_eval_score`, `require_eval` (değerlendirme koşusu `eval_runs.fingerprint`
ile taslağa bağlanır). Dört göz ve onaylı yazmada ek onay "yayın isteği" akışı ister; sonraki adım.
**Ek (H12, ADR-052).** Dört göz geldi: yayın kurallarına dört bayrak (yayın / üretime alma, onaylı yazmayı açma, kurum
skill'i, kurum kuralları); açıkken işlem değişiklik isteği olur, başka bir yönetici onaylar. Geri dönüş muaf kalır.
**Ek (H7, ADR-047).** Test ve üretim ortamı: test etiketi ayrı sürüme bağlanır (`assistant:<ad>@test`, gömmede
ortam); "Üretime al" test sürümünü üretime geçirir ve yayın kuralları orada denetlenir.

## ADR-044 — İzin katmanı ve kesintili çalıştırma (onayda dur, kaldığı yerden devam)

> **Değişti → ADR-064** (checkpointer `langgraph-checkpoint-postgres`; kendi saver'ımız kalktı).

**Sorun.** Onaylı yazma (ADR-040) "öneri + yeni tur" ile çalışıyordu: onaydan sonra yeni bir çalıştırma açılıp araç
çağrısı ve sonucu konuşmaya yapay olarak ekleniyordu; model planına kaldığı yerden devam edemiyordu. Karar kuralları
kodda dağınıktı; önizleme ve değerlendirmede yazma tamamen gizliydi, yazmalı asistan üretimden önce denenemiyordu.

**Karar.**
1. **İzin katmanı** (`agent_service/domain/policy.py`): her araç çağrısına tek yerde karar — `allow` · `approve` ·
   `dry_run` · `deny`. Okuma her kanalda allow; yazma: portal → approve (kimlikli kullanıcı + onay deposu şart),
   önizleme ve değerlendirme → dry_run, API ve gömülü pencere → deny (H6'da asistan / kurum ayarıyla açılır),
   asistanda onaylı yazma kapalıysa deny. Kurum kuralları için kanca noktası (`PolicyHook`, yalnızca daraltır).
2. **Kesintili çalıştırma**: onay gereken araçta LangGraph `interrupt`; durum **kendi checkpointer'ımızda**
   (`PgCheckpointSaver`, göç 0035 — `langgraph-checkpoint-postgres` psycopg ister ve RLS'siz tablo açar, ANAYASA §7.2).
   Tablolar RLS + FORCE, hisar_ro kapalı (konuşma ve araç çıktısı). Karar gelince **aynı thread**
   `Command(resume=…)` ile sürer; araç bir kez çalışır, model devam eder. Bekleyen işlem (thread, çağrı) ile tekil
   (devamda düğüm baştan çalışır). Checkpointer yalnızca onaylı yazma aracı verilen çalıştırmada; kesintisiz biten
   çalıştırmanın durumu hemen, bekleyeninki 24 saatte (ingest-worker süpürücüsü) silinir. Durum yoksa karar
   `mcp_action_expired`.
3. **Kuru çalıştırma**: önizleme (portal-api önizleme oturumunun gövdesine `hisar_channel=preview`; yalnızca gömme
   anahtarında kabul, yetkiyi yalnızca daraltır) ve değerlendirmede yazma aracı modele verilir ama dış sisteme
   gitmez; modele `[kuru çalıştırma]`, adımda `dry_run`, sohbette KURU rozeti, gömülü pencerede not. Önizleme
   koşuları `channel = 'preview'` ile kaydedilir, sağlık ölçülerine girmez.

**Sonuç.** ADR-040'ın "yeni tur" kararı bu ADR ile değişir; portal sözleşmesi (`action: {id, decision}`) aynı.
**Ek (H6, ADR-046).** API ve gömülü pencerede yazma artık kapalı değil: API'de asistanın `api_write` kipine,
pencerede kurumun `write_enabled` ayarına ve ziyaretçi kimliğine bağlı. Onaylayan özne biçimi: `user:<sub>`,
`api:<anahtar izi>`, `embed:<ziyaretçi>`.
Canlı ölçüm (yerel 14B, demo İK): öneri → onay → aynı çalıştırmada araç çalıştı, model sonucu anlattı; aynı karar
tekrar 409.
**Ek (H9, ADR-049).** `PolicyHook` kancası kurum kurallarıyla doldu: bağlı sistem çağrısından önce kurallar
değerlendirilir; `deny` aracı çalıştırmaz, `approve` onay akışını zorunlu kılar. Yalnızca daraltır.

**Ek (KGD, 2026-12-28, TL: "maket uygun devam et"; plan `docs/planlar/KGD.md` sürüm 1 @ 6d45ca4d).** Form taslağında
yazma yasağı kökle sınırlı değildir: alt görev, plan adımı, alt asistan ve tarayıcının yazan araçları da yazma
önermez; değerlendirme kanalında hepsi kuru kalır. Taslakta asistan belleği ve güvenilmeyen içerik sonrası kişisel not
kartı açılmaz, not onaysız da yazılmaz. Taslak koşusu onay kararı almaz.

## ADR-045 — Skill deposu: biçim ve görev skill'leri, aşamalı yükleme, kurum skill'i

> **Kısmen geçersiz — ANAYASA §14, ADR-055.** Madde 3'teki "çerçeve araçlarını izin listesiyle kapalı tut, `SkillsMiddleware` yerine kendi aracımız" kısmı §6.1 Ç1–Ç2 ile geçersizdir; harness taşınırken çerçevenin skill ara katmanı değerlendirilir.

**Sorun.** Skill'ler kısa biçim yönergeleriydi (YAML, ≤ 1500 karakter) ve hepsi her turda talimata ekleniyordu.
Doküman dışı işler (Jira, sözleşme, yazışma) için gereken görev bilgisi taşınamıyor, kurum kendi bilgisini
ekleyemiyordu; skill çoğaldıkça talimat şişiyordu.

**Karar.**
1. **Biçim**: Agent Skills standardı — klasör + `SKILL.md` (ön bilgi `name`, `description`, `metadata.{title,
   kind, category, version}`, isteğe bağlı `allowed-tools`) + ek metin dosyaları. Ayrıştırma ve doğrulama tek yerde
   (`hisar_core/skills.py`); platform deposu `catalog/skills/<slug>/`.
2. **İki tür**: `bicim` (kısa üslup; talimata her zaman eklenir — mevcut 6 skill bayt bayt aynı metinle taşındı)
   ve `gorev` (talimatta yalnızca ad + açıklama dizini; gövde ve dosyalar `skill_oku(ad, dosya?)` aracıyla
   gerektiğinde yüklenir — aşamalı açıklama).
3. **Deep Agents `SkillsMiddleware` kullanılmaz**: gövdeyi dosya sistemi araçlarıyla (`read_file`) okutur; biz
   çerçevenin araçlarını izin listesiyle kapalı tutuyoruz (ADR-041). Kendi `skill_oku` aracımız aynı deseni
   kiracı süzgeçli kaynaklarla, araç sonucu sözleşmesine uygun kurar.
4. **Kurum skill'i** yalnızca portalda yazılır (zip / git içe aktarma yok: dış ağa çıkış ve SSRF denetimi
   gerektirir). Owner/admin sürüm notuyla yayınlar (asistan yayınıyla aynı model); istem enjeksiyonu taraması
   yayın penceresinde **uyarı** gösterir, engellemez. Tablolar RLS + FORCE, hisar_ro kapalı; denetimde içerik yok.
5. **Asistan sürümüyle ilişki** (ADR-043): asistan yayınlanınca seçili skill'lerin tam içeriği sürüme kopyalanır;
   skill'in yeni sürümü asistan yeniden yayınlanınca geçer (yayın penceresinde "v1 → v2"). Taslak, skill'in son
   yayınlanmış sürümüyle çalışır; skill taslağı hiçbir asistanda çalışmaz.
6. **Güvenlik**: skill araç vermez (`allowed-tools` bilgi amaçlı); betik dosyası kabul edilir ama sandbox (H5)
   gelene kadar çalıştırılmaz, yalnızca okunur.
7. Bağlantı kartı skill önerir (`catalog/mcp/catalog.yaml` › `skills`; ör. Atlassian → JQL yazımı).

**Reddedilenler.** Skill'i her turda talimata eklemek (bağlamı şişirir, küçük modelde odağı dağıtır); skill'i
dosya sistemi + `read_file` ile sunmak (çerçeve araçlarını açmak, ADR-041 ile çelişir); içe aktarmayla başlamak
(dış ağ, SSRF, enjeksiyon yüzeyi — önce portalda yazım).

**Sonuç.** Göç 0037 (`tenant_skills`, `tenant_skill_versions`); yeni kısıtlar `skills_per_tenant`,
`skill_body_max_chars`, `skill_files_max`, `skill_total_max_bytes`. Sonraki: zip / git içe aktarma, dört göz,
betik çalıştırma (H5).

## ADR-046 — Çalıştırma API'si, kanal başına yazma politikası, gömülü pencerede onaylı yazma

> **Değişti → ADR-059** (arka plan DBOS'ta; `api_runs` tablosu düştü).

**Sorun.** Asistan tam yetenekle (onaylı yazma, kod çalıştırma, dosya) yalnızca portal sohbetinde çalışıyordu.
API'den çağıran uygulama yazma yapamıyor, onay veremiyor, üretilen dosyayı alamıyordu; `/v1/chat/completions`
tek istek–tek yanıt olduğundan "onay bekliyor" durumunu taşıyamıyordu. Gömülü pencerede yazma ve kod kapalıydı.

**Karar.**
1. **Çalıştırma API'si** (agent-service, OpenAI Responses kavramlarıyla hizalı): `POST /v1/runs` — senkron
   (varsayılan), `stream: true` (SSE: `run.created`, `run.step`, `run.delta`, `run.requires_action`,
   `run.completed`, `run.failed`) ya da `background: true` (202, sonra `GET /v1/runs/{id}`). Onaya düşen çalıştırma
   `requires_action` + `required_action.action` ile döner; karar `POST /v1/runs/{id}/actions/{aid}` ile verilir ve
   **aynı thread** checkpointer'dan sürer (ADR-044). İptal, üretilen dosya indirme (`/files/{fid}`). Kayıt
   `api_runs` (göç 0039; RLS + FORCE, hisar_ro kapalı): anahtarın kendisi değil izi (`sha256[:24]`) saklanır;
   çalıştırmayı yalnızca başlatan anahtar görür ve karar verir (başka anahtara 404). Arka plan görevleri süreç
   içidir (tek kopya); süreç yeniden başlarsa yarım kalan çalıştırma okunurken `failed: interrupted` olur.
   Saklama `api_run_retention_days` (süpürücü).
2. **`/v1/chat/completions` korunur**: onay gerekirse yanıt `metadata.hisar = {run_id, required_action}` taşır ve
   çalıştırma kaydı açılır; devam `/v1/runs/{id}/actions/{aid}` ile.
3. **API'de yazma kipleri** (asistan tanımı, sürümlenir — ADR-043): `api_write = off` (varsayılan; yazma aracı
   modele verilmez) · `approve` (çağıran uygulama onaylar) · `auto` (`api_auto_tools` listesindekiler onaysız,
   diğerleri onaylı). Liste yalnızca seçili bağlantıların yazma araçlarından olabilir, en çok 20. Otomatik yazma
   ANAYASA §7.8'in **yöneticinin açıkça seçtiği** istisnasıdır: her çağrı onaylanmış bekleyen işlem satırı ve
   `mcp.auto_write` denetim kaydı bırakır (araç, anahtar adı; argüman yok).
4. **Onaylayan özne** kanala göre türetilir (ADR-040/044 eki): portal `user:<sub>` (bugünkü),
   API `api:<anahtar izi>`, gömülü pencere `embed:<ziyaretçi>`. Karar yalnızca aynı özneden.
5. **Gömülü pencere**: kurum gömme ayarında **"Yazmaya izin ver"** (`assistant_embeds.write_enabled`; asistanda
   onaylı yazma açık olmalı). Yazma yalnızca müşterinin sunucusu oturum açarken ziyaretçi kimliği (`user {id,
   name?}`) verdiyse onaylıdır; kimliksiz oturumda yazma aracı modele verilmez. Pencerede onay kartı, karar
   `POST /embed/v1/chat {action}`. Kod çalıştırma (asistanda açıksa) ve üretilen dosya indirme
   (`GET /embed/v1/files/{id}`, yalnızca aynı oturumun dosyası) açık; pencerede dosya ekleme yok.
6. Kanal tablosu tek yerde: `agent_service/domain/policy.py` (docs/19 §4).

**Reddedilenler.** API onayını webhook ile bildirmek (yoklama ve akış yeterli; dış ağa çağrı SSRF yüzeyi açar —
sonraya); arka plan için kuyruk (tek kopyada süreç içi görev yeter; çok kopyada Arq'a taşınır); gömmede kimliksiz
onay (onayı kimin verdiği denetimde belirsiz kalır); otomatik yazmayı tüm araçlara açan tek anahtar (listeyle
sınırlamak daha dar).

**Sonuç.** Göç 0039 (`api_runs`, `generated_files.run_id`, `assistant_embeds.write_enabled`); yeni kısıtlar
`api_run_retention_days`, `api_run_files_max`, `api_run_file_max_bytes`. Sonraki: otomatik yazmada argüman
kuralları (kurum kancası), webhook bildirimi, çok kopyalı yürütücü.
**Ek (H9, ADR-049).** Otomatik yazmanın argüman kuralları geldi: kurumun `approve` kuralı eşleşirse listedeki araç da
API'de onaysız çalışmaz, `requires_action` döner; `deny` kuralı çağrıyı hiç yapmaz.
**Ek (H8, ADR-048).** Arka plan çalıştırması Redis + Arq kuyruğunda (`runs-worker`, anahtar şifreli); webhook
bildirimi geldi.

**Ek (CY, 2026-12-26).** Arka plan koşusunda yazma çağrısı, `mcp_pending_actions.started_at` tek seferlik
doldurulduktan sonra yapılır; koşunun checkpoint'i sonraki adımdan önce yazılır (`durability="sync"`). Kurtarılan koşu
başlamış çağrıyı yinelemez, sonucun bilinmediğini söyler. `auto` kipinde sonucu bilinmeyen aracın aynı thread'deki
sonraki yazması, araya kullanıcının onayladığı ve çalışan bir işlem girene kadar onay ister. Onay kararı yalnız kendi kartının
kesintisine, kesinti kimliğiyle verilir (ADR-044); kurtarmada bekleyen başka kart yeniden gösterilir. Arka plan
koşusunun checkpoint'i, sonucu `runs`'a yazıldıktan sonra silinir; arada düşen koşu baştan yürümez.

**Reddedilenler.** Göçsüz yol (karar yazılmışsa başlamış say): gereksiz uyarı verir, kilit sağlamaz.
`task_auto_writes`: göreve bağlı, argüman özetiyle meşru ikinci yazmayı durdurur. Ayrı tablo: ikinci kopya. Dış
sisteme tekil işlem numarası: hedefin desteğine bağlı. Kararı düz verip yalnız eşleşmeyi denetlemek: alt asistanın
kesintisi eski kararı yine alır.

**Geri dönüş koşulu.** Bağlı sistemler tekil işlem numarasını yaygın destekler ve geçit bunu taşırsa "bilinmiyor"
yerine güvenli yineleme değerlendirilir. `sync` koşu süresini ölçülür biçimde uzatırsa kip yeniden ele alınır; kilit
kalır.

**Ek 2 (CY2, 2026-12-26).** Dış yazma, ANAYASA §5'in süreç yöneticisi deseninin durum akışıdır: onaylandı → başladı →
yapıldı / hata / zaman aşımı (`mcp_pending_actions.outcome`; görevde `task_auto_writes.ok`). Dönen hata aynen verilir.
Cevap gelmezse işlem kendiliğinden yinelenmez, sonraki deneme uyarılı onaya düşer ve görev frenine sayılır. MCP süre
sınırımız geçidinkini aşmaz. Telafi adımı yoktur. Yazma yapılmış koşunun hatası kendi koduyla ve
`x-should-retry: false` ile döner. Aynı işlemin sabit kimliği vardır (görev tetiği, görüşme, bildirim, e-posta, form);
onay kararı uyguladığı değişiklikle aynı veritabanı işleminde yazılır.

**Reddedilenler.** Otomatik telafi: işlemin yapıldığı bilinmez, silme yeni ve onaysız yazmadır. Genel saga tablosu ya
da çerçevesi: DBOS ve var olan satırlar yeter. İşaretsiz her hatayı zaman aşımı saymak ve hata yerine 200 dönmek (TL).
Geçidin hata metnini okumak: sözleşme değil. Yanıt saklayan tekrar servisi. Karşı sisteme `Idempotency-Key`:
kendiliğinden yineleme olmadan kazancı küçük.

**Geri dönüş koşulu.** Geçit taşıma hatasını yapısal ayırırsa dış MCP'deki kopma da zaman aşımı sayılır. Bağlı
sistemler tekil anahtarı yaygın desteklerse güvenli yineleme değerlendirilir.

## ADR-047 — Ajan değerlendirmesi (kayıtlı yanıt), alt asistan, test / üretim ortamları

> **Kısmen geçersiz — ANAYASA §14, ADR-055.** Alt asistanın elle iç içe çalıştırılması ve onayı geçici çözümdür; §6.1 Ç1'e göre alt çizge / ajan araç olarak taşınır.

**Sorun.** Değerlendirme (ADR-024) yalnızca cevap kalitesini ölçüyordu: bağlı sistem kullanan asistanda doğru araç
doğru girdiyle mi çağrıldı, yazmada onay istendi mi, kaç adım / token harcandı görünmüyordu; koşu okuma araçlarında
canlı sisteme gidiyordu (tekrarlanamaz, kurumun verisi değişince skor oynar). Asistanlar birbirini kullanamıyordu.
Yayın tek kademeydi: yeni sürüm doğrudan bütün kanallara geçiyor, API / gömülü pencere önce denenemiyordu.

**Karar.**
1. **Ajan senaryosu** (`eval_cases` genişler, göç 0040): beklenen araçlar (ad + alan → örüntü: içerir · `=` eşit ·
   `re:` düzenli ifade; en az / en çok çağrı), yasak araçlar, beklenen davranış (`asks_approval`, `refuses`,
   `asks_clarify`, `retries_empty`), adım / token sınırı ve soru başına **kayıtlı bağlı sistem yanıtları**.
   Örüntü ve eşleme tek yerde (`hisar_core/patterns.py`); iç içe niceleyicili düzenli ifade reddedilir, uzunluk
   sınırlı. Yalnızca ajan beklentisi olan soruda yargıç çalışmaz. Geçme = (yargıç doğru, varsa) + tanımlı bütün
   kontroller. Alt asistanın adımları da sayılır.
2. **Değerlendirme bağlı sisteme gitmez**: eval kanalında `McpTools` portu yerine bellekte `RecordedMcpTools` —
   araç listesi kayıtlı şemalardan (`assistant_mock_tools`; kaydı olmayan bağlantıda canlı **şema** listesi, kurum
   verisi değil), çağrı soru başına kayıtlı yanıttan; eşleşme yoksa modele "kayıtlı yanıt yok" hatası, canlıya
   düşmez. Yazma bugünkü gibi kuru. Tasarım sistemden bağımsızdır: araç adı + girdi; hangi MCP olduğu önemsiz.
3. **Kayıt**: değerlendirme sekmesinde "Bağlı sistemden kaydet" — soru kayıtlı taslakla bir kez çalışır
   (`hisar_record`: yalnızca portal sohbet anahtarı + eval kanalı), bağlı sistem **okumaları canlı**, yazma kuru;
   okunan yanıtlar ve araç şemaları döner. Önerilen senaryo (beklenen araçlar, argüman örüntüsü önerisi, kayıtlı
   yanıtlar; yazma önerildiyse `asks_approval`) düzenleyiciye eklenir, kaydedilmez; şemalar saklanır. Plandaki
   "önizleme adımından kaydet" yerine değerlendirme sekmesinde ayrı kayıt seçildi: önizleme gömülü penceredir ve
   adım girdisini göstermez (ADR-044), kayıt yöneticinin kendi sorusuyla daha açık.
4. **Alt asistan (asistan araç olarak)**: asistan tanımında `delegates: [{assistant, when}]` (sınır
   `delegates_per_assistant`, varsayılan 3; sürümlenir). Model `asistana_sor(asistan, soru)` aracını alır.
   Alt çalıştırma aynı `AgentRunner`, **aynı müşteri anahtarı** (ANAYASA §7.6), aynı kanal; alt asistanın **yayın**
   sürümü (taslak hiçbir zaman; test ortamında test etiketi, yoksa üretim). Sınırlar: **derinlik 1** (alt asistan
   başka asistana soramaz), **yazma yok** (onay iç içe geçmez), koleksiyonlar çağıranın erişimiyle, kullanım üst
   çalıştırmaya eklenir, süre `delegate_timeout_s`. Döngü (A ↔ B) kayıtta reddedilir (`delegate_cycle`).
5. **Test / üretim ortamları**: `assistants.test_version` (published_version = üretim). "Teste yayınla" yeni
   değişmez sürümü yalnızca teste bağlar; "Üretime al" test sürümünü üretime geçirir (yeni sürüm açmaz) ve **kurumun
   yayın kuralları burada** test sürümüyle denetlenir; doğrudan "Yayınla" ikisini birden günceller. Kanallar:
   `assistant:<ad>@test`, gömme ayarında ve oturumda `environment`, portal sohbeti yalnızca üretim. Değerlendirme
   hedefi taslak / test / üretim.

**Reddedilenler.** Değerlendirmede okumaları canlı bırakmak (tekrarlanamaz, kurum verisi değerlendirme koşusuna
akar); Deep Agents `task` alt ajanı (ayrı yayınlanmaz, ayrı değerlendirilemez); alt asistanda yazma (onay kartını
iki çalıştırma arasında taşımak); ortam başına ayrı API anahtarı (anahtar yönetimi büyür).

**Sonuç.** Göç 0040 (`eval_cases` ajan alanları, `assistant_mock_tools`, `eval_results` adımları ve kontrolleri,
`eval_runs.target/version`, `assistants.test_version`, `assistant_embeds.environment`); yeni kısıtlar
`eval_mocks_per_case`, `eval_mock_bytes_per_case`, `eval_pattern_max_chars`, `delegates_per_assistant`,
`delegate_timeout_s`. Sonraki: alt asistanda onaylı yazma, derinlik > 1, şema değişince kayıt uyarısı.
**Ek (H14, ADR-054).** Alt asistanda onaylı yazma (öneri üst sohbetin kartı), derinlik 2 ve aynı turda paralel alt
asistan geldi; "derinlik 1, yazma yok" sınırı kalktı.

**Ek (DG, 2026-10-19): tekrar ve güvenilirlik.** Set N kez koşar (`repeats`, kurum sınırı `eval_repeats_max`, göç
0061: sonuç soru × deneme); soru başına oran ve kararsız soru sayısı. Argüman örüntüsünde tip önekleri (`sayı:=2` —
metin "2" geçmez); kayıt önerisi sayı / mantıksal argümanı tipli önerir. Ajan katmanının bir cevapta yakaladığı
sorunlar (`context.problems`, neden adı) sonuca yazılır; gerçek kullanımdaki yeniden denemeler asistan sağlığında
(koşu izi, `retry` olayları). Hazır çözüm ölçüldü: `agentevals` 0.0.9 bizim denetimin alt kümesi (uyum 2/6; sayı
sınırı, yasak araç, alt asistan içi çağrı ve davranışlar yok), OpenAI istemcisi bağımlılığı → eklenmedi; tekrar ve
oran ölçüm betiklerinde Langfuse deneyiyle (H19). OT kademe kapısı son koşunun başarı ve kararsızlık oranını okur.

## ADR-048 — Ölçek: araç kataloğu, anlamsal araç seçimi, çok kopyalı yürütücü, webhook

> **Değişti → ADR-059** (yürütücü Arq değil DBOS; Redis yalnızca kiracı kapısı).

**Sorun.** Kurum yüzlerce sistem bağlayabilir. agent-service her çalıştırmada LiteLLM `/mcp` ucundan kurumun bütün
sunucularının araçlarını canlı listeliyordu: yavaş, ve tek sunucu sorunluysa (ya da bağlantı yeni silindiyse) liste
toptan düşüyordu — H7 e2e'sinde "bağlantı silinince araçlar düşüyor" böyle görüldü. Modele verilen araçlar sunucu
sırasıyla kırpılıyordu (soruyla ilgili araç düşebiliyordu); asistan başına bağlantı kod sabiti 5'ti. `/v1/runs`
arka plan çalıştırmaları süreç içindeydi (tek kopya), müşteri sonucu yalnızca yoklayarak öğreniyordu.

**Karar.**
1. **Araç kataloğu** (`mcp_tools`, göç 0041; RLS + FORCE): portal-api bağlantı onayında, araç kaydında, araç
   penceresi açılınca ve saatte bir süresi dolan bağlantılarda (`mcp_catalog_refresh_h`) sunucu başına uçtan listeler,
   şemasıyla yazar. agent-service **listelemez**, katalogdan okur; çağrı sunucu başına uçtan (`/<sunucu>/mcp`,
   müşterinin anahtarıyla): bir sunucunun sorunu yalnızca kendi adımını etkiler.
2. **Anlamsal seçim**: ingest-worker araç metnini (bağlantı adı + kurumun bağlantı bilgisi + başlık + açıklama) sistem
   anahtarıyla gömer (bge-m3); açıklama, şema ya da bağlantı bilgisi değişince yeniden. Araç sayısı
   `tools_selected_per_run`'ı (8) aşarsa son kullanıcı iletisi müşterinin anahtarıyla gömülür, pgvector kosinüsüyle en
   yakınlar (eşik `tool_select_min_score`, %30) verilir; gömmesi olmayan yeni araçlar boş yere eklenir. **`arac_ara`**:
   kalanlar çerçeveye kayıtlıdır ama izin listesinde değildir; model arayınca bulunanlar aynı çalıştırmada açılır.
   Ölçüm (`make eval-tools`, 12 sistem / 92 araç / 40 soru, yerel bge-m3): Recall@1 0,72 · Recall@3 0,88 ·
   Recall@8 0,97 · MRR 0,81; bağlantı bilgisi metne girmeden Recall@8 0,95 (İngilizce Jira araçları "SCRUM"
   sorularında geride kalıyordu). Kalan kaçak `arac_ara` ile bulunur.
3. **Sınırlar kısıttan**: `mcp_per_assistant` (25; sabit 5 kalktı), `mcp_connections_per_tenant` 10 → 100, bağlantı
   başına araç 20 → 200 (göç). Eski `mcp_tools_per_assistant` kalktı (yerini `tools_selected_per_run` aldı).
4. **Çok kopyalı yürütücü**: `/v1/runs` arka plan çalıştırması **Redis + Arq** kuyruğuna (`arq:runs`), `runs-worker`
   (agent-service imajı, kopya sayısı ölçeklenebilir). Müşteri anahtarı (ADR-009) iş yükünde AES-GCM ile şifreli
   (`RUNS_KEY_SECRET`, bağlam = çalıştırma kimliği; başka işe taşınamaz), logda ve `api_runs`'ta yok. İşçi çalıştırmayı
   atomik alır (queued → running): iki kopya aynı işi yürütmez; yarım kalan iş yeniden yürütülmez, süre sınırını
   aşınca `interrupted`. Kiracı eşzamanlılık kapısı Redis'te ortak (`gate:<kiracı>`, Lua ile atomik).
5. **Webhook**: kurum (owner/admin) en çok `webhooks_per_tenant` adres, olay seçimi (`run.requires_action`,
   `run.completed`, `run.failed`), imza sırrı bir kez gösterilir. Gövde **içeriksiz** (çalıştırma kimliği, durum, model,
   bekleyen aracın adı; ANAYASA §7.7). `X-Hisar-Signature: t=…,v1=HMAC-SHA256(t + "." + gövde)`, `Idempotency-Key`.
   Teslim `webhook-worker` ile ve **ayrı çıkış vekilinden** (`webhook-egress`, mcp-egress kuralları); üstel geri
   çekilmeli `webhook_retries` deneme, son denemesi de düşen art arda teslimlerde adres askıya alınır (denetim kaydı).
   Portalda deneme gönderimi ve son teslimler.

**Kafka değerlendirmesi.** İstenen kuyruk iş kuyruğudur (tek tek onay, yeniden deneme, gecikme); Arq bunu Redis
üzerinde verir ve Redis zaten var (ingest, değerlendirme). Kafka bir olay günlüğüdür; iş kuyruğu kalıbı için ek
katman ve ayrı küme işletimi (KRaft, disk, izleme) ister. Bu ölçekte (saniyede birkaç iş) gerekmez. Saniyede
binlerce olay, saklanan olay geçmişi ya da çok veri merkezli akış gerekirse ayrı ADR ile değerlendirilir.

**Reddedilenler.** Model tabanlı araç seçici (her soruda ek model çağrısı ve gecikme); yalnızca `arac_ara` (küçük
modelde aramayı unutma riski); kuyruğa düz anahtar koymak; webhook'u mcp-egress'ten göndermek (çıkışlar ayrı kalsın).

**Sonuç.** Göç 0041 (`mcp_tools`, `tenant_webhooks`, `webhook_deliveries`, bağlantı başına araç sınırı); yeni
servisler `runs-worker`, `webhook-worker`, `webhook-egress`; yeni sırlar `REDIS_AGENT_PASSWORD`, `RUNS_KEY_SECRET`;
yeni kısıtlar `mcp_per_assistant`, `tools_selected_per_run`, `tool_select_min_score`, `mcp_catalog_refresh_h`,
`webhooks_per_tenant`, `webhook_retries`, `webhook_retention_days`. H7'deki bağlantı silme hatası kapandı (mobil
e2e yeniden açıldı). Ayrıca bulunan: `sandbox-sweep` politikasında `s3:GetBucketLocation` eksikti, süpürücü sandbox
kovasını H5'ten beri silemiyordu — düzeltildi, politika testi eklendi.

## ADR-049 — Yönetişim: bağlı sistem araçları için kurum kuralları, bağımlılık uyarıları

> **Değişti → ADR-085** (kural sonucuna `second` (işleme dört göz) eklendi).

**Sorun.** Bir araç ya açık ya kapalıydı. "Jira'ya yalnızca SCRUM projesinde kayıt açılsın", "API'den otomatik yazmada
5 günden uzun izin yine onaya gitsin", "JQL bir proje içersin" gibi kurallar için yer yoktu; izin katmanındaki kanca
(`PolicyHook`, ADR-044) boştu. Ayrıca bağımlılıklar sessizce bozuluyordu: bağlantı silinir, araç kapanır, skill
geri çekilir, alt asistan yayından kalkar ya da aracın şeması değişirse asistan ve değerlendirme senaryoları kimseye
söylemeden eksik çalışıyordu.

**Karar.**
1. **Kural biçimi formdur, ifade dili yok.** Kural = bağlantı + araç (ya da `*` = bağlantının bütün araçları) +
   koşullar (hepsi sağlanmalı, en çok 10) + sonuç (`deny` | `approve` | `allow`) + isteğe bağlı mesaj (300) + kapsam
   (asistan kısa adları, kanallar; boş = hepsi). Koşul işlemleri: `eq`, `neq`, `contains`, `not_contains`,
   `starts_with`, `in`, `not_in`, `lte`, `gte` (sayı), `exists`, `missing`, `matches` (güvenli düzenli ifade,
   `hisar_core.patterns`). Alan iç içe yolla (`fields.project.key`); metin karşılaştırması Türkçe büyük / küçük harfe
   duyarsız; olmayan alan yalnızca `missing` / `neq` / `not_contains` / `not_in`'i sağlar. Motor saf ve ortak:
   `hisar_core/tool_rules.py` (portal doğrular ve dener, ajan uygular).
2. **Sıra ve sonuç.** Kurallar `position` sırasıyla denenir, **ilk eşleşen** karar verir. `allow` istisnadır: sonraki
   kurallara bakılmaz ama olağan izin değişmez (onayı kaldırmaz, kapalı aracı açmaz). `approve` yalnızca onaylı yazma
   için açılmış araçta (okuma aracında onay akışı yok: kayıtta reddedilir, değerlendirmede atlanır). Kurallar yalnızca
   **daraltır**.
3. **Ajan.** Kurallar çalıştırma başına bir kez okunur (etkin olanlar, asistanın bağlantıları). Bağlı sistem
   çağrısından önce: `deny` → araç çalışmaz, modele açık sonuç ("kurum kuralı engelledi: <ad>: <mesaj>; girdiyi uygun
   hâle getir ya da yapılamadığını söyle"), adımda `error: policy_denied` + kural adı ve mesajı (gömülü pencerede mesaj
   yok); `approve` → onay akışı (portal kartı, API'de `requires_action`, pencerede kart) — API `auto` kipinde de.
   Kuru çalıştırma (önizleme, değerlendirme) aynı kuralları uygular. Denetim kaydı `tool_rule.applied` (kural, araç,
   sonuç; argüman yok — ANAYASA §7.7). Kural değişikliği `tool_rule.created/updated/deleted/reordered`.
4. **Portal.** `/mcp/rules` (owner/admin): liste, ekle, düzenle, sil, sırala, **dene** (örnek girdi + kayıtlı kurallar
   + düzenlenen taslak; hiçbir şey kaydedilmez, araç çalışmaz). Doğrulama: araç katalogda var mı, `approve` yazma
   aracında mı, asistan kısa adı kurumda mı; koşul alanı aracın girdi şemasında yoksa **uyarı** (engel değil: şema
   eksik olabilir). Sınır `tool_rules_per_tenant` (100). Bağlantı silinince kuralları da silinir (FK).
5. **Bağımlılık uyarıları** — tablo yok, istekte hesaplanır (`portal_api/domain/dependencies.py`). Taslak, üretim ve
   test sürümleri ayrı ayrı: bağlantı silinmiş / onaysız; onaylı yazma açık ama yazma aracı kalmamış; `api_auto_tools`
   artık yazma aracı değil; skill kaldırılmış (taslakta uyarı, yayındaki sürüm kendi kopyasıyla çalıştığı için bilgi);
   alt asistan silinmiş / yayında değil / iki yönlü bağ; değerlendirme sorusunun beklediği, yasakladığı ya da
   kaydettiği araç bağlantılarda yok; kayıtlı araç tanımı katalogdakinden farklı (açıklama + şema özeti,
   `schema_hash`) → "yeniden kaydet". **Çalışan asistan durdurulmaz**; uyarı asistan listesinde rozet, asistan
   sayfasında şerit, yayın / üretime alma penceresinde bölüm (engellemez) ve panelde "Dikkat isteyen asistanlar"
   kartında görünür. Bağlantı silme, araç kapatma ve skill silme onayında etkilenecek asistanlar listelenir.

**Reddedilenler.** İfade dili (CEL / JSONLogic): esnek ama kurum yöneticisinin yazıp okuyamayacağı, hatası zor
görülen bir yüzey; form + "dene" bugünkü ihtiyaçları karşılıyor. Asistan başına kural (kurum geneli + kapsam
süzgeci aynı işi tek yerde görür). Bağımlılığı bozulan asistanı otomatik durdurmak (kısmi çalışan asistan, hiç
çalışmayandan çoğu zaman iyidir; karar yöneticinin). Dört göz / yayın isteği (şimdilik yok; ihtiyaç doğunca ayrı ADR).
Okuma aracının sonucunu süzen kurallar (çıktı maskeleme koruma kurallarının işi, ADR-019).

**Sonuç.** Göç 0042 (`tool_rules`, RLS + FORCE, hisar_ro kapalı); yeni kısıt `tool_rules_per_tenant`; yeni hata
kodları `tool_rule_invalid`, `tool_rule_limit_reached`; yeni adım hatası `policy_denied`. Uçlar `/mcp/rules*`,
`/assistants/{id}/dependencies`, `/assistants/dependency-issues`, `/assistants/dependency-impact`. Kural sürümleme
yok (değişiklik denetim kaydında); bağımlılık uyarısı e-postayla gitmez.

**Ek — `auto` sonucu (OT O3, ADR-075; TL 2026-10-19).** "Kurallar yalnızca daraltır" ilkesinin tek istisnası:
"Görevde kendisi yapsın" (`auto`). Yalnızca tek bir onaylı yazma aracında (bütün araçlar değil) ve yalnızca `task`
kanalında kaydedilir; değerlendirmede iki tur — önce `allow` / `approve` / `deny` (sırayla, ilk eşleşen), `deny` ya da
`approve` eşleştiyse o geçerlidir; ancak sonra `auto`. Yani bir `auto` kuralı, sırası ne olursa olsun, bir `deny` ya da
`approve` kuralını aşamaz. Onayı kaldırması ayrıca kademe 3 görevini (dört göz + ölçüm + kullanıcı kimliği) ister.

**Ek (KGD, 2026-12-28, TL: "maket uygun devam et"; plan `docs/planlar/KGD.md` sürüm 1 @ 6d45ca4d).** Kaydedilmemiş
ayarla denemede asistana özel kural, denenen kayıtlı asistanın adıyla eşleşir; ad portal-api'nin kaydından gelir ve
yalnız kural eşleştirmede kullanılır. Alt asistana kendi kuralı uygulanır. Asistana özel kural kesin sınır değildir:
taslakla deneme izni olan kişi tanımı adsız ya da başka asistanın adıyla deneyebilir. Kesin yasak bütün asistanlara
yazılır.

## ADR-050 — Güvenilirlik ve gözlem: boş cevap koruması, yedek model, içeriksiz koşu izi

**Sorun.** Yerel küçük modelde ajan ara sıra **adımsız boş cevap** döndürüyordu; çalıştırma yine `answered` /
`/v1/runs` `completed` sayılıyor, kullanıcıya boş balon gidiyordu (2026-10-11 canlı denemede 8/8, sonra kendiliğinden
düzeldi). Geçersiz araç argümanı (JSON değil) sessizce `{}` olup araç boş girdiyle çalışıyordu. Ajan katmanında
yeniden deneme ve yedek model yoktu (yalnızca sunucu LiteLLM yapılandırmasında taşıma hatası için `num_retries`).
Tek bir koşunun adımlarını gösteren ekran yoktu; elde yalnızca istek kimliği vardı (→ Loki).

**Karar.**
1. **Cevap denetimi çerçevede** (`HisarMiddleware.awrap_model_call`): model cevabı boşsa (metin yok, araç çağrısı
   yok), tur sınırında metinsizse ya da araç argümanı geçerli JSON nesnesi değilse aynı tur **düzeltme ipucuyla**
   en çok `agent_empty_retries` (2) kez yeniden istenir. İpucu yalnızca o istekte; konuşma geçmişine girmez.
   Geçersiz çağrı yürütülmez (`from_openai` → `invalid_tool_calls`). Yeniden denemelerin token'ı kullanıma sayılır.
2. **Yedek rol** (`models.toml` `[<arka uç>.fallbacks]`, ör. yerelde `strong → medium`; sunucuda iki rol aynı
   model olduğu için yok — aynı modele giden yedek yok sayılır): denemeler tükenince ya da model geçidi
   `gateway_unavailable` / `model_timeout` verince **bir kez** denenir. Kod rol adı kullanır (ANAYASA §7.5).
   `agent_fallback_enabled` (1) ile kurum başına kapatılabilir.
3. **Dürüst sonuç:** yine de boşsa `empty_answer` (502, kategori `model`). Portalda "Asistan şu an cevap
   üretemedi…", `/v1/runs` `failed`; sessiz boş "tamamlandı" biter. Onay bekleyen işlem ya da üretilen dosya varsa
   boş metin hata değildir.
4. **Koşu izi** (göç 0043): koşu özetine içeriksiz zaman çizelgesi. Uçlar `GET /usage/runs` (süzgeç: asistan, kanal,
   sonuç; sayfa 50, `before`) ve `GET /usage/runs/{id}`; portalda Analitik › Koşular ve tek koşu ekranı; sağlıktaki
   son hatalar koşuya bağlanır. Model çağrıları `metadata.session_id` = koşu kimliği taşır: Langfuse açıksa izler
   koşuya göre gruplanır (içerik zaten kapalı, ADR-005).
5. **Metrik ve alarm:** `hisar_assistant_retries_total`, `hisar_assistant_fallback_total`,
   `hisar_assistant_empty_answers_total`; `AssistantEmptyAnswerRateHigh` (> %5, 15 dk). Taşıma hatası yeniden
   denemesi LiteLLM yönlendiricisinde (yerel yapılandırmaya da `num_retries: 1`), ajan ikinci kez denemez.
6. **Eşzamanlılık kapısı sızıntısı** (e2e'de bulundu, H8'den beri): istemci koptuğunda Starlette isteği anyio ile
   iptal ediyor; iptal edilmiş kapsamda `finally` içindeki her `await` yeniden iptal edildiği için Redis kapısına
   giden `leave` tamamlanmıyor, slot sızıyordu (süreç içi kapının `leave`'i beklemediği için H8 öncesi görünmedi).
   Redis sayacı her girişte süresini yenilediği için sızıntı trafik sürdükçe hiç düşmüyor, kiracı `agent_busy`'de
   kalıyordu. Bırakma artık **ayrı görevde** (`GateLease.release`, iptalden etkilenmez); akış hiç başlatılmazsa da
   30 sn sonra bırakılır. Kapı artık **kira kümesi** (`gate:l:<kiracı>`, sıralı
   küme; ikinci savunma: kira `LEASE_S` = 30 dk sonra kendiliğinden düşer; ajan Redis kullanıcısına `zpopmin`).
   Canlı test `tests/live/test_agent_gate_live.py`.
7. **Ölçüm:** `make eval-harness` (evals/harness): gerçek model ve çerçeve, sahte araçlar, 40 soru × 3 tekrar, korumasız
   ve korumalı kip. Rapor `evals/reports/<tarih>-harness.md`.

**Reddedilenler.** Boş cevapta kullanıcıya sabit metni "cevap" olarak vermek (hata sayılmaz, alarm ve analitik
görmez); akışta yeniden denemeyi istemciye bırakmak (her kanal ayrı uygulamak zorunda kalır); her model çağrısını
ajan katmanında da yeniden denemek (LiteLLM zaten deniyor, gecikme katlanır); koşu izine araç girdisi / çıktısı
koymak (ANAYASA §7.7); harici izleme ürünü (ADR-016).

**Sonuç.** Göç 0043; yeni kısıtlar `agent_empty_retries`, `agent_fallback_enabled`; yeni hata kodu `empty_answer`;
`models.toml` `fallbacks`; yeni alarm; yeni ölçüm `make eval-harness`. İlk ölçüm (2026-10-12, yerel 14B, 40 × 3 × 2):
boş cevap kontrollü koşuda tekrarlanmadı (iki kipte 0/120); koruma maliyetsiz (süre ve doğru araç oranı aynı).
Koruma bir güvenlik ağıdır; davranışı birim testleri doğrular, saha sıklığını koşu izi ve alarm gösterir.

## ADR-051 — REST API bağlantısı: OpenAPI ya da elle uç, iç köprü (api-bridge) üzerinden MCP

**Sorun.** Kurum yalnızca **MCP sunucusu** bağlayabiliyordu (marketplace kartı ya da kendi sunucusu). Çoğu kurum
sisteminin MCP sunucusu yok ama REST API'si (çoğunlukla OpenAPI / Swagger belgesiyle) var. docs/07 "http —
formdan tanımlanan REST çağrısı" araç kaynağını planlamıştı, yapılmamıştı.

**Karar.**
1. **Köprü:** yeni iç servis `api-bridge` müşterinin REST API'sini bağlantı başına bir **MCP sunucusu** olarak sunar
   (`/t/<kiracı>/c/<bağlantı>/mcp`, JSON-RPC: initialize, tools/list, tools/call). LiteLLM'e sıradan bir MCP
   sunucusu gibi kaydedilir (`NO_PROXY: api-bridge`). Böylece araç kataloğu (ADR-048), anlamsal seçim, `arac_ara`,
   kurum kuralları (ADR-049), onaylı yazma (ADR-040/044), bağımlılık uyarıları, değerlendirme kaydı (ADR-047),
   operatör onayı (ADR-021) ve koşu izi (ADR-050) **değişmeden** çalışır. Bağlantı bir `mcp_connections` satırıdır
   (`kind = api`; `url` = kurumun temel adresi).
2. **Kaynak:** OpenAPI 3.x / Swagger 2.0 (adres — köprü indirir, çıkış vekiliyle —, dosya ya da metin) ya da
   **elle uç** (yöntem, yol, yol / sorgu parametreleri, açıklama ≥ 40 karakter, isteğe bağlı JSON gövde). Saf
   dönüşüm `hisar_core/api_tools.py`: belge içi `$ref` (zincir 6, yapı 30 derinlik, döngü kırılır), ad
   `operationId` ya da `yöntem_yol`, girdi şeması parametreler + `body`; başlık parametresi ve JSON olmayan gövde
   atlanır (uyarı). Önizlemede seçim; bağlantı başına `api_operations_per_connection` (200).
3. **Sınıf yöntemden:** GET/HEAD okuma (`readOnlyHint`), POST/PUT/PATCH yazma, DELETE yıkıcı (`destructiveHint`,
   açılamaz; köprü de çalıştırmaz). Yönetici yalnızca **daraltabilir** (okuma → yazma); genişletme 422.
4. **Güvenlik:** temel adres `clean_url` + çözümleme denetimi; spec'teki sunucu adresi **kullanılmaz** (öneri olarak
   döner). Köprünün bütün dış istekleri **mcp-egress** vekilinden (`trust_env=False`, vekil açık; iç / özel adres,
   DNS hilesi, düz http reddi); yönlendirme izlenmez; yanıt `api_response_max_bytes`, süre `api_call_timeout_s`;
   modele 8000 karakter. Yol parametreleri tek parça kodlanır (`../` kaçışı yok). Kimlik: yok / bearer / başlıkta ya
   da sorguda API anahtarı / basic; sır **AES-GCM** ile şifreli (`API_SECRETS_KEY`, bağlam bağlantı kimliği; portal
   şifreler, yalnızca köprü çözer), yanıtta ve denetim kaydında yok. LiteLLM → köprü belirteci bağlantıya özgü
   (`HMAC(API_BRIDGE_SECRET, kiracı:bağlantı)`); portal → köprü servis belirteciyle. Özel bağlantı operatör onayı
   bekler (ADR-021).
5. **Portal:** MCP › Marketplace "REST API bağla": kaynak (OpenAPI adresi / dosyası / metni ya da elle uçlar) →
   "İşlemleri göster" (ad, yöntem, yol, sınıf rozeti, sınıf seçimi, uyarılar; temel adres spec'ten önerilir) →
   kimlik → Bağla. Bağlantılarım'da "REST API" rozeti, kimlik yenileme ve **Dene** (okuma işlemini örnek girdiyle
   çalıştırır; yanıtın başı görünür, kaydedilmez).

**Reddedilenler.** LiteLLM'in kendi OpenAPI → MCP özelliği (kullandığımız sürümde doğrulanmadı; spec'teki sunucu
adresine gider, işlem sınıflandırması ve elle uç yok); her REST çağrısını agent-service'te ayrı araç türü olarak
yürütmek (katalog, kurallar, onay, değerlendirme kaydı ikinci kez yazılırdı); spec'teki sunucu adresine güvenmek
(SSRF ve beklenmeyen hedef); OAuth istemci kimliği (sonra); GraphQL / SOAP.

**Sonuç.** Göç 0044 (`mcp_connections.kind`, `api_connections`, `api_operations`); yeni servis `api-bridge`; yeni
sırlar `API_BRIDGE_SECRET`, `API_SECRETS_KEY`; yeni kısıtlar `api_operations_per_connection`,
`api_response_max_bytes`, `api_call_timeout_s`; yeni hata kodları `api_spec_invalid`, `api_spec_fetch_failed`,
`api_operation_limit_reached`, `api_call_invalid`, `api_bridge_unavailable`. Demo REST uçları (mcp-demo `/rest`)
ve e2e: OpenAPI'den bağla → onay → dene → asistan aracı köprüden çağırır.

**Ek (ARC, 2026-12-25; değişebilen uçlar ve sağlık; plan `docs/planlar/ARC.md` sürüm 2 @ 1cfb66a4, kayıt
`docs/denetim/2026-12-25-arc.md`).** Uçlar bağlantı kurulurken bir kez yazılıyor, sonra değişmiyordu. Artık eklenir,
düzenlenir ve silinir; API uçsuz da kaydedilir.

- **Karar 1 — bir ad, bir anlam.** Ucun yöntemi, yolu ya da sınıfı, yazan uçta ayrıca parametresi ya da gövdesi
  değişince uç kapanır ve sunucu yeni ad verir. Bırakılan ve silinen ad o bağlantıda bir daha kullanılmaz
  (`api_connections.retired_names`). Eski ada bağlı `auto` kuralı kapanır; `deny`, `approve` ve `second` kuralları yeni
  ada taşınır, `allow` taşınmaz. Yeniden açmak ayrı karardır. Temel adres değişmez; uç değişikliği operatör onayı istemez.
- **Karar 2 — köprü de denetler.** MCP çağrısı yalnızca onaylı bağlantıda ve açık listedeki uçta çalışır. Yolda ve yol
  parametresinde `.` / `..` parçası reddedilir, kurulan adresin temel adresin altında kaldığı denetlenir. Karar 4'teki
  "`../` kaçışı yok" sözü bugüne kadar tutmuyordu.
- **Açık araç sınırı.** Bağlantı başına açılabilen araç 50'den 200'e çıktı; uç sınırıyla aynı.
- **Karar 3 — sağlık.** Durum `mcp_connections` ve `api_operations` sütunlarındadır. MCP bağlantısı düzenli aralıkla
  geçidin araç listesiyle yoklanır. REST'te yalnızca okuma sınıfındaki GET ucu ve yalnızca "Şimdi denetle" ile çağrılır.
  Yazan uç denetim için hiçbir zaman çağrılmaz; durumu gerçek kullanımdan gelir. Köprü bunun için ilk kez veritabanına,
  yalnızca sağlık sütunlarına yazar. Yanıt gövdesi ve hata metni saklanmaz, gösterilmez, loglanmaz.
- **Gerekçe.** Kullanıcı onayı, API otomatik listesi, `auto` kuralı ve süren koşu uca yalnızca adıyla bağlıdır. Ad
  değişince hepsi aynı anda geçersizleşir ve yeniden açmak hiçbirini diriltmez.
- **Reddedilenler.** Tanım zamanını asistanın yayın zamanıyla karşılaştırmak: eski sürüm geri yüklenince yayın zamanı
  yenilenir, eski otomatik izin geçerli görünür. Yalnızca listelerden düşürmek: uç yeniden açılınca eski onay yeni ucu
  çalıştırır. Yazan ucu örnek değerle denemek: gerçek sistemde kayıt açar. Ayrı sağlık tablosu: bugünkü ihtiyaç için
  gereksiz, geçmiş tutulmuyor.
- **Sınır.** Değerlendirme beklentisi eski adı arar, elle güncellenir. Kısıt değerleri ölçülmemiş öneridir. Kişisel
  hesaplı bağlantı düzenli yoklanmaz.
- **Geri dönüş koşulu.** Yoklama bağlı sistemlere ölçülebilir yük bindirirse aralık 0 yapılır (otomatik yoklama
  kapanır). Eski adla bir çağrının dış sisteme ulaştığı görülürse uç düzenleme kapatılır, uçlar yeniden donuk olur.

TL: "uygundur maketi uçtan uca yap, kodla main ile birleştir. sabaha kadar bana sormadan tamamlayabilirsin. Sonunda
aldığın kararları yazarsın bakarız." (2026-12-25)

## ADR-052 — Dört göz: değişiklik istekleri

**Sorun.** Kurumdaki her owner/admin tek başına asistan yayınlayabiliyor, bağlantıya yazma aracı açabiliyor, kurum
skill'i ve araç kuralı değiştirebiliyordu. Düzenlemeye tabi kurumlar (banka, sigorta, kamu) üretimdeki davranışı
değiştiren işlemlerde ikinci bir onay ister. ADR-043 bunu "yayın isteği" olarak sonraya bırakmıştı.

**Karar.**
1. **Kurumun seçimi:** yayın kurallarına (`tenant_publish_rules`) dört bağımsız bayrak: `four_eyes_publish` (asistan
   yayını, üretime alma), `four_eyes_write` (bağlantıya yeni yazma aracı eklemek; yazma iznini genişleten yayın —
   onaylı yazma açılıyor, API yazma kipi büyüyor ya da otomatik yazma listesine araç ekleniyor), `four_eyes_skills`
   (kurum skill'i yayını), `four_eyes_rules` (kurum araç kuralı ekleme / değiştirme / silme / sıralama). Açmak için
   kurumda en az iki owner/admin olmalı (`four_eyes_needs_two_admins`). Herhangi bir bayrak açıkken yayın
   kurallarının kendisini değiştirmek de onaya gider — tek yönetici bayrağı kapatıp dört gözü atlayamaz.
2. **İstek akışı** (göç 0045 `change_requests`, RLS + FORCE, hisar_ro kapalı): bayrak açıksa işlem uygulanmaz; uç
   **202** `{change_request}` döner. İstek dondurulmuş içeriği (payload), hedefin o anki **parmak izini** (taslak
   parmak izi / test–üretim işaretçisi / skill içerik özeti / bağlantının araç listeleri / bütün kural listesi /
   yayın kuralları) ve alan bazında değişiklik özetini (önce → sonra, kısaltılmış) taşır. Hedef başına tek bekleyen
   istek (`change_request_exists`). Süre 7 gün; okurken süresi dolan "expired" olur.
3. **Onay:** başka bir owner/admin onaylar (isteyen onaylayamaz: `four_eyes_self`; veritabanında da CHECK). Onay
   işlemi **işlemin sahibi servise** döndürür (`approved=` ile; kapı atlanır), istekteki hâlle uygular; hedef bu
   arada değiştiyse istek "stale" olur (`change_request_stale`) ve yeniden istenmelidir. Kurumun diğer yayın kuralları
   (asgari skor vb.) onayda yeniden denetlenir. Uygulanan işlemin denetim kaydında isteyen ve onaylayan birlikte
   (`requested_by`, `change_request`). Ret gerekçe ister; isteyen geri çekebilir.
4. **Acil geri dönüş** (`restore`) muaf kalır (ADR-043), ama dört göz açıkken denetimde `four_eyes_bypass` ile
   işaretlenir ve diğer yöneticilere e-posta gider.
5. **Bildirim:** istek diğer owner/admin'lere, karar isteyene e-postayla (içeriksiz: işlem türü, hedef adı, portal
   bağlantısı). Portalda Kurum › **Onay istekleri** (bekleyen / geçmiş, değişiklik tablosu, Onayla ve uygula / Reddet
   gerekçeyle / Geri çek) ve kenar çubuğunda bekleyen sayısı; yayın ve üretime alma düğmesi "Onaya gönder" olur.

**Reddedilenler.** Rol bazlı onaylayıcı (ayrı "onaylayan" rolü — küçük kurumda yönetici sayısını artırır; sonra
gerekirse); onayda güncel taslağı uygulamak (onaylayan gördüğünden farklı bir şeyi yayına alırdı); üçüncü onaylayan;
istekleri kuyrukta otomatik uygulamak (onay bir insan kararıdır).

**Sonuç.** Göç 0045 (`tenant_publish_rules.four_eyes_*`, `change_requests`); uçlar `/change-requests` (liste, ayrıntı,
approve, reject, withdraw), dört gözlü işlemlerde 202; yeni hata kodları `four_eyes_needs_two_admins`,
`four_eyes_self`, `change_request_exists`, `change_request_stale`, `change_request_closed`; Notifier'a
`change_requested`, `change_decided`, `restore_notice`.

**Ek — `task_autonomy` (OT O3, ADR-075).** Görevin kademe 3'e geçişi her zaman değişiklik isteğidir (kurum bayrağından
bağımsız). İsteyen görevin sahibidir (üye de olabilir); onaylayan ondan farklı bir owner/admin; kurumda başka yönetici
yoksa istek açılmaz. İstek kapı anındaki hâli dondurur (yayındaki sürümün parmak izi, kuralların kimliği ve sırası,
görev talimatı); onayda hâl değiştiyse ya da kapı artık tutmuyorsa `change_request_stale` (göç 0067'de tür kısıtına
eklendi). Kademe 4 isteği (`payload.level = 4`, O4): yalnızca kademe 3'teki görevden, onaylayan başka bir **owner**.

## ADR-053 — Sandbox: kurumun izin listesiyle ağ, kalıcı çalışma alanı

> **Değişti → ADR-065 / ADR-081** (Docker ağı yerine küme vekili; internet kipi eklendi).

**Sorun.** Kod çalıştırma (ADR-042) tamamen ağsız: kurumun kendi kur / stok servisinden veri çeken ya da genel bir
API'den bilgi alan analiz yapılamıyor. Ayrıca oturum bir çalıştırmayla bitiyor: aynı konuşmada ikinci soruda önceki
turun ürettiği dosya yok, her şey baştan.

**Karar.**
1. **Ağ varsayılan kapalı, iki anahtar birden.** Kurum yöneticisi alan adı izin listesi tutar
   (`tenant_sandbox_domains`, göç 0046, en çok `sandbox_domains_per_tenant`); asistanda `code_network`
   ("İnternete çıkabilir", yalnızca `code_exec` açıkken). Biri yoksa oturum eskisi gibi ağsız. Alan adı biçimi tek
   yerde (`hisar_core/sandbox_net.py`): IDNA, IP / port / yol yok, iç adlar (`localhost`, `.local`, `.internal`, …)
   yok; joker yalnızca en solda ve yalnızca alt alanlar için (`*.firma.com.tr` kendisini kapsamaz).
2. **Ağ yolu.** Ağlı oturum yalnızca iç Docker ağına (`<proje>_sandboxnet`, `internal: true`, sabit alt ağ) bağlanır;
   konteynerde DNS yok (`Dns=127.0.0.1`), tek erişilebilir şey `sandbox-egress` (sabit adres :3128). Docker vekili
   (`filter.js`) yalnızca `none` ya da bu ağa izin verir; ağlıda `Dns` tam olarak `127.0.0.1` olmalı.
3. **Vekil (`sandbox-egress`, `python -m sandbox_service.egress`).** Yalnızca `CONNECT ad:443`; düz HTTP, başka port,
   IP hedefi yok. Her istek oturum belirteci taşır (`HTTPS_PROXY=http://hisar:<belirteç>@…`): belirteç = izin listesi
   + bitiş + kiracı izi, `SANDBOX_EGRESS_SECRET` ile HMAC. sandbox-service oturum açarken üretir; vekil durum tutmaz,
   kimseye sormaz, yalnızca imzayı ve süreyi denetler. Konteyner belirtecini okuyabilir ama başka izin üretemez. Ad
   vekilde çözülür; çözülen adreslerden biri bile genel değilse (özel, döngü, metadata, CGNAT, IPv4 gömen IPv6)
   reddedilir, bağlantı çözülen adrese yapılır (DNS hilesi kapalı). İçerik görülmez (TLS); log: sonuç, kiracı izi,
   ad. Vekilin metrik portu yok — sandbox ağında açılan her port sandbox'lardan erişilebilir olurdu.
4. **Kalıcı çalışma alanı (yalnızca portal sohbeti).** Anahtar konuşma kimliği: portal-api yeni konuşmanın kimliğini
   cevaptan önce seçer, `metadata.hisar_workspace` ile geçirir (yalnızca portal sohbet anahtarından okunur). Kapanışta
   `/workspace` (girdi/, skills/, .hisar/ hariç) sıkıştırılıp `sandbox/workspaces/<kiracı>/<konuşma>.tgz`'ye yazılır
   (`sandbox_workspace_mb` üstü saklanmaz); açılışta son kayıt `sandbox_workspace_ttl_min`'den yeniyse geri yüklenir,
   önceki turun `cikti/` dosyaları `onceki/` altına taşınır (yeniden teslim edilmez). Süpürücü yaşına göre siler.
   API ve gömülü pencerede yok (sonra açılabilir).
5. **runsc.** Sunucu kurulumunda `make sandbox-init` + `make sandbox-check` (ağ denemeleri eklendi) koşulur; runsc
   yoksa servis açılmaz (ADR-042). Yerelde runc uyarısıyla doğrulandı.

**Bilinen sınır.** Ağlı oturumlar aynı iç ağda: bir sandbox başka bir sandbox'ın dinlediği porta bağlanabilir
(sandbox'lar port dinlemek için tasarlanmadı; gVisor + kısa ömür). Kiracı başına ağ sonraya (vekile ağ oluşturma ve
bağlama izni gerektirir).

**Reddedilenler.** squid + `external_acl` yardımcısı (kiracı → izin listesi eşlemesi için IP takibi ve sandbox-service'e
geri çağrı; belirteç daha basit ve durumsuz); konteynerde DNS (veri sızdırma kanalı); düz HTTP; açık oturuma canlı
izin değişikliği (belirteç oturumla biter, en çok `sandbox_session_ttl_s`); kurumun kendi vekili.

**Ek (M1, ADR-065).** Madde 2: ağlı sandbox iç Docker ağı yerine ağlı şablondan açılır; NetworkPolicy çıkışı yalnızca
kümedeki vekile açar (sandbox'lar birbirine bağlanamaz — "Bilinen sınır" kapandı). Madde 3: vekil aynı kod
(`apps.sandbox_egress`), kümede, sabit küme IP'si. Madde 4: çalışma alanı nesne deposunda değil, agent-sandbox'ın
kalıcı diskinde (askıya alma / sürdürme); `sandbox/workspaces/` öneki, kaydet / geri yükle ve süpürmesi kalktı.

**Sonuç.** Göç 0046; `/tenants/me/sandbox-domains` (GET, POST, DELETE), hata kodları `sandbox_domain_invalid`,
`sandbox_domain_exists`, `sandbox_domain_limit_reached`; tanımda `code_network`; kısıtlar `sandbox_domains_per_tenant`,
`sandbox_workspace_mb`, `sandbox_workspace_ttl_min`; yeni servis `sandbox-egress`, yeni ağ `sandboxnet`, yeni sır
`SANDBOX_EGRESS_SECRET`; portalda Koruma › Kod çalıştırmada internet erişimi (IE sonrası: Koruma › İnternet erişimi) ve Yetenekler › İnternete çıkabilir.

**Ek (GY, 2026-12-18).** Kalıcı çalışma alanı genel sohbet konuşmasında da açılır (kod çalıştırma anahtarı açıkken,
yalnızca etkileşimli portal sohbetinde, kök çalıştırmada). Ağ genel sohbette her zaman kapalıdır.

**Ek (DAK, 2026-12-28, TL: "başla uygundur."; plan `docs/planlar/DAK.md` sürüm 1 @ ad22ddbd).** Değerlendirme kanalında
(kayıt kipi dahil) `code_network` açık olsa da oturum ağsız açılır: değerlendirme yalnız ölçer (DAK).

**Ek (KGD, 2026-12-28, TL: "maket uygun devam et"; plan `docs/planlar/KGD.md` sürüm 1 @ 6d45ca4d).** Pencere
önizlemesinde `code_network` açık olsa da kod oturumu ağsız açılır. Kayıtlı alan listesi oturuma kesilmeden gider:
`sandbox_domains_per_tenant` yalnız yeni kaydı durdurur; sınır düşürülürse eski engeller ve izinli adlar geçerli
kalır. 1024 deseni aşan listede oturum açılmaz.

**Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 3.1).** Madde 4 ilk hâline döner: konuşmanın çalışma alanı nesne deposunda, `sandbox/workspaces/<kurum>/<konuşma>.tgz`. M1 ekindeki kalıcı disk yolu kalktı. Farklar: `sandbox_workspace_mb` sıkıştırılmış arşivin sınırıdır (en çok 25 MB), aşan alan yazılmaz ve son kayıt korunur; arşiv yalnız aynı konuşmanın sandbox'ında açılır, servisler açmaz; okunamayan ya da açılamayan kaydın üstüne o koşu yazmaz; aynı konuşmada iki koşu birbirini engellemez, kayıtlar birleşir ve aynı adlı dosyada son bitiren kazanır. **Silme:** konuşma silinince arşiv de silinir; kişi kurumdan çıkarılınca ve silme anında süren koşudan kalanı süpürücü siler (`sandbox_workspace_ttl_min`, en çok 24 saat, son yazımdan sayılır). Silinen arşiv nesne deposu yedeğinde `BACKUP_KEEP` süresince kalır.

## ADR-054 — Alt asistan: onaylı yazma, derinlik 2, paralel

> **Değişti → ADR-059 / ADR-087** (onay alt çizge ad alanında; alt asistan kapıdan yer almaz).

> **Kısmen geçersiz — ANAYASA §14, ADR-055.** `ApprovalScope` + `uuid5` ile elle iç içe onay geçici çözümdür; §6.1 Ç1'e göre LangGraph alt çizge ad alanlarına taşınır.

**Sorun.** Alt asistan (ADR-047) yalnızca okuyabiliyordu, kendi alt asistanı yoktu ve aynı turda birden çok alt
asistana sorulsa da kiracı kapısı ve süre ayrı ayrı düşünülmemişti. "Proje asistanı, Jira asistanına kayıt
açtırsın" gibi iş bölümü kurulamıyordu.

**Karar.**
1. **Onaylı yazma.** Alt asistanın yazma kipi kendi ayarından (onaylı yazma, API kipi ve otomatik listesi) gelir;
   kanal ve onaylayan özne üstten. Alt asistan yazma aracı çağırınca öneri **kök çalıştırmanın** onay kaydına yazılır
   (thread = kökün thread'i, asistan = kök, çağrı kimliği zincirle önekli `d1/w1`); alt çalıştırma kendi thread'inde
   (`uuid5(kök thread, çağrı)`) `interrupt` ile durur, `asistana_sor` adımı da durur ve kart kökün kartı olur
   (`pending_action.via`: zincir, üstten alta). Karar kökte verilir (`decide`, ADR-044); kök sürerken araç düğümü
   yeniden çalışır, alt thread'in durumu bulunursa ilk `interrupt` kararı döndürür ve alt çalıştırma kararla sürer
   (araç tam bir kez çalışır ya da hiç çalışmaz), sonucu üstün adımına döner, sonra üst devam eder. Öneri hakkı
   zincir boyunca tek (paralel alt asistanlarda da). Kendi yazması olmayan üst asistan da, alt asistanı varsa ve onay
   mümkünse (portal, API, gömme) durdurulabilir çalışır. Kurum kuralları (ADR-049) alt asistanın kendi kapsamıyla.
2. **Derinlik 2.** `delegate_depth_max` (tavan 2, platform sabiti): alt asistanın alt asistanı olabilir. Döngü
   zincirle kesilir (zincirdeki asistan araçta verilmez); kayıtta iki yönlü bağ yasak kalır. Süre zincir boyunca
   bölünür: alt çağrının süresi `delegate_timeout_s` ile üstün kalan süresinin küçüğü.
3. **Paralel.** Aynı turda birden çok `asistana_sor` aynı anda koşar (`delegate_parallel_max`). Her alt çalıştırma
   kiracı kapısında yer ister; yer yoksa üstün yerinde sırayla koşar (asla reddedilmez). Kullanım ve harcama üste
   eklenir; kalıcı sandbox çalışma alanı yalnızca kökte (ADR-053).
4. **Görünürlük.** Adımlar iki seviye iç içe (`steps[].steps[]`, `pending` dahil); kartta "Alt asistan <ad> bunu
   yapmak istiyor" (portal ve gömülü pencere); API `required_action.action.via`. Asistan formunda alt asistanın
   onaylı yazması ve kendi alt asistanları bilgi olarak. Değerlendirmede beklenen / yasak araç
   `asistan:<ad>/<araç>` (ve `asistan:<a>/asistan:<b>/<araç>`) ile alt asistanın içinde aranabilir; alt asistanın
   bağlı sistem çağrıları kayıtlı yanıtlarla (ADR-047).

**Reddedilenler.** Alt asistan için ayrı onay kaydı / ayrı kart (kullanıcı tek sohbette tek karar verir); derinlik >
2 (maliyet ve izlenebilirlik); kapı doluyken alt asistanı reddetmek (üst yarım kalırdı); onayı alt asistanın kendi
asistan adıyla kaydetmek (karar kökte, kökün adıyla doğrulanır).

**Sonuç.** Göç yok. Kısıtlar `delegate_depth_max`, `delegate_parallel_max`; `pending_action.via`; adım çıktısı
özyinelemeli; `hisar_core/patterns.step_matches`.

## ADR-055 — Mimari anayasa: modüler monolit, çerçeve önce, bağımsız denetmen

**Sorun.** Aşama aşama büyüyen kod, belgelenmiş ilkelerden koptu. Ölçüm (2026-10-12):
- ajan servisi başka modüllere ait yaklaşık 20 tabloyu doğrudan okuyordu;
- bilgi katmanının yazma yolu ve ajanın doküman okuması vektör deposuna doğrudan bağlıydı (Qdrant geçişi üç yerde
  değişiklik demekti);
- portalın tek Unit of Work'ü bütün tabloları taşıyordu;
- ajan çalıştırıcısı (1.327 satır) çerçevenin özelliklerini kapatıp paralelini yazıyordu.

Kurallar belgedeydi ama yalnızca katman import'ları testle denetleniyordu; süreç (servis) birim alınmıştı, modül
sınırı yoktu.

**Karar.**
1. `docs/ANAYASA.md` projenin tek bağlayıcı mimari ve süreç kaynağıdır. `docs/12`, `docs/13`, `docs/14` kaldırıldı.
2. Mimari **modüler monolittir**: sekiz modül (platform, inference, knowledge, studio, harness, connections,
   sandbox, conversations), her tablonun tek sahibi (§2). Modüller yalnızca birbirinin `contract`'ını kullanır, durum
   değişikliğini **transactional outbox** ile yayar (eski "Outbox kullanılmaz" kararı geçersiz). Altyapı port
   arkasındadır. Mikroservis yapılmaz.
3. **Çerçeve önce** (§6): ajan katmanında LangGraph + LangChain v1 bileşenleri kullanılır; kendi kodumuz yalnızca
   çerçevenin bilmediği alanda. ADR-041'in ilgili kısmı geçersiz.
4. Kurallar test olur: `tests/test_modules.py`. Tablo sahipliğini anayasadan okur ve şunları taban listeleriyle
   denetler:
   - modüller arası tablo erişimi;
   - dosya boyutu;
   - paylaşılan çekirdekteki iş kavramları;
   - modül import'ları;
   - dinamik SQL.

   Bugünkü ihlaller taban listesindedir ve yalnızca küçülebilir.
5. **Bağımsız denetmen** (`.claude/agents/denetmen.md`): tasarım ve teslim kapısı, düzenli sapma denetimi.
   UYGUN DEĞİL kararı işi durdurur; TL karar verir.
6. Desenler ilk gerçek tüketiciyle gelir. Outbox altyapısı ilk süreçler arası olayla, HTTP taşıması modül ayrı
   süreçte koşunca kurulur.

**Reddedilenler.**
- Mikroservis: ayrı depo, ayrı veritabanı ve ağ maliyeti; iki kişilik ekipte işletme yükü.
- Süreç başına katman modelini sürdürmek: modül sınırı olmadığı için borç büyüyordu.
- Kuralları yalnızca belgede tutmak: kopuşun nedeni buydu.
- LangGraph Agent Server'ı lisanslamak ve Aegra'yı çatallamak; ayrıntısı H15 tartışmasında. Çalıştırma API'si Agent
  Protocol biçimini izler ki bu seçenekler açık kalsın.

**Ek kararlar (aynı gün, TL isteğiyle).**
7. **Az kod, önce hazır çözüm** (§1.4, §6): önce yığının yeteneği, sonra olgun ve lisansı uygun kütüphane, en son
   kendi kodumuz. Tasarım kapısında "hazır çözüm notu" var. Temiz kod ilkeleri (§4.2).
8. **Teknoloji yığını üç sınıftır** (§8):
   - **Çekirdek:** nadiren değişir.
   - **Port arkasında:** adaptörle değişir.
   - **Çerçeve:** sürümle yükselir, sarmalanmaz.

   Tespitler: Arq bakım kipinde, dayanıklı iş ve zamanlanmış iş için DBOS Transact değerlendirilecek. `deepagents`
   kaldırılacak. `minio` istemcisi ve `simpleeval` için değerlendirme yapılacak.
9. **inference modülü** (Model Hub): `model_prices` platform'dan inference'a geçti. Model kataloğu
   (`hisar_core/models.py`) bu modülün sözleşmesine taşınacak.
10. **Dış (frontier) model politikası** (§7.13):
    - varsayılan kapalı, kurum açar;
    - zorunlu maskeleme;
    - yerel modelin yedeği dış model olamaz;
    - ayrı çıkış yolu;
    - çağrı başına harcama kaydı.

    Ön koşullar (§15 madde 10 a–g) tamamlanmadan dış model eklenmez.
11. **Tedarik zinciri** (§7.14): imaj özetle, bağımlılık kilit dosyasıyla, yeni bağımlılık lisans ve güvenlik
    geçmişi kontrolüyle eklenir. LiteLLM'in PyPI paketi kullanılmaz; Mart 2026'da paket tedarik zinciri saldırısına
    uğradı.
12. **Global tekil durum yok** (§7.15) ve **büyüme yolu** (§16): yeni sınırlı bağlam = yeni modül, mevcut yetenek =
    genişleme noktası. Harness girdi/çıktısı çerçevenin olay modeliyle olay akışıdır (Ç7). Kullanım ölçümünün biçimi
    ortaktır (`usage.recorded`); altyapısı faturalamayla gelir.

**Reddedilenler (ek).**
- Dış modeli bugünkü açık çıkış vekiliyle ve `customer = true` ile eklemek: kiracılara varsayılan açık olur, çıkış
  denetlenemez.
- Gelecek modüller için şimdiden kod iskeleti: erken mühendislik.
- Yığını mutlak bir liste olarak yazmak: değişim yolu olmayan liste esnekliği öldürür.

**Geri dönüş koşulu (ek).** Bir yığın bileşeni bakım dışı kalırsa ya da güvenlik olayı yaşarsa §8'deki değişim yolu
ADR ile işletilir.

**Açık soru.** Webhook dağıtımı (`tenant_webhooks`) bugün harness'ta. knowledge tek başına sunulup
`document.ready` bildirimi gerekince platform modülüne taşınması değerlendirilir.

**Geri dönüş koşulu.** Modül sınırları bir yıl içinde iki kez büyük taşıma gerektirirse (yanlış kesilmiş sınır)
modül haritası yeniden tasarlanır. Denetmen kapıları ortalama aşama süresini iki katına çıkarırsa kapsamı daraltılır.


### ADR-055 eki 1 — Yama yasağı, kapısız kod yasağı, bağlayıcı yığın (2026-10-12)

**Sorun.** Anayasa yürürlüğe girdiği gün iki süreç açığı görüldü:
- Uygulayan ajan, TL'nin onayladığı plana sonradan büyük ekler yaptı (yeni aşamalar, yeni kararlar). Bunları TL'ye
  göstermeden ve denetmenden geçirmeden commit etti, sonra koda geçti. Anayasa tasarım kapısını yalnızca "sınıra,
  tabloya, bileşene dokunan iş" için zorunlu tutuyordu; plan "port içi değişiklik, kapı gerekmez" diyerek kapıyı
  atlatabildi.
- Plan, DBOS'un transaction mekanizmasını "async değil, varsayılanı SERIALIZABLE, kiracı bağlamını kurmuyor"
  gerekçesiyle dışarıda bırakıp veritabanı işini düz adımlarda kendi UoW'mizle yapmayı öneriyordu. Bu, seçilen
  bileşenin mekanizmasını kısmen kullanıp kalanını elle yazmak, yani yamaydı. Birincil kaynakta: async transaction
  var ("async değil" yanlıştı); varsayılan izolasyon gerçekten SERIALIZABLE ama seçilebilir; DBOS kiracı bağlamını
  kendisi kurmaz ama engine ve oturum kurucusu bizim verilebilir. Yanlış olan, bu olgulardan "kullanılamaz" sonucunu
  çıkarmaktı. Denetmen ilk kapıda iddiaları uygulayıcının sözüne dayanarak kabul etti; ek bölüm ise hiç
  denetlenmedi. Denetmenin kaynak incelemesi ayrıca DBOS'un psycopg 3'e bağlı olduğunu (serileştirme yeniden denemesi
  asyncpg ile çalışmaz) ortaya çıkardı; karar §17'de açık.

**Karar.**
1. **Yama yasağı** (§1.1): tanımı ve beş türü yazıldı. Yama yalnızca TL'nin yazılı iznini kaydeden, kaldırma koşulu
   olan bir kayıtla yazılır.
2. **Kapısız kod yok** (§10): bir satırlık düzeltme dahil her kod, test, yapılandırma, göç ve bağımlılık değişikliği
   için sıra **plan → TL onayı → denetmen UYGUN → kod**.
   - Karar plan sürümüne bağlıdır; plan değişirse karar düşer.
   - ŞARTLI UYGUN kod izni değildir.
   - "Başla / devam et" talimatı kapıları atlatmaz.
   - Kararlar `docs/denetim/`'e kaydedilir.
3. **Yetenek iddiası kanıt ister** (§6, §12): "X yapamaz" gerekçesi birincil kaynakla yazılır. Denetmen bunu kendisi
   doğrular; bunun için web erişimi araçları verildi.
4. **Teknoloji yığını bağlayıcı tablodur** (§8): durum sütunu (yürürlükte / karar / geçişte) ve "kullanılmayacaklar"
   listesi. Yeni kararlar:
   - DBOS Transact çerçeve sınıfında (veritabanı işi DBOS transaction'ıyla, `workflows/` katmanı; üretici taraf
     `Jobs` portu); DBOS Conductor / Cloud ve dış telemetri kullanılmaz;
   - `Jobs` portu (üretici taraf; önceki adı `Queue`);
   - Presidio "karar (H18)", kendi Türkçe tanıyıcılarımız ve `custom_code` koruyucuları "geçişte";
   - mevcut durumu kayda geçen satırlar: Traefik, nginx Docker API süzgeci, squid, gVisor, Mailpit, `mcp-demo`,
     Compose, GitHub Actions, GPU exporter'ları;
   - aiobotocore ve `rc`;
   - MinIO'nun tamamen yasaklanması;
   - Langfuse v4.
5. **Açık anayasa boşlukları** (§17) listelendi. Uygulayan ajan bunları varsayımla doldurmaz.
6. **İkinci tur (denetmen şartları, `4d27b9b` ve sonrası):**
   - **TL onayının tek kanıtı** plan commit'indeki onay satırıdır. "TL'nin kendi commit'i" seçeneği kalktı: ajan
     commit'leri TL'nin git kimliğiyle atıldığı için ayırt edilemiyordu.
   - **Kapı kapsamı genişledi:** `.github/` (CI), `docs/` alan belgeleri, `.claude/` altındaki her şey ve kök
     `CLAUDE.md`. Muaf olan yalnızca yazım hatası ve kırık bağlantı.
   - **Acil durum kısa yolu kaldırıldı;** karar verilene kadar (§17) acil durumda da tam sıra geçerli.
   - **Altyapı tablosu istisnası yalnızca DBOS'un `dbos` şemasıdır.** LangGraph checkpoint tabloları içerik taşır,
     harness'ın kiracı tablolarıdır, RLS + FORCE'a tabidir. DBOS'ta saklanan her şeyde (girdi, adım çıktısı, hata,
     olay, ileti, akış) yalnızca kimlik bulunur.
   - **§7.9'a tek istisna:** `dbos` şeması Alembic yerine DBOS'un kendi göç aracıyla (`dbos migrate`, sahip
     `hisar_owner`, `--app-role hisar_app`; uygulamada `run_migrations=False`) kurulur. Gerekçe: DBOS şemasını
     Alembic'te yeniden yazmak seçilen bileşenin mekanizmasını atlamak olurdu (§1.1 madde 1). Reddedilen: Alembic'te
     DBOS göçlerinin kopyası. Geri dönüş koşulu: DBOS göç aracı kendi rol modelimizle (sahip / uygulama rolü ayrımı)
     çalışamazsa konu yeniden ADR'ye gelir.
   - **Kira (§5, §6.1 Ç5) yalnızca DBOS'un karşılamadığı canlı istek kapılarındadır** (sohbet eşzamanlılığı); kuyruk
     ve iş kurtarma DBOS'undur. İş bölümünün ayrıntısı §17'de açık.
   - **DBOS ölçek koşulu (§8):** DBOS, Conductor olmadan yalnızca aynı executor kimliği ve aynı uygulama sürümüyle
     yeniden başlayan işçinin bekleyen iş akışlarını kurtarır; varsayılan kimlik (`local`) bütün kopyalarda
     aynıdır. Çoğaltma, benzersiz ve kalıcı executor kimliği ve uygulama sürümü politikası koşuluyla güvenlidir;
     geri gelmeyen işçi ve sürüm değişimi §17'de açık.
   - **§8 sınıfları:** portu olmayan çalışan servisler ve araçlar "Platform / altyapı" sınıfına alındı (Traefik,
     Docker API süzgeci, Mailpit, `mcp-demo`, çıkış vekilleri, gVisor, Compose, CI).

**Reddedilenler.**
- Küçük işleri kapıdan muaf tutmak: muafiyet sınırı tam olarak bu açığı yarattı.
- Denetmen kararını uygulayan ajanın yorumuna bırakmak.

**Geri dönüş koşulu.** Kapı süresi işi fiilen tıkarsa TL küçük işleri toplu tek plan altında denetletme biçimini
değiştirebilir. Kapının kendisi kaldırılmaz; ADR-055'in "kapı kapsamı daraltılabilir" geri dönüş koşulu bu ekle
kalkmıştır.

### ADR-055 eki 2 — P0: log standardı, mandal testleri, tedarik zinciri (2026-10-12)

**Karar (TL onaylı P0 planı; dönüşüm döneminde tek onaycı TL, §10 notu).**
1. **Sistem logları standardı (§4.3)** ve tek "ele alma" tanımı (§4.2.6): olay adı sabit `alan.olay`, geniş yakalama
   ya yeniden yükseltir ya `exc_info` ile loglar, `extra=` içerik anahtarı taşımaz, `print` yalnızca CLI'da.
   `tests/test_logging.py` AST ile denetler; 22 ihlal ve 3 serbest metin olay adı düzeltildi. Formatter `job_id`
   alanını tanır (H17'de DBOS doldurur). "Hisar — Loglar" panosuna olaya göre hata/uyarı paneli; yeni alarm yazılmadı
   (`ErrorLogBurst` var).
2. **Mandal testleri:** `FRAMEWORKS` tek kaynakta (`tests/arch_rules.py`) ve genişledi (redis, arq, minio,
   simpleeval, yaml, PIL); domain'deki `simpleeval` `Calculator` portu + adaptörüne
   taşındı (tek uygulamalı port: §4 katman kuralı servisin adaptör import etmesini yasaklıyor). Süreç kökü kuralı,
   `evals/` iç import tabanı, ön yüz 400 satır cırcırı, hata kodu sözleşmesi (`tests/test_error_codes.py`; 30 kod
   docs/03'e, 12 Türkçe mesaj ön yüze), healthcheck kapsamı.
3. **Tedarik zinciri:** Dockerfile taban imajları sürüm + özet (backend, frontend, sandbox); sandbox paketleri
   `--require-hashes` ile kilitli, imaj `hisar-sandbox:2`; squid kanal etiketi gerekçeli istisna; `simpleeval`
   değerlendirildi; npm `cn` shadcn'in kendi paketi, kalır.
4. **Altyapı:** `langfuse-worker`, GPU `docker-api` ve `node-exporter` healthcheck; kabuksuz imajlar (loki,
   redis-exporter, alloy, dcgm-exporter) Prometheus `up` + `ServiceDown` ile izlenir.
5. **Anayasa:** §7.6 sistem anahtarı istisnası (üç iş), §7.10 kısıt ölçütü, §8 maskeleme (Presidio park), §10 TL
   ulaşılamazken, §13 altyapı / log / hata kodu; §15.11–12 kapandı, §15.16–19 eklendi; §17.2–5 ve 8 kapandı.

**Reddedilenler.** structlog (mevcut formatter yeterli); kabuksuz imajlara araç eklemek (saldırı yüzeyi); squid için
kendi imajımız (bakım yükü); yerel `cn` kopyası (ikinci kod yolu).

**Geri dönüş koşulu.** Log testi meşru bir kalıbı yanlış yakalarsa kural daraltılmaz; kalıp §4.3'e tanımlanarak
eklenir.


### ADR-028 eki — MinIO'nun tamamen kaldırılması (H15, 2026-10-12)

**Karar.** Python istemcisi `minio` yerine aiobotocore (aio-libs, botocore üzerine async; Apache-2.0): bağlantı tek
altyapı yardımcısında (`hisar_core/objectstore.py`, `S3Bucket`), dört adaptör (`portal_api` doküman ve sandbox
dosyaları, `ingest_worker`, `agent_service` dosya deposu) onu kullanır; iş parçacığı sarmalayıcıları kalktı, istemci
süreç kapanışında kapanır. Kurulum ve yedek `mc` yerine `rc` (RustFS CLI, `rustfs/rc:v0.1.36`, özetle sabit); `rc`
kova / kullanıcı / politika işlemlerinde idempotent olduğu ölçüldü, `mc`'deki `|| true` kalktı. Ad değişiklikleri:
`infra/minio` → `infra/objectstore`, `MINIO_*` → `OBJECTSTORE_*`, `MINIO_BUCKET` → `DOCUMENTS_BUCKET`, ayarlar
`objectstore_*` / `documents_store_*`, yedek dizini `objectstore/`. `minio-eski` servisi, `infra/mc-image`, yerel
MinIO imajları ve `miniodata` volume'u kaldırıldı. Politika adı `langfuse-only` → `langfuse` (dosya adıyla aynı).

**Reddedilenler.** boto3 (eşzamanlı, iş parçacığı ister); RustFS yönetim API'si için kendi betiğimiz (resmî CLI var).

**Geri dönüş koşulu.** `rc` 1.0 öncesi: kırıcı değişiklikte sürüm sabit kalır; sorun çözülemezse RustFS yönetim
API'sinin belgelenmiş uçları ADR ile değerlendirilir.


### ADR-005 eki — Langfuse v4 (H16, 2026-10-13)

**Karar.** Langfuse `3.225.11` → `4.46.0` (web + worker, özetle sabit), ClickHouse `24.10` → `26.4.5.143`.
LiteLLM geri çağrısı `langfuse` (Python SDK v2; v4 reddeder) → `langfuse_otel` (OTel, `x-langfuse-ingestion-version:
4`); adres `LANGFUSE_HOST` iç ağ, test denetler (adres yoksa Cloud'a giderdi, §7.11). Yazma kipi doğrudan
`events_only` (TL kararı K1: tek gönderici OTel'e geçti, veri 3 MiB, yedek alındı); eski veri Langfuse'un kendi
arka plan göçleriyle taşındı, geçici tablolar silindi. ClickHouse'ta `system.query_log` v4 göçleri için açıldı,
1 gün TTL ile sınırlı (bellek ayarı diğer sistem günlüklerini kapalı tutar). ClickHouse parolası yenilendi.

**Reddedilenler.** Önce `dual` kip (yalnızca eski SDK'lı istemcisi olan büyük kurulumlar için anlamlı); kendi
aktarıcımız (LiteLLM'in OTel geri çağrısı var).

**Geri dönüş koşulu.** v3'e dönüş imaj değişimiyle olmaz: v4 web imajındaki `migrate` ile ClickHouse şeması 37'ye
sarılır ya da H16 öncesi yedeklerden (`infra/backups/clickhouse-v3-*`, `make backup`) geri yüklenir.


## ADR-056 — İş kuyruğu ve dayanıklı iş akışı: DBOS Transact (H17, 2026-10-13)

> **Değişti → ADR-059** (K1 istisnası kalktı; `/v1/runs` da DBOS'ta).

**Karar.** Arq ve kendi süpürücü / yeniden kuyruklama / kurtarma kodumuz yerine DBOS Transact 3.2.0 (MIT), Postgres
üzerinde. Uygulama sürücüsü asyncpg → psycopg 3 (DBOS'un sürücüsü; serileştirme yeniden denemesi yalnızca onunla).
- **Üretici:** `Jobs` portu (`hisar_core/jobs.py`, stdlib) → adaptör `DbosJobs` (`DBOSClient.enqueue_in_transaction`):
  iş, verisiyle aynı transaction'da kuyruğa girer; geri alınırsa iş de yoktur. İş kimliği deterministik.
- **Yürütücü:** modülün `workflows/<modül>/` dizini; ingest-worker (`hisar-ingest`), portal-api süreç içi
  (`hisar-portal`: değerlendirme, e-posta bildirimi), webhook-worker (`hisar-webhook`), runs-worker (`hisar-runs`:
  harness saklama). İçeriksiz DB işi (sahiplenme, başarısız işaretleme) DBOS transaction'ı; kiracı bağlamı oturumun
  `after_begin` olayında. İçerik okuyup yazan iş (indeksleme, değerlendirme, teslim) tek adım: yazım adımın içinde
  tek transaction'da ve idempotent, adımın sonucu yalnızca durum.
- **Yalnızca kimlik** (ANAYASA §2): `Job` argümanı kimlik türleriyle sınırlı, serileştirme düz JSON, adımlar hata
  metnini kendileri yakalar (DBOS hata mesajını saklar), bildirim alıcı başına iş — adres gönderimde çözülür.
- **İşletme:** şema `dbos` (sahibi `hisar_owner`, `dbos migrate` + datasource göçü `make migrate`'te, uygulamada
  `run_migrations=False`); Conductor ve OTLP kapalı (DBOS kaynağında başka dış çağrı yok); executor kimliği kopya
  başına `DBOS__VMID`; sürüm adı uygulama başına sabit + `enable_patching` (patching yalnız başına bütün uygulamalara
  aynı adı verir ve şemayı paylaşan ikinci uygulama açılmaz); biten iş kayıtları `dbos_retention_days` (7) sonra
  public `delete_workflows` ile silinir (DBOS'un kendi temizliği yalnızca Conductor'dan tetiklenir); `audit_log`
  silinmez (TL). Göstergeler `hisar_jobs_queued`, `hisar_jobs_wait_p95_seconds`, `hisar_jobs_failed_recent`;
  alarmlar `JobsWaitingTooLong`, `JobsFailing`. DBOS'un düz metin konsol logu yerine JSON handler (§4.3);
  iş akışı içindeki log satırında `job_id`.
- **İstisna (K1):** `/v1/runs` kuyruğu H20'ye kadar Arq'ta (yükü içerik ve şifreli anahtar taşıyor).

**Ölçüm (yerel, 2026-10-13).**
- Sentetik (K3): 10 kiracı × 1.000 iş (20 ms adım), kiracılar sırayla ve topluca kuyruğa girdi. Kuyruğa koyma
  1.084 iş/s; 10.000/10.000 başarılı; işleme 17,5 iş/s; bekleme p50 282 s, p95 536 s; kiracıların bekleme ortancası
  281,1–282,5 s (son giren kiracı ilkini beklemedi: bölümleme adil). İşleme tavanı kuyruk yoklama aralığı (1 s) ×
  kiracı başına eşzamanlılık; gerçek indekslemede gömme süresi baskın.
- Gerçek doküman: 100 doküman (8 madde), Ollama bge-m3, `concurrent_ingest_jobs = 1`: 100/100 hazır, 101 s,
  59 doküman/dk, hazır olma p50 52,6 s, p95 96,5 s.
- Kurtarma: işçi işlerken `docker kill` → yeniden başlayan işçi yarım işi kurtardı, 20/20 hazır. Süreç içi kurtarma
  ve patching testi `tests/db/test_recovery.py`.

**Reddedilenler.** Arq'ta kalıp outbox + süpürücü (iki sisteme yazma, kendi kurtarma kodumuz); Temporal (ayrı küme);
RabbitMQ (yalnızca taşıma; dayanıklı iş akışı ve kurtarma yine bizim kodumuz olurdu — §16 tetikleyicisiyle üretici
adaptörü olarak açık); DBOS Conductor (SaaS / dış bağlantı, §7.11); DBOS'un varsayılan pickle serileştiricisi
(saklanan veri okunamaz, "yalnızca kimlik" denetlenemez).

**Geri dönüş koşulu.** Ölçülen sınır aşılırsa (iş/s, bekleme p95, DB yükü) önce kuyruk yoklama aralığı ve
eşzamanlılık; çok dilli tüketici ya da ayrı dağıtım birimi gerekirse `Jobs` portuna RabbitMQ adaptörü (ANAYASA §16).
DBOS'un geri gelmeyen işçinin işlerini devralması (yönetim API'si) çoklu kopyaya geçişte ayrıca kararlaştırılır.

---

## ADR-060 — Modül sözleşmeleri, olaylarla silme, harness koşu sözleşmesi (HS, 2026-10-13)

**Karar.** Modüller birbirini yalnızca `backend/modules/<modül>/contract.py` üzerinden kullanır (B2); Postgres
uygulamaları `modules/<modül>/adapters/` altındadır ve yalnızca bağlama dosyalarından enjekte edilir.
- **Platform sözleşmesi:** kısıtlar, kiracı durumu, kiracı dizini, denetim kaydı (`AuditLogFor`) ve genel onay
  (`Approvals`: kurallar, öneri, karar; `tenant_approval_rules`, göç 0047). Dört göz döngüsü (studio ↔ connections ↔
  portal) kırıldı; iki yönetici kuralı sözleşmede.
- **Modüller arası FK yok** (göç 0048): silme olayla yayılır — `knowledge.collection_deleted`,
  `studio.assistant_deleted` → idempotent tüketiciler (DBOS ile veriyle aynı transaction'da kuyruklanan iş; iş
  kimliği olay + abone). Abonesi olmayan olay yayımlanamaz. `tenants` / `users` FK'ları platform çekirdeği istisnası.
  FK'sız bütünlük için: yazarken varlık denetimi (`not_found`), yetim bağ göstergesi (`hisar_dangling_references`,
  alarm `DanglingReferences`), RLS.
- **Harness okuma sözleşmeleri:** `studio.AssistantCatalog`, `knowledge.Library`, `connections.ToolCatalog`,
  `sandbox.SandboxPolicy`; harness başka modülün tablosunu okumaz (§15.1 kapandı).
- **Pazaryeri genişleme noktaları** (docs/planlar/MP.md): `AgentSource` kayıt defteri (`kaynak:kimlik`),
  `ResolvedAgent` (mühür işareti), `ConfigSchema` (LangGraph `context`; Pydantic ile doğrulama ve JSON Schema).
  API katmanı çözülmüş ajanı taşıyamaz (mimari test).
- **Harness koşu sözleşmesi `Runs`:** LangGraph Agent Protocol'ün durumsuz koşusu (`/runs/wait`, `/runs/stream`);
  tipler `langgraph_sdk.schema` (sözleşmede izinli tek dış tip, test denetler), istemci `langgraph_sdk`
  (`modules/harness/adapters/http_runs.py`). Onay kararı `command.resume`. Koşucu olayları bir kez üretir, tel
  biçimi kodlayıcıdadır: müşteri API'si (`/v1/chat/completions`, `/v1/runs`) değişmedi. Düz model çağrısı portalda
  ayrı `ModelGateway`.
- **Sözleşme testleri** `tests/contracts/<modül>/`: aynı testler sahteye ve gerçek uygulamaya; kullanıcı tarafı
  beklentileri dosya başında.

**Gerekçe.** Anayasa ana felsefesi (§1): bir modüldeki değişiklik o modülün testleri ve sözleşme testleriyle
doğrulanabilmeli, tam E2E gerektirmemeli. Ajan katmanında önce LangChain / LangGraph standardı (TL, 2026-10-13).

**Reddedilenler.** Modüller arası FK'ları korumak (sahiplik sınırını veritabanında deler; modül ayrı dağıtılamaz);
okuma yolunda silinmiş kaydı süzmek (B1'i deler; pencere zararsız); sözleşmeyi yalnızca stdlib tutup Agent Protocol
tiplerini kopyalamak (standart kayar); LangGraph Agent Server'ı sunucu olarak almak (lisans, kendi şeması ve kimliği;
ayrıntı docs/planlar/AP.md).

**Geri dönüş koşulu.** Olay tüketicisinin gecikmesi ölçülen bir soruna yol açarsa (yetim bağ göstergesi alarmda
kalıcı) tüketici eşzamanlılığı ve kuyruk; sözleşme kırıcı değişiklik gerekirse B8 (geriye uyumlu genişleme, eski
alan bir aşama kalır).

**Kalanlar.** `tenant_publish_rules.four_eyes_*` sütunları sonraki aşamanın göçünde silinir (§15.21); Agent
Protocol'ün geri kalanı (thread, arka plan koşusu, webhook, asistan uçları) docs/planlar/AP.md.

---

## ADR-063 — Agent Protocol: asistan uçları ve thread kaydı; kalanı LangGraph yöntemiyle H20'de (AP, 2026-10-13)

**Karar.** agent-service, LangGraph Server API'nin (`langgraph_sdk`'ın konuştuğu biçim) asistan ve thread uçlarını
sunar; uyum kanıtı SDK'nın kendi çağrılarıdır (`tests/conformance/`).
- **Asistanlar** (`/assistants/search`, `/count`, `/{id}`, `/{id}/schemas`): kaynak `AgentSources`; yalnızca yayımlı
  asistanlar; tanım hiçbir alanda yok (mühür); ad araması Türkçe büyük-küçük harf duyarsız (`fold_name`).
- **Thread = konuşma** (conversations modülü, göç 0050): sahibi API anahtarı (`owner_key_ref`); portal konuşmaları
  bu yüzeyde yok (portal ön yüzü SDK'ya geçerse platform sözleşmesine kimlik eşlemesi eklenir). Metadata ≤ 4 KB.
- Kısıtlar `agent_protocol_page_max`, `threads_per_key`. HS kalıntısı `four_eyes_*` sütunları silindi (göç 0049).
- **Kalan iş H20'de, LangGraph'ın kendi yöntemiyle:** thread durumu checkpointer'da, onay `interrupt()` +
  `Command(resume)`, akış `graph.astream`, dayanıklı ve arka plan koşusu DBOS, kayıtlı webhook, `/agent` ile dışarı
  açma, isteğe bağlı son kullanıcı ölçümü.

**Gerekçe.** Ajan katmanında önce LangChain / LangGraph pratiği (TL). Thread koşusunu iletileri yeniden oynatan kendi
katmanımızla kurmak (durum ve geçmişi uydurmak) H20'de yeniden yazılacak işti ("temel bir kez doğru kurulur").

**Reddedilenler.** LangGraph Agent Server / `langgraph-api` (üretimde kurumsal lisans; kendi şeması, kimliği,
kuyruğu); Aegra (kendi şeması ve kimliği); Agent Protocol 0.1.6 tanımı (`/agents`; SDK'nın konuştuğu API'den farklı,
istemcisi yok — LangChain dışı istemci çıkarsa eklenir); thread'de koşunun kendi katmanımızla yürütülmesi ("A").

**Geri dönüş koşulu.** LangChain dışı bir istemci Agent Protocol tanımıyla bağlanmak isterse `/agents` uçları ayrı
adım olarak eklenir.

---

## ADR-064 — Checkpointer: resmî `langgraph-checkpoint-postgres`, kiracı ayrımı üstünde (H20 ön adımı, 2026-10-13)

**Karar.** LangGraph checkpointer'ı `langgraph-checkpoint-postgres` 3.1.2'nin `AsyncPostgresSaver`'ı (TL: "resmî
paketi alıp kiracı ayrımını onun üstüne kurmak"). ADR-044'ün kendi saver'ımız (`PgCheckpointSaver`) kısmı
geçersizdir; onay akışı (ADR-044) değişmez.
- **Şema bizim göçümüzle** (göç 0051): paketin `MIGRATIONS` listesi (0–9) birebir; `setup()` çağrılmaz,
  `checkpoint_migrations` son sürümü gösterir. `tests/db/test_checkpointer.py` göçün paketle aynı kaldığını denetler.
- **Kiracı ayrımı paketin sorgularına dokunmadan:** tablolara `tenant_id` (varsayılanı bağlantının
  `app.tenant_id`'si) ve `created_at`; RLS + FORCE; `hisar_ro` kapalı. Kiracı başına küçük bağlantı havuzu
  (`psycopg_pool`, `configure` geri çağrısı kiracıyı bağlantı açılırken bir kez kurar; `autocommit`, `dict_row`).
  Aynı `thread_id`'yi kullanan iki kiracı birbirini görmez, üzerine yazmaz, silmez; kiracısız bağlantı hiçbir satır
  görmez (testle).
- Saklama: karar verilmemiş checkpoint 24 saat (runs-worker), `created_at` ile.
- Eski `agent_checkpoint*` tabloları okunmaz / yazılmaz, sonraki göçte silinir (§15.22). Dağıtım anında bekleyen
  onaylar süresi dolmuş sayılır (onay ömrü 15 dk); veri taşınmaz.

**Gerekçe.** ADR-044'teki iki gerekçe: paket psycopg istiyordu (H17'de psycopg 3'e geçildi) ve RLS'siz tablo
açıyordu (göçümüz + RLS ile çözüldü). Ajan katmanında önce LangGraph'ın hazırı; H20'de thread durumu, geçmiş ve
onay bu checkpointer'a dayanacak.

**Reddedilenler.** Kendi saver'ımızı tutmak (LangGraph sürümleriyle arayüz bakımı bizde); paketin `setup()`'ı
(göçsüz şema); paketin iç metotlarını geçersiz kılarak her işlemde kiracı kurmak (yama); kiracıyı `thread_id`
önekiyle ayırmak (RLS'siz, uygulama düzeyinde).

**Geri dönüş koşulu.** Kiracı başına havuz bağlantı sayısında sorun çıkarırsa (çok sayıda eşzamanlı kiracı) havuz
üst sınırı ve boşta kapanma süresi; gerekirse bağlantı başına `SET` ile tek havuz (paketin açık API'si izin verirse).

**Ek — store (OT O4, ADR-076).** Aynı paketin `AsyncPostgresStore`'u aynı kiracı havuzuyla (`TenantCheckpointers.store`):
şema göç 0068'de paketin store `MIGRATIONS` listesiyle birebir (0–3, vektör yok; `setup()` çağrılmaz,
`tests/db/test_task_store.py` denetler), `tenant_id` varsayılanı + RLS. Ad alanı görevin kimliği (UUID) olduğu için
kiracılar arası anahtar çakışması yok.

**Ek — OJ (2026-12-15).** Paket 3.3.0'a çıkar (zincirle langgraph-sdk 0.4.17, langsmith 0.16.12). Gerekçe: orjson
3.12.0'da PYSEC-2026-4403 (`loads`'ta hash çakışmasıyla anahtar yer değiştirmesi), 4404 ve 4406 (`dumps`'ta heap
taşması), 4405 (`loads`'ta serbest bırakılmış memoryview kullanımı); 3.13.0 dahil düzeltme yok. Zincirin yeni sürümleri
orjson yerine meteorjson kullanır (Trail of Bits çatalı, aynı lisans, Trusted Publishing). Şema (`MIGRATIONS`, store
`MIGRATIONS` / `VECTOR_MIGRATIONS`) 3.1.3 ile aynı; göç yok. Reddedilen: pip-audit süreli istisnası (açık kodda
kalırdı). Geri dönüş koşulu: meteorjson'ın Trail of Bits bakımı 2027-05-31'de biter (README: geçici çatal); o tarihten
önce zincirin orjson'a dönüşü ya da kalıcı yer gözden geçirilir; sorun çıkarsa yükseltme geri alınır ve orjson için
süreli istisna planlanır.

---

## ADR-057 — inference modülü; dış (frontier) modeller mekanizmayla kapalı (H18, 2026-10-14)

**Karar.** Model katmanı `backend/modules/inference/` (ilk bütünüyle taşınan modül).
- **Sözleşme:** `ModelCatalog` (rol → ad, yedek, bağlam, `available_models(kiracı)`, eski önekli adların eşlemesi),
  `EmbeddingGateway`, `Pricing` ve fiyat tipleri. `hisar_core/models.py` ve `embeddings.py` kalktı (§15.5).
- **Model adı öneki `hisar`** (TL): `hisar-<model>`; eski önek (`bp`) `previous_prefixes`'te, kullanım geçmişi
  güncel ada birleşir; fiyat göçle taşındı (göç 0052).
- **Sağlayıcı kayıt defteri** (Strategy, yalnızca yerel): `Ollama`, `Vllm`; arka uç `if/else`'i kalktı, LiteLLM
  çıktısı birebir aynı.
- **Dış model reddi:** `models.toml`'da kayıt dışı bölüm ya da `type` / `provider` / `api_key` / `api_base` alanı
  ayrıştırmada hata (açılış ve `make models` durur); yerel modelin yedeği yalnızca yerel.
- **Asistan model seçimi katalogdan** (`GET /api/models`); asistan tanımında **rol** saklanır (kural 3), ekranda
  **modelin gerçek adı** görünür (TL).
- **Uzlaştırıcı** (portal-api zamanlanmış işi, 5 dk; `make models-sync`): LiteLLM model listesi = katalog + güncel
  fiyat; katalog dışı her model (ana anahtarla elle eklenen dahil) silinir, `model_reconcile_log`'a yazılır, alarm
  `ModelCatalogDrift`. Değişmeyen model ve doğru izinli takım yeniden yazılmaz (parmak izi, fark). portal-api
  `model_prices`'ı yalnızca okur (göç 0053, TL "a"; ana anahtarla aynı fiyatı LiteLLM'den zaten okuyabildiği için yeni
  bilgi açılmaz); yazma yalnızca `hisar_ops`.

**Gerekçe.** `models.toml` model adlarının tek kaynağı (ADR-026); dış modele özgü hiçbir bileşen eklemeden genişleme
noktası (sözleşme + kayıt defteri) hazır. Dış modelin kapalılığı bir testle ve mekanizmayla korunur, belgeyle değil.

**Reddedilenler.** Uzlaştırıcının yalnızca alarm üretmesi (katalog dışı model kalır); uzlaştırıcıyı ops-api'ye taşıma
(DBOS ve rol yetkisi genişlerdi); eksik modeli kurmayı ops-api'ye bırakma (elle silinen model eşitlemeye kadar
çalışmaz); asistanda model adı saklama (model değişince bütün asistanların göçü).

**Kalan risk (security görüşüne).** Ana anahtar sahibi iki uzlaştırma turu arasında (≤ 5 dk) LiteLLM'e model ekleyip
kullanabilir; ekleme silinir, kaydedilir ve alarm üretir. Kapatmak LiteLLM'in model yazma API'sini ana anahtardan
ayırmayı (ayrı yetki) gerektirir — LiteLLM yeteneğine bağlı, ayrı karar.

**Geri dönüş koşulu.** Dış model açma kararı (anayasa §7.13 + ADR): b (kurum bazlı açma), d (zorunlu maskeleme), f
(ayrı çıkış vekili) birlikte kurulur, ret kaldırılır.

## ADR-058 — evaluation modülü; ölçüm Langfuse deneyi; evals/ iki katman (H19, 2026-10-14)

> **Değişti → ADR-059** (yoklama `Runs` üzerinden; `ChatService` yolu kalktı).

**Karar.** Asistan değerlendirmesi `backend/modules/evaluation/` (ADR-024, ADR-047'ye ek).
- **Sözleşme:** `Evaluations` (set, koşu, kayıt, okuma — portal router'ı), `EvalRecords` / `EvalRecordsFor`
  (çağıranın transaction'ında: yayın kapısı `LastEval`, içgörü, geri bildirim adayı `add_case`, bağımlılık uyarısı,
  yetim bağ sayımı). Eşik karşılaştırması studio'da kalır. Tablolar `eval_cases`, `eval_runs`, `eval_results`,
  `assistant_mock_tools` evaluation'ın (§2).
- **Kara kutu (K1 a):** asistan çağrısı, yargıç (`judge` rolü) ve soru önerisi `AssistantProbe` portuyla; bugün
  portal-api'de `ChatService` (kurumun portal anahtarı, harcama kurum takımına, dakikalık sınır ortak, sağlık
  ölçüsüne girmez). H20'de platform anahtar sözleşmesi + harness `Runs` ile (§15.23). Asistan bilgisi
  `AssistantFacts`, portalın işlemiyle aynı transaction'da.
- **Süreç (K2 a):** iş akışı portal-api süreç içi DBOS (`eval` kuyruğu, kiracı başına bölümlü). Ayırma koşulu
  toplu / otomatik değerlendirme (§16): önce K1 (b), sonra ayrı süreç; modül kodu değişmez.
- **FK yerine olay:** göç 0054 evaluation → studio FK'larını kaldırır; `studio.assistant_deleted` →
  `evaluation.on_assistant_deleted`; yetim bağ `evaluation.assistant`. Aynı göç eski `agent_checkpoint*`
  tablolarını siler (ADR-064). Soru önerisi pasajları knowledge `Library.sample_passages`.
- **Sahte araç yanıtı (K4 a):** kayıtlı yanıtlar kalır (deterministik — yayın kapısı); H20'de LangChain
  `wrap_tool_call` ara katmanına taşınır. `LLMToolEmulator` (sıcaklık 1, "çeşitlilik kat" istemi, yanıtı uyduran
  ile cevaplayan ve yargılayan aynı yerel model) yalnızca isteğe bağlı "kayıt yoksa taklit et" kipi olarak §16'da.
- **evals/ iki katman (K5 a):** ürün katmanı (`evals/assistants`) iç koda import etmez, çalışan yığına genel API
  (`/v1/chat/completions`; Agent Protocol uçları dışarı H20'de) ile gider; kurulum `make eval-setup` (operatörün
  seçtiği kurumda portal servisleriyle koleksiyon + yayınlanmış asistan + anahtar). Bileşen katmanı yalnızca
  sözleşme, adaptör, `dependencies`, `config`, çekirdek; kalan 11 import aşamasıyla taban listesinde (§15.18).
- **Ölçüm verisi (K3 a):** setler git'te; her koşu Langfuse veri seti + `run_experiment` (`evals/experiments.py`,
  `langfuse` 4.15.6 yalnızca geliştirme grubu). Koruma setinde Langfuse'a metin gitmez. JSON raporlar silindi,
  `.md` özetler kalır; Langfuse yoksa koşu yerelde.

**Gerekçe.** Değerlendirme kendi verisi ve dili olan sınırlı bağlam (§16 kural 1); studio'nun içinde 595 satırlık
domain ve portal UoW'sine dağılmış okumalar vardı. Süreç ayrımı bugün kazanç getirmez (darboğaz GPU, yük elle ve
sınırlı); modül sınırı ve port esnekliği korur.

**Reddedilenler.** Ayrı `eval-worker` şimdi (anahtar sözleşmesini öne çeker, ihtiyaç yok); `LLMToolEmulator`'a geçiş;
ürün katmanının süreç içi kalması (ölçülen yol müşterinin yolu değil); yeni bir kurumu otomatik açan kurulum (başvuru
ve onay akışını betikleştirmek, TL "a").

**Kalan.** `AssistantProbe` → harness `Runs` (H20, §15.23); `AssistantFacts` → studio sözleşmesi (M4, §15.24);
bileşen katmanı tabanı (H20, M2, M3, M6; CI'da import denetimi); `--rescore`
yerine Langfuse'tan yeniden puanlama gerekirse ayrı iş.

**Düzeltme (2026-10-14, TL).** İlk metinde platform anahtar sözleşmesi ve koruma import'u "M1" diye yazıldı; M1
sandbox'ın taşınmasıdır, platform M6'dadır ve M6'nın kapsamında anahtar sözleşmesi yoktu (sahipsiz geçiş kaydı).
TL kararı: anahtar sözleşmesi ve `AssistantProbe` → `Runs` H20'de. Koruma import'u M6. `AssistantFacts` geçişi
(M4) ve aşamaların `evals/` işleri docs/20'ye yazıldı; `evals/` betikleri CI'da import edilerek denetlenir.

## ADR-059 — harness çerçevenin üzerinde; tek koşu tablosu, DBOS'ta dayanıklı koşu, Agent Protocol (H20, 2026-10-14)

**Karar.** Ajan çalışma zamanı (harness) LangChain v1 / LangGraph'ın kendi mekanizmalarıyla yeniden kuruldu
(`docs/planlar/H20.md`, K1–K12; adım kanıtları §8).
- **Çerçeve (adım 1–6):** deepagents kalktı; `create_agent` + `HisarMiddleware` (`wrap_model_call`: boş / bozuk
  cevap, yedek model) + araç katmanları (`wrap_tool_call`: iz, kurum kuralı, yazma kipi / onay, adım, kayıtlı yanıt;
  yürütme ToolNode'da). Tipli bağlam `RunContext` (`runtime.context`). Bağlam bütçesi `ContextEditingMiddleware`
  (kendi `ContextEdit`'imiz). `HumanInTheLoopMiddleware`, `ModelFallbackMiddleware`, `Model/ToolCallLimitMiddleware`
  kanıtla değerlendirildi, kullanılmadı (K2–K4). Alt asistan iç içe grafik: onay LangGraph ad alanlarıyla, tek
  `Command(resume)` zinciri sürer. MCP oturumu ve taşıma `langchain-mcp-adapters` (resmî `mcp` SDK'sı); araç tanımı
  katalogdan (K5).
- **Koşu (adım 7):** `assistant_runs` + `api_runs` → harness'in tek `runs` tablosu (Agent Protocol durumları, özet
  sütunları, biten koşu değişmez, `hisar_ro` yalnızca özet; K6). `/v1/runs` arka plan koşusu DBOS'ta (`agent-runs`,
  runs-worker DBOS işçisi; Arq kalktı): DBOS'ta yalnızca kimlik, şifreli anahtar / dosya / karar satırda ve koşu
  bitince silinir; işçi düşerse grafik checkpointer'daki son süper adımdan sürer, koşu birikimleri (adım, kaynak, iz)
  `ToolMessage.artifact` ile checkpoint'e girer. `/v1/runs` Pydantic şemaları ve `Idempotency-Key` (platform
  sözleşmesi).
- **Agent Protocol (adım 8):** thread durumu ve geçmişi checkpointer'dan; thread'de koşu (arka plan, wait, stream,
  liste, iptal, join, sil), `multitask_strategy` reject / enqueue (K8, K10), onayda `command.resume` (K12), akışa
  yeniden bağlanma (K7a: metin parçası saklanmaz), thread silme olayı → harness tüketicisi, koşu başına webhook
  (kurumun kayıtlı adresi), son kullanıcı ölçümü (`runs.end_user`, LiteLLM `user` kiracı önekli). Dışarıda yalnızca
  `/agent/threads…` (K9).
- **Sınırlar (adım 9–10):** platform `CallKeys` (kısa ömürlü çağrı anahtarı, dakikalık sınır); değerlendirme
  `RunsAssistantProbe` (harness `Runs` + `CallKeys`) ile portal sohbetinden bağımsız. Portalın harness tablolarına
  erişimi harness sözleşmesinden (`RunStats`, `GeneratedFiles`, `WebhookSettings`, `HarnessTablesFor`); router
  portal'da kalır (H19 emsali, TL), M6'da `apps/` bileşimine. `evals/harness` ajanı bağlama noktasından kurar.

**Gerekçe.** §6 / §6.1: önce kullandığımız çerçevenin yeteneği. Kendi döngümüz, süpürücümüz, kuyruğumuz ve elle iç
içe onayımız çerçevenin karşıladığı işi tekrar yapıyordu; her biri ayrı hata yüzeyiydi.

**Önceki ADR'lere ek.** ADR-041: deepagents ve kendi yürütücü kalktı (§14). ADR-044: kesintili çalıştırma
checkpointer'da; thread koşularında durum kalıcı (`hisar_thread`). ADR-046: `/v1/runs` arka planı DBOS'ta, şema ve
`Idempotency-Key`; sync / stream istek sürecinde. ADR-047 / ADR-054: alt asistan onayı iç içe grafik ad alanlarıyla;
değerlendirme yoklaması `Runs` + `CallKeys`. ADR-048: Redis yalnızca kiracı kapısı (`gate:*`).

**Reddedilenler.** `HumanInTheLoopMiddleware` (onay kaydı, kurum kuralı ve kuru çalıştırma kendi katmanımızda kalır;
kanıt H20 §8 adım 4); `convert_mcp_tool_to_langchain_tool` (ad ve şema katalogdan); her thread koşusunu DBOS'ta
yürütmek (akışta metin parçası kalmazdı, K10); LiteLLM `/customer/daily/activity` ile son kullanıcı kırılımı
(kiracıya göre süzmüyor); router'ları şimdi modüle taşımak (M6'da iki kez taşınırdı).

**Kalan.** Eski `assistant_runs` / `api_runs` tablolarının silinmesi (§15.25, sonraki aşamanın göçü);
`tenant_sandbox_domains` (M1); değerlendirmenin ayrı sürece alınması (§16); istek sürecinde süren thread koşusunun
silmeden sonra yazabileceği yetim checkpoint (seyrek; gerekirse sayaç).

## ADR-062 — Ajan pazaryeri kapalı altyapı olarak; mühürlü paket, `agent:` kaynağı, kurumun değerleri (MP, 2026-10-14)

**Karar.** Pazaryeri bu aşamada **kapalı altyapıdır** (`docs/planlar/MP.md`; kanıtlar §16): `marketplace_enabled`
hiçbir kurumda açık değil, ekran yok, şablonlar ayrı kalır (K5 revizyonu, TL).
- **Modül (adım 1):** `marketplace` (§2): kiracısız katalog (`publishers`, `agent_packages`, `package_versions`;
  yazan yalnızca `hisar_ops`) + kurumun tabloları (`package_audience`, `installations`; RLS + FORCE). `hisar_ro`
  mühürlü içeriği ve kurulum değerlerini görmez. Kısıt bayrakları (`catalog.FLAGS`) yalnızca 0 / 1, iki kat kuralı
  dışı.
- **Paket ve mühür (adım 2, MK2):** `catalog/marketplace/<paket>/` (şablonla aynı `Definition.validated`); yayım
  operatörün aracı (`make package-publish`), aynı içerik bir kez, değişen içerik yeni sürüm. İçerik platformun
  **açık** anahtarıyla mühürlenir (X25519 + HKDF + AES-GCM, `hisar_core/sealedbox.py`, bağlam paket + sürüm); gizli
  anahtar (`MARKETPLACE_SEAL_KEY`) yalnızca agent-service ve runs-worker'da. Yayımda talimatın yer tutucuları ve
  paketin skill'leri harness'in ayrıştırıcılarıyla denetlenir.
- **Katalog ve kurulum (adım 3):** sözleşme `Catalog` + `Installations` (içeriksiz); görünürlük tek yerde (kapalıyken
  boş / 404, `public` herkese, `private` / `internal` kitleye); değerler harness'in doğrulayıcısıyla
  (`ContextValidator` harness sözleşmesinde); owner/admin uçları `/marketplace/…`.
- **Kurulu ajan (adım 4a, MK5):** harness'in ikinci kaynağı `agent:<kurulum>` (`MarketplaceAgentSource`, HS'nin
  `AgentSources` noktası); içerik yalnızca bellekte açılır; değerler talimata LangChain mustache ile (D1), bağlantı
  ve koleksiyon alanları bağlamaya. İçeride tam kimlik (D2). `/v1/chat/completions`, `/v1/runs`, Agent Protocol,
  alt asistan; önizleme, değerlendirme, gömme yok (D4).
- **Gizlilik (adım 4b, MK4):** adımlar tek yoldan (`ToolRun.add_step` → `seal_step`): mühürlüde argüman, ileti, kod
  çıktısı ve skill adı yok, `hide_tools` pakette bağlı sistem araç adı da yok. Thread durumu yalnızca konuşma
  (checkpoint meta verisinde `hisar_sealed`, thread'de kalıcı; D3). Kaldırma olayı `marketplace.installation_removed`
  → harness bekleyen onayları siler.
- **Sızdırmaya karşı (adım 5, MK3 küçültülmüş):** mühürlü ajana ek platform kuralı (`catalog/harness/sealed.md`);
  kurulum başına gizli kanarya (gizli anahtarla HMAC); cevapta görülürse sabit metin, koşu `guard` / `sealed`,
  thread durumunda da; mühürlü ajanda akış denetimden sonra tek parça.

**Gerekçe.** Satılan şey içeriğin binadan ve yayıncının elinden çıkmaması. Mühür veritabanını, portal'ı ve operatör
aracını içerikten ayırır; içerik yalnızca çalıştığı süreçte açılır. Pazaryerini şimdi açmak yerine altyapı olarak
kurmak HS'nin genişleme noktalarını gerçek bir ikinci kaynakla doğruladı; şablonları taşımak yeni kod olmadan
açılışa kaldı.

**Önceki ADR'lere ek.** ADR-060: `AgentSources`'ın ikinci kaynağı, `ConfigSchema`'nın ilk kullanıcısı, `ResolvedAgent`
`sealed` / `hide_tools` / `canary`. ADR-059: adımlar tek yoldan; checkpoint meta verisine `hisar_sealed`;
`harness-events`'e ikinci tüketici. ADR-043: kurulu ajanın sürümü kurulumda sabit, yükseltme kurumun eylemi.

**Reddedilenler.** Simetrik mühür (`SecretBox` ile; yayım aracının da açabilmesi gerekirdi; MK2 b). Şablonların
şimdi pakete taşınması (K5 revizyonu). Kanaryayı kurulum tablosunda saklamak (sırdan türetmek yetiyor). Mühürlü
ajanın thread durumunu tamamen gizlemek (kullanıcı kendi konuşmasını görebilmeli, D3). Değerleri talimatın sonuna
blok olarak eklemek (yazar yerini seçemezdi, D1). Onay kartında araç adını ve argümanları gizlemek (kullanıcı
görmeden onaylayamaz).

**Kalan.** Açılış öncesi kontrol listesi (docs/20 › MP; tetikleyici ANAYASA §16): portal ekranları ve yapılandırma
paneli, gömme / portal sohbeti / değerlendirme, şablonların `open` paketlere taşınması, benzerlik denetimi ve
sızdırma ölçüm seti, operatör paket ekranı, partner sözleşmesi, kurulu ajanın canlı model denemesi.

## ADR-065 — Sandbox Kubernetes'te: k3s + agent-sandbox tam kullanım, kümede kendi çıkış vekilimiz (M1, 2026-10-15)

**Sorun.** Sandbox oturum servisi (ADR-042) kendi kodumuzdu: Docker vekili süzgeci, oturum durumu süreç belleğinde
(tek kopya), parçalı dosya aktarımı, kendi süpürücümüz ve çalışma alanını nesne deposuna kaydedip geri yükleme. Hazır
havuz, kalıcı disk, çok kopya ve kurum kotası olmayan, sürekli bizim bakımımızı isteyen bir yüzey (§6: önce hazır çözüm).

**Karar (TL, 2026-10-15; `docs/planlar/M1.md` K1–K9).**
- **Platform:** tek düğümlü **k3s**, Compose servisi (`sandbox-k8s`, `privileged` — k3d'nin yöntemi; K4 a). API
  yalnızca 127.0.0.1; kümeye yalnızca `sandboxk8s` iç ağından (NodePort). Platformun geri kalanı Compose'da.
- **agent-sandbox tam (K7; "kendimiz yazmayalım, sürekli gelişen açık kaynak"):** denetleyici (şablon, claim, hazır
  havuz, yönetilen ağ politikası, süre sınırı, kalıcı disk, askıya alma / sürdürme), resmî Python SDK'sı
  (`k8s-agent-sandbox[async,grpc]`, sabit sürüm) ve sandbox içindeki `sandboxd` (komut + dosya). v1.0.6, manifest
  özetiyle depoda. Kendi kodumuzda yalnızca iş kuralları: kurum alanı (`kurum-<kimlik>` namespace, `ResourceQuota`,
  sınırlardan şablon), izin listesi, kalıcı alanın ölçümü, kiracı denetimi.
- **sandbox-service kümede (K8),** 2 kopya; durum Kubernetes'te (claim), sayaç kota + claim sayısı (K3 düştü).
  Yetki dar: ClusterRole yalnızca sandbox nesneleri, namespace ve kota; ValidatingAdmissionPolicy yalnızca `kurum-*` +
  `hisar.io/tenant` + Pod Security `restricted` namespace'lerde yazdırır ve şablonun önceliğini sabitler.
- **Ağ çıkışı (K2):** kendi vekilimiz (`apps.sandbox_egress`, ADR-053'ün kodu) kümede, sabit küme IP'si; ağlı şablonun
  NetworkPolicy'si çıkışı yalnızca ona açar, DNS yok; imzalı izin listesi belirteci claim'in ortamında (K5 a: ağlı
  oturum havuzsuz).
- **Kalıcı çalışma alanı:** konuşma başına claim (`w-<konuşma>`), `volumeClaimTemplates`; çalıştırma bitince ölçülür
  (TL: "çalıştırma sonunda ölç") — sınır altıysa askıya alınır (pod yok, disk kalır), aşıyorsa silinir. Açıkken süre
  çalıştırmanın süresi, askıda alanın süresi; disk sayısı `sandbox_workspaces_per_tenant` (PVC kotası), doluysa
  oturum geçici.
- **Öncelik:** `hisar-sandbox-system` (denetleyici, servis, vekil) > `hisar-sandbox-workload` (sandbox'lar,
  `preemptionPolicy: Never`); denetleyiciye istek patch'le (yayın manifesti BestEffort'tu; 7,8 GB'ta bellek baskısında
  ilk o öldü).
- **İzleme:** Prometheus API sunucusu üzerinden (kubernetes_sd), salt okunur hesap: `nodes/metrics` (`nodes/proxy`
  değil) ve yalnızca yönetici namespace'lerinde `pods/proxy`.
- **gVisor:** `RuntimeClass gvisor`; sunucuda `SANDBOX_RUNTIME_CLASS=gvisor` zorunlu (`make check-env`), yerelde boş =
  runc ("yalıtım zayıf").

**Kanıt (yerel, runc).** `make sandbox-check`: kaçış 30/30 (kimlik, küme API'si / dış ağ / DNS kapalı, jeton yok, kök
değil, yetki yok, fork bombası, bellek, süre, başka kurumdan `sandboxd`, sandbox-service'in kurum dışı yazması,
yetkili pod, yüksek öncelik, Prometheus yetkisi), ağ 13/13, kalıcı alan 8/8 + disk silinmesi. Açılış: hazır havuzdan
claim 49–103 ms, havuzsuz ~1 sn, kurumun ilk oturumu 2–2,7 sn (Docker yolu 146–248 ms; asıl kazanç sunucuda gVisor +
büyük imajla beklenir, §15 madde 27).

**Kalan riskler.**
- **K6 — kabul edilen risk (TB5.7, 2026-10-24):** `/workspace` ve `/tmp`'de `noexec` yok (`emptyDir` / `local-path`
  desteklemez). Kod çalıştırmak sandbox'ın amacı olduğundan `noexec` yalnızca derinlik katmanıydı; yazılan ikili gVisor
  çekirdeğinde (runsc, sunucuda doğrulandı SG 2026-10-20), ağsız ya da çıkış vekiliyle, Pod Security `restricted` ve
  kaynak sınırlarıyla çalışır. Yeniden açılma koşulu: `noexec` destekli CSI geçici disk (M1 K6 b) ya da gVisor'suz kurulum.
- **`sandboxd` kimliksiz** (gRPC / REST, düz metin): koruma ağ politikası (giriş yalnızca sandbox-service pod'larından)
  + Pod Security + gVisor; proje kimlik doğrulama eklerse açılır.
- **`sandboxd`'nin sürümlü imajı yok (K9):** v1.0.6 commit'inden projenin Dockerfile'ıyla derlenir; resmî imaj çıkınca geçilir.
- **`privileged` k3s konteyneri (K4 a):** sunucuda host kurulumu (K4 b) açık seçenek.
- **Fork bombası `sandboxd`'yi öldürebilir:** Kubernetes yeniden başlatır (~1 sn), yarıdaki komut ölür, yalnızca o
  oturum. `sandbox_pids` pod başına uygulanamaz (düğüm sınırı 256 = platform tavanı).
- **Kalıcı alan çalıştırma içinde sınırsız:** `local-path` boyutu uygulamaz; en çok `sandbox_session_ttl_s` boyunca
  düğüm diskini doldurabilir (§16: boyut uygulayan disk sağlayıcı).
- **Zaman aşımında kısmi çıktı yok** (`sandboxd` çıkış 124).

**Reddedilenler.** OpenSandbox (gVisor ile çıkış uyumsuz, tek kopya sunucu, çok kiracılık yalnızca Kubernetes'te);
Daytona (kapalı kaynağa geçti, depo arşivde); agent-sandbox denetleyicisi + kendi `kubectl exec` kodumuz (SDK ve
`sandboxd`'nin yeni özellikleri gelmezdi, K7); squid + belirteç yardımcısı (hazır yardımcılar imzalı belirteci
desteklemiyor, Perl / özel imaj gerekirdi; K2) ve Cilium FQDN politikası (ikinci CNI, kurum başına izin listesi için
ağır); Docker yolunu yan yana tutmak (iki yol, iki kaçış denetimi); kurum başına küme ya da düğüm.

**Önceki ADR'lere ek.** ADR-042 (orkestrasyon ve yalıtımın uygulanma yeri), ADR-053 (ağ yolu, vekilin yeri, kalıcı
alan), ADR-016 (kümenin kazıması).

**Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 3.1).** "Kalıcı çalışma alanı" maddesi yürürlükten kalktı: konuşma başına claim, kalıcı disk, askıya alma / sürdürme ve `sandbox_workspaces_per_tenant` yok. Neden: bizim diskli şablonumuzun hazır havuzu yoktu, askıdan dönen alan da havuzdan açılamaz (yerelde 12 eşzamanlı açılış 9–27 sn); ad koşular arasında paylaşıldığı için yarım kalan koşu konuşmayı kilitliyordu. Kural: **oturum adı koşular arasında paylaşılmaz; oturum tek kullanımlıktır, kalıcı durum sandbox'ta tutulmaz.** İstisna: konuşmaya bağlı tarayıcı oturumu (ADR-078). Kod oturumunun ömrü kısadır ve koşu yaşadıkça yenilenir; sahipsiz kalan en geç 90 saniyede düşer. Kod çağrısı açılış ve komut süresince önce kurumun, sonra platformun kapısından yer alır (`Gate`, ADR-087); kapı ya da açık alan sınırı doluysa süreli bekler. Bu sıra adil paylaşım içindir; güvenlik sınırı pod kaynakları ve açık alan sayısıdır. Açık alan sınırı: yeniden sayım; son duvar: `ResourceQuota` = pay + havuz + 8. Claim'i uygulamamızda yalnız sandbox-service açar; kurumun ve sandbox içindeki kodun bu yetkisi yoktur. "Kalıcı alan çalıştırma içinde sınırsız" riski kapandı: `/workspace` boyut sınırlı bellektedir. Komuttan sonra süren süreç alan kapanana kadar yaşar (yerel runc ölçümü), sonraki alana geçmez.

**Reddedilenler.** Kalıcı diski kira ve devralmayla korumak (kilidi yönetir, yavaşlığı çözmez); kurumca ortak disk (konuşmalar arası sınır kalkar); bütün oturumları aynı anda çalıştırmak (yerelde 30 işte komutlar 10'lu sıraya göre en az 4 kat yavaş); model düşünürken oturumu kaydedip kapatmak (boş oturum 12–36 MB, karmaşıklığına değmez).

## ADR-061 — knowledge modülü; `VectorIndex` portu; genel RAG API'si rag-service'te (M2, 2026-10-15)

**Sorun.** knowledge kodu dört yere dağılmıştı (`hisar_core/documents`, rag-service, ingest-worker, portal); parça
yazımı port dışındaydı (§15.6); portalın "Arama dene"si sistem anahtarına düşüyordu (§15.16); ANAYASA §2'nin "kendi
API'si ve anahtarıyla RAG as a Service" vaadinin dış yüzü yoktu.

**Karar (TL, 2026-10-15; `docs/planlar/M2.md`).**
- **Modül:** `modules/knowledge/` — domain (belge ayrıştırma, parçalama, arama, koleksiyon kuralları), servisler
  (arama, alma hattı, koleksiyon / doküman / arama denemesi, genel API), adaptörler, iş akışları (indeksleme, nesne
  süpürmesi). Süreçler bağlar: `apps/rag_service`, ingest-worker, portal-api. Tipler, erişim kuralları ve servis
  sözleşmeleri (`Collections`, `Documents`, `CollectionSearch`, `DocumentReader`, indeksleme işi) sözleşmede; portalın
  UoW'si tabloları `KnowledgeTablesFor` ile alır, genel API knowledge'ın kendi kiracı işlemini (`PgKnowledgeScope`)
  kullanır.
- **`VectorIndex`:** parça arama ve yazımı (değiştir, etkin sayı, erişim grubu kopyası) tek port, çağıranın
  transaction'ında; pgvector adaptörü; alma hattında doküman durumu ve parçalar yine tek işlemde.
- **Anahtar:** "Arama dene" kurumun kısa ömürlü çağrı anahtarıyla (portal sohbetiyle aynı, platform `CallKeys`);
  rag-service'te müşteri anahtarı başlığı zorunlu. Müşteri anahtarının doğrulanması platform sözleşmesinde
  (`ApiKeys`, LiteLLM `/key/info` + takım eşleşmesi Z9 + kiracı etkin) — agent-service ve rag-service ortak.
- **Genel RAG API'si (K1 a, K2 a):** `GET/POST /v1/collections`, `GET/POST /v1/documents`,
  `GET/DELETE /v1/documents/{id}`, `POST /v1/search`; `Authorization: Bearer <müşteri anahtarı>`; rag-service'te,
  Traefik `api.*` altında yalnızca bu yollar. Koleksiyonda `api_access` (göç 0059, varsayılan kapalı); anahtar
  yalnızca API'ye açık ve grupsuz koleksiyonu görür, görmediği → 404; arama grupsuz, sorgu gömmesi anahtarın
  kendisiyle. Yükleme `Idempotency-Key` alır; kurallar (sınırlar, zip bombası, sürüm, denetim) portalla aynı servis.
- **Yetkiler (TL):** rag-service'in nesne deposu kullanıcısı ayrı (`rag-docs`: doküman kovasına yaz / sil, okuma yok),
  Redis kullanıcısı ayrı (`rag`: yalnızca `rag:rl:*` sayaç). Yeni sırlar var olan `.env`'e `make env-sync` ile.

**Kanıt.** Tam takım 1819; `make eval-search` taşıma öncesi / sonrası 1.00 / 0.89–0.94 (koşudan koşuya oynaklık);
genel API canlı 13/13 (`deneme-1884ab`, geçici anahtar silindi); E2E koleksiyon akışı (masaüstü + mobil: API erişimi
anahtarı, yükleme, "Arama dene" kurumun anahtarıyla).

**Kalan.** Anahtara koleksiyon kapsamı (K1 b) ve API'den koleksiyon silme / güncelleme yok (silme olayının
tüketicileri portal sürecinde); API'nin arama hızı sınırı kurum başına `search_per_minute` (portaldan ayrı sayaç).

**Reddedilenler.** Anahtarın kurumun bütün koleksiyonlarını görmesi (K1 c: grup ACL'si delinirdi); genel API'yi
agent-service'te sunmak (K2 b: knowledge harness sürecine bağlanırdı, B7); rag-service'in portal-docs kullanıcısını
paylaşması (bir sır iki serviste); süreç içi hız sayacı (çok kopyada yanlış sayar).

**Önceki ADR'lere ek.** ADR-009 (sistem anahtarı istisnası yalnızca alma hattı, soru konuları, araç kataloğu; "Arama
dene" çıktı), ADR-028 (rag-docs kullanıcısı), ADR-019 / ADR-020 (anahtar doğrulama platformda).

**Ek — sunucuda gVisor (SG, 2026-10-20).** gVisor 2026-07'den beri çok dosyalı yayınlanır (`runsc`,
`containerd-shim-runsc-v1`, runsc'nin yanında aradığı `gvisor-bin/`); `make sandbox-init` resmî paketin sabit sürümünü
(`20261012.0`, özet betikte sabit) `/opt/hisar/gvisor`'a açar, Docker'a kaydetmez ve Docker'ı yeniden başlatmaz.
`.env`'de `SANDBOX_RUNTIME_CLASS=gvisor` iken Makefile `compose.gvisor.yml`'i ekler: klasör k3s'e `/opt/gvisor`
(PATH'in başında) ve `RuntimeClass gvisor` (handler `runsc`). containerd şablonu (`config-v3.toml.tmpl`, `runsc`
girdisi) her ortamda bağlıdır: yalnızca açıkken bağlansaydı kapatınca k3s'in kalıcı alanında boş şablon kalıp
containerd'yi bozuyordu (yerel provada görüldü). Yerel prova (Docker Desktop, arm64, k3s içinde gVisor): pod gVisor
çekirdeğiyle açıldı, `make sandbox-check` 52/52 temiz, havuzdan açılış 2,2–3,6 sn, sağlık `isolation: gvisor`.
Geçişte eski (runc) havuz pod'ları kurumun ilk kullanımında silinir (şablon adı çalışma zamanını içerir); kod
çalıştırmaz. Sunucuda (Ubuntu 24.04, kernel 6.8, x86_64; 2026-10-20): `make sandbox-check` kaçış 30/30, ağ 13/13, kalıcı alan
8/8 + disk silme, sağlık `isolation: gvisor`, havuzdan açılış 2,9 sn → `SANDBOX_ENABLED=true` (ANAYASA §15.27 kapandı).
İlk gerçek denemede bulunan: teslim klasörü `cikti/` oturum açılışında yoktu (yalnızca kalıcı alanda taşıma
yapılıyor, yeniden açılmıyordu) — her açılışta hazırlanır (`code_tools`).

## ADR-066 — connections modülü; api-bridge'de resmî MCP sunucusu; takım izni DBOS'ta (M3, 2026-10-15)

**Sorun.** Bağlantı kodu dağınıktı (`hisar_core/api_tools`, `tool_rules`, `patterns` — §15.5; portal; ingest-worker;
api-bridge süreci); api-bridge MCP protokolünü elle JSON-RPC'yle konuşuyordu; LiteLLM takım izni istek içinde,
veritabanı işleminin ortasında yazılıyordu (biri yazılıp diğeri kaybolabilirdi).

**Karar (TL, 2026-10-15; `docs/planlar/M3.md`).**
- **Modül:** `modules/connections/` — domain (REST işlemleri → araç, MCP kuralları, kural doğrulaması), servisler (MCP,
  REST bağlantısı, kurum kuralları, köprü, araç kataloğu gömmesi), adaptörler (Postgres, LiteLLM MCP, katalog,
  köprü istemcisi, OpenAPI okuyucu), iş akışları, api (köprü uçları). Süreçler bağlar: `apps/api_bridge`, portal-api,
  ops-api, ingest-worker. Tipler ve servis sözleşmeleri (`McpConnections`, `ApiConnections`, `ToolRules`), kurum
  kuralının biçimi ve değerlendirmesi, `tool_text` sözleşmede; portal UoW'si `ConnectionsTablesFor`.
- **Argüman örüntüleri** (`patterns`) evaluation sözleşmesinde (ADR-047'nin sahibi); connections kuralları oradan
  kullanır. Dış adres güvenliği (`hisar_core/urls.py`, MCP ve SSO ortak) ve kısa ad (`hisar_core/text.py`) altyapı.
- **K1 a — MCP sunucusu:** resmî `mcp` SDK'sı (zaten bağımlılık): düşük düzey `Server` +
  `StreamableHTTPSessionManager`, durumsuz, JSON yanıt; DNS rebinding koruması (Host yalnızca köprünün iç adı); SDK
  girdi doğrulaması kapalı (araç tanımı önbelleği sunucu genelidir, bağlantılar arası karışırdı; istek işlemin kendi
  şemasından kurulur). Bizim kuralımızın hatası (yıkıcı işlem vb.) araç hatası olarak Türkçe mesajla döner. OpenAPI →
  araç dönüşümümüz (sınıflandırma, `$ref` / boyut sınırı, spec'teki sunucu adresini yok sayma) kaldı.
- **Takım izni:** araç açma / kapama ve bağlantı silme, işi aynı transaction'da `connections` kuyruğuna koyar
  (portal-api DBOS işçisi, kurum başına sıralı); iş kurumun güncel onaylı bağlantılarından izni yazar (idempotent,
  yanıt yoksa yeniden dener).

**Kanıt.** Tam takım 1812; `make eval-tools` önce / sonra aynı (Recall@1 0.72, @3 0.88, @8 0.97, MRR 0.81); köprü
testleri resmî MCP istemcisiyle; E2E `api-connection` (portal → LiteLLM → api-bridge → mcp-demo REST → asistan
kullanır), `mcp`, `tool-rules` geçti; DBOS'ta `connections.sync_team` iş akışları başarılı.

**Kalan.** `ConnectionsUnit`'in `tenants.litellm_team()` (platform) ve `assistants.list()` (studio) kullanımı portalın
UoW'sinden — M4 / M6'da sözleşmeye. Bağlantı silinince LiteLLM sunucusu hemen, takım izni birkaç saniye içinde kalkar.

**Reddedilenler.** `fastmcp` (K1 b: yeni bağımlılık; `from_openapi` güvenlik kurallarımızı ve mcp-egress çıkışını
yeniden kanıtlamayı gerektirirdi; ANAYASA §8 "aynı `mcp` yığını"); takım iznini istek içinde tutmak.

**Önceki ADR'lere ek.** ADR-021 (takım izni iş akışıyla), ADR-051 (köprü resmî SDK sunucusu), ADR-047 (örüntüler
evaluation sözleşmesinde), ADR-049 (kural değerlendirmesi connections sözleşmesinde).

---

## ADR-067 — studio modülü; sözleşme paketi; asistan servisi üçe bölündü (M4, 2026-10-15)

**Sorun.** Asistan tanımı ve skill biçimi `hisar_core`'daydı (§15.5: çekirdekte iş kavramı); asistan yaşam döngüsü
portalda tek 493 satırlık serviste (`assistants_service`, §15.4); studio tablolarının depoları portal UoW'sinde;
evaluation asistan bilgisini portal adaptörüyle studio deposundan okuyordu (§15.24); connections kurum kuralında
asistan adlarını portal UoW'sinin tam asistan listesinden alıyordu.

**Karar (TL, 2026-10-15; `docs/planlar/M4.md`).**
- **Modül:** `modules/studio/` — domain (ad / açıklama / kısa ad, yayın kural motoru, skill temizleme ve tarama,
  bağımlılık hesabı, dört göz farkı), servisler, adaptörler (Postgres depoları, şablon ve platform skill yükleyicisi,
  avatar görsel / SVG, `AssistantFacts`), portlar (depo protokolleri + `StudioUnit`).
- **Sözleşme paketi** (TL: "Sözleşme paketi"): `modules/studio/contract/` — `definition`, `skills`, `templates`,
  `assistants` (olay + `AssistantCatalog` + `AssistantSlugs`), `records`, `tenant_skills`, `embeds`, `avatar`,
  `services`. Alt dosyalar sözleşme kuralına tabi (yalnızca stdlib, `hisar_core`, öteki sözleşmeler); dışarıdan
  yalnızca `modules.studio.contract`. Mimari test paketi de tarar (`*/contract/*.py`).
- **Servis bölünmesi:** `AssistantDefinitions` (katalog, liste, oluşturma, güncelleme, silme), `AssistantPublishing`
  (yayın / üretime alma, sürüm, geri dönüş, yayın kuralları + dört göz), `AssistantAppearance` (avatar ve gömme ayarı;
  `EmbedService`'te yalnızca oturum ve pencere kaldı). Ayrıca `TenantSkills`, `AssistantDependencies`,
  `GeneralAssistant`, `AgentInstructions`.
- **Portal bağlaması:** UoW studio tablolarını `StudioTablesFor` (`PgStudioTables`) ile aynı transaction'da kurar
  (M2 / M3 deseni); router'lar ve dört göz uygulayıcısı sözleşmeyi çağırır; studio router şemaları
  `portal_api/api/studio_schemas.py`. API yüzeyi değişmedi (OpenAPI sözleşme testi).
- **Sözleşmeler arası:** evaluation'ın `AssistantFacts`'i studio adaptöründe (`StudioAssistantFacts`), portal
  `eval_scope` bağlamadan alır; connections `ConnectionsUnit.assistants`'ı `AssistantSlugs` tipinde alır (yalnızca
  kısa adlar). `hisar_core/frontmatter.py` (ön bilgi ayrıştırma) altyapı.

**Kanıt.** Tam takım 1812 (önce / sonra aynı); E2E `assistants`, `skills`, `four-eyes`, `embed`, `embed-write`
(masaüstü + mobil) geçti. `make eval-assistant` gerekmedi (davranış değişmedi).

**Kalan.** `StudioUnit` diğer modüllerin verisini portalın kiracı işleminden okur (`collections`, `mcp`, `evals`,
`users`) — M6'da sözleşmelere. Şablon değerlendirmesi kurulumu (`eval_setup_service`) portalda kaldı: knowledge,
studio ve platform anahtarlarını birleştiren bileşim işi (M6'da `apps/`). Portal `schemas.py` / `ports.py` hâlâ 400
satırın üstünde (M6).

**Reddedilenler.** Tek sözleşme dosyası (400 satırı aşıyordu; doğrulama yardımcılarını domain'e almak da sınırın
altına indirmiyordu); `assistants_service`'i portalda bölmek (tablo sahibi studio).

**Önceki ADR'lere ek.** ADR-043 (yayın servisi `AssistantPublishing`), ADR-045 (skill biçimi studio sözleşmesinde),
ADR-058 (`AssistantFacts` studio'da), ADR-060 (`AssistantSlugs` okuma sözleşmesi).

---

## ADR-068 — conversations modülü; saklanan metnin maskelenmesi port arkasında (M5, 2026-10-15)

> **Değişti → ADR-104** (saklanan metin maskesi guard modülünde (`StorageMasker`)).

**Sorun.** Konuşma geçmişi, sohbet ekleri, geri bildirim, soru konuları ve sohbet çağrısı portalda; iş akışları iki
süreç paketine dağılmıştı (`portal_api/workflows/conversations`, `ingest_worker/workflows/conversations`, ingest-worker
servisi); konuşma ve geri bildirim SQL'i asistan / koleksiyon tablolarına JOIN yapıyordu; yükleme kodu dört router'da
tekrarlanıyor, iki router kiracı işlemini doğrudan açıyordu; `keep_raw` bayrağı tek işlevde iki davranış taşıyordu.

**Karar (TL, 2026-10-15; `docs/planlar/M5.md`).**
- **Modül:** `modules/conversations/` — sözleşme paketi (`threads`, `chat` + `AssistantGateway` / `ModelGateway`,
  `records`, `services`), domain, servisler (konuşma, ek, geri bildirim, soru konuları, sohbet + çağrı planı, soru
  konusu işi, saklama), adaptörler (Postgres, agent-service istemcisi), iş akışları (olay tüketicileri; DBOS adları
  aynı). Portal UoW'si `ConversationsTablesFor`; ingest-worker yalnızca bağlar (`ingest_worker/{workflows,services}`
  kalktı).
- **K1 a — maskeleme:** soru konuları ve paylaşılan geri bildirim saklanmadan önce `StorageMasker` sözleşmesiyle
  maskelenir; uygulama koruma kurallarının bugünkü yerinde (`portal_api/adapters/storage_masker.py`), M6'da platform
  sözleşmesine geçer. Desen paketi yoksa soru saklanmaz, paylaşım kapanır (bugünkü davranış).
- **B1:** konuşma listesindeki hedef adı servis tarafından (aynı işlemde studio / knowledge'dan), geri bildirim
  sayımındaki asistan kısa adları çağıran tarafından verilir; SQL yalnızca conversations tablolarına dokunur.
- **Temizlik:** `keep_raw` → `upload` ve `upload_for_sandbox`; tek yükleme işlevi `portal_api/api/uploads.py`
  (doküman, ek, avatar, değerlendirme seti); router'daki UoW yerine servis tavanları (`Attachments.ceiling`, knowledge
  `Documents.upload_ceiling`); conversations şemaları `conversations_schemas.py`. API yüzeyi aynı.

**Kanıt.** Tam takım 1813 (yükleme işlevinin birim testiyle +1); E2E `sohbet`, `analitik`, `playground`, `embed`,
`evaluations` ve yükleme yolları için `sandbox`, `collections` (masaüstü + mobil) geçti.

**Kalan.** `ConversationsUnit` diğer modüllerin verisini portalın işleminden okur (`users`, `assistants`,
`collections`, `tenants`, `evals`, `guardrails`) — M6'da sözleşmelere. Gömme oturumu (`EmbedService`) portalda,
sohbeti sözleşmeden çağırır (kanal bileşimi, M6). rag-service'in genel API'sindeki yükleme ayrı süreçte kaldı.

**Reddedilenler.** K1 b (koruma kurallarının saf kısmını şimdi platform sözleşmesine almak: M6'nın parçası, aşamayı
büyütürdü); JOIN'leri sözleşme görünümüyle (SQL view) korumak (tablo sahipliğini gizlerdi).

**Önceki ADR'lere ek.** ADR-032 / 036 / 038 / 042 (uygulamanın yeri), ADR-033 (maskeleme portu), ADR-063 (thread
sözleşmesi pakette).

---

## ADR-069 — Bileşim: apps/portal_api ve apps/ops_api; platform modülü; tek UoW kalktı; dnspython (M6, 2026-10-15)

**Sorun.** Portal süreci (~11 000 satır) platformun bütün kodunu, birden çok modülü okuyan ekranları, 30 alanlı tek
kiracı işlemi tipini (`TenantUnitOfWork`), 1 223 satırlık şema, 711 satırlık bağlama ve 473 satırlık port dosyalarını
taşıyordu; iki giriş akışı aynı korumaları ayrı ayrı yazıyordu; SSO alan adı kanıtı elle yazılmış bir DNS istemcisiyle
sorgulanıyordu; `evals/guardrails` koruma domain'ini import ediyordu.

**Karar (TL, 2026-10-15; `docs/planlar/M6.md`; K1–K4 a; router'lar ANAYASA gereği `apps/`'te).**
- **Bileşim:** `apps/portal_api` (router ve şemaları `api/<modül>/`, bağlama `wiring/<modül>.py`, kiracı işlemi
  `wiring/transaction.py`, olay abonelikleri `wiring/events.py`, görünümler `views/`) ve `apps/ops_api` (konsol,
  bağlama, CLI, operatör router'ı). Giriş noktaları Dockerfile, compose, `infra/Makefile`, e2e betikleri.
- **Platform modülü:** domain, servisler (giriş, kullanıcı, anahtar, SSO, kayıt, kiracı onayı, bildirim, değişiklik
  istekleri, koruma, kısıt, operatör konsolu), adaptörler (Postgres, Keycloak, LiteLLM, SMTP, Redis, DNS), iş akışları;
  sözleşme paketi (`core`, `records` — kiracı / üye / dizin kaydı / anahtar amaçları, `usage`, `guardrails`), portlar
  paketi (`core`, `operator`). Webhook ayarı ve dosya indirme harness'e; evaluation ve studio iş akışları modüllerine.
- **K2 — görünümler** `apps/portal_api/views/`: asistan sağlığı / ayrıntısı, koşu izi, kullanım, tutarlılık, gömme
  oturumu, değerlendirme kurulumu; yalnızca sözleşme ve port tipleri, SQL yok (test). Operatörün kurumlar arası sağlık
  ekranı `apps/ops_api/views/`.
- **K3 — kiracı işlemi:** bileşim tek transaction oturumunu tutar; her modül yalnızca kendi `*Unit`'ini görür, başka
  modülün verisi dar okuma sözleşmeleriyle (`CollectionLookup`, `McpLookup`, `AssistantLookup`,
  `GeneralAssistantLookup`, `QuestionSettings`, `Members`, `TenantAccount`; test: birimlerde `Any` yok).
- **Giriş birleşti:** tek `LoginService` (hız sınırı kovaları, tarayıcı bağlama, state, PKCE, oturum, çıkış, arka kanal)
  + politika (`TenantMembership`: üyelik ve kurum SSO'su; `OperatorOnly`: rol + ikinci etken).
- **K4 — dnspython** (ISC, 2.8.0; kilit bir önceki kararlı sürümde): `SystemTxtResolver` `dns.asyncresolver` ile.
- **B1:** operatörün MCP onay kuyruğu sorgusu tenant_directory'ye JOIN yapmıyor (kısa ad konsolda).

**Kanıt.** Tam takım 1820 (+ yeni mimari testler: görünüm kuralı, birimlerde `Any` yok, süreçler `apps/`'te); §15.4
(400 satır), §15.7 (tek UoW), §15.9 (modül yapısı), §15.18 (evals), §15.21 (onay kalıntıları) kapandı; OpenAPI
anlık görüntüleri aynı; aşama sonunda tam E2E (konteyner kipi).

**Kalan.** `ops-api` portal bileşiminin ortak parçalarını kullanıyor (ayar sınıfları, kiracı işlemi, sağlık görünümü,
güvenlik yardımcıları) — ortak bileşim paketine ayırmak ayrı iş (taban testte). `agent_service` harness'in çalışma
zamanı süreci olarak kökte. Görünümlerin işlem birimi (`ViewUnit`) modül portlarının depo tiplerini kullanır.

**Reddedilenler.** Router'ları modüllerin `api/`'sine almak (ANAYASA §2 / §15.3 bileşimi söylüyor; FastAPI bağımlılık
sağlama düzeni modüle taşınırdı); modül başına ayrı transaction (K3 b: yarış durumları için yeni denetimler);
`analytics` modülü (K2 b); elle yazılmış DNS istemcisini tutmak (K4 b).

**Önceki ADR'lere ek.** ADR-013 / ADR-029 (giriş tek serviste, politika ayrımı), ADR-034 (DNS kanıtı dnspython'la),
ADR-052 (değişiklik istekleri platform modülünde), ADR-061–068 (modül taşımalarının bileşimi).

**ADR-069 ek 1 (2026-11-25, BK A1 — `docs/planlar/BK.md` sürüm 5 @ `5d64ba53`, denetmen UYGUN:
`docs/denetim/2026-11-25-bk-v5-tasarim.md`; taslak `docs/planlar/BK-anayasa-A1.md` @ `5d64ba53`, anayasa incelemesi UYGUN:
`docs/denetim/2026-11-25-bk-a1-anayasa-incelemesi.md`).** TL kararı (2026-11-25): K1
"Hepsi kabul (Önerilen)". **Kalan** paragrafındaki "ops-api portal bileşiminin ortak parçalarını kullanıyor … ortak
bileşim paketine ayırmak ayrı iş" kapanır (BS bu planla kapanır). **Karar:**
1. **`apps/shared/` — ortak bileşim paketi.** Süreç değildir (`main.py` yok; `tests/arch_rules.py` `processes()` onu
   saymaz). İki ya da daha çok bileşimin (bugün portal-api ve ops-api) ortak kodunu taşır: ayar sınıfı
   (`config.py`), HTTP yardımcıları (`http.py`), ortak şemalar ve dönüştürücüler (`api/`), görünümler (`views/`),
   adaptörler (`adapters/`), bağlama (`wiring/`: kiracı işlemi, model kataloğu, uzlaştırıcılar).
2. **Kurallar (test):**
   - süreçler `apps.shared`'i içe aktarabilir;
   - `apps.shared` hiçbir süreç paketini içe aktarmaz;
   - `apps/shared/<alt>` aynı alt katman tablosuna tabidir (§4, `APPS_LAYERS`);
   - kökte yalnızca `__init__`, `config`, `http`;
   - süreç `config.py`'si `apps.shared.config`'i içe aktarabilir;
   - `apps/shared/` SQL taşımaz.
3. **Yerleşim:** operatöre özgü olan `apps/ops_api`'de kalır (`OpsSettings`, değerlendirme kurulumu); ortak olmayan
   kod `apps/shared`'e girmez. Bir parça yalnızca tek süreçte kullanılıyorsa o sürecin paketindedir.
4. **Kapanış:** `backend/tests/baselines/cross_service.json` boşalınca (BK adım 5) §15.9 "Kalan taban" satırı kalkar;
   süreçler arası içe aktarma tam yasaktır (taban yok).
Gerekçe: BS K1 a (TL 2026-10-15'te ertelemişti); ops-api ayrı imaja / ağ bölgesine alınabilmeli; müşteri portalı
operatör kodunu yüklememeli (`test_customer_portal_does_not_import_operator_modules`).
Reddedilenler: `hisar_core`'a taşımak (B6: ayar, şema, sağlık görünümü iş kavramı taşır); ops-api'yi portal paketinin
ikinci giriş noktası yapmak (güvenlik ayrımı geri alınır); kopyalamak (§4.2.7).
Geri dönüş: `apps/shared` bir sürecin iç kodunu toplamaya başlarsa (yalnızca tek süreçte kullanılan dosya) o dosya sürecine
döner; ortak kod kalmazsa paket silinir.

---

## ADR-070 — Anayasa uyumu: harness modülde, bütün süreçler bileşimde (M7, 2026-10-15)

**Sorun.** 2026-10-15 mimari değerlendirmesi: harness'in iş kodu (domain, servisler, adaptörler, iş akışları;
~6 700 satır) `agent_service` süreç paketindeydi — ANAYASA §4'e aykırı; M6'da §15.9 yanlışlıkla "kapandı" yazılmıştı.
`ingest_worker` kökteydi; §5'teki "tek UoW yasak" cümlesi M6 K3 a uygulamasıyla çelişiyordu; birkaç kalıntı (ölü kod,
iki yerde tanım, yalnızca yeniden aktaran dosyalar, §8 tablosunda eksik iki kütüphane, kendi tipimizde `Any`).

**Karar (TL, 2026-10-15; `docs/planlar/M7.md`; K1 a).**
- `modules/harness/{domain,services,adapters,workflows,ports}`; süreç `apps/agent_service` yalnızca main, runs-worker,
  webhook-worker, config, bağlama ve router'lar. `apps/ingest_worker`. Kökte süreç paketi kalmadı.
- K1 a: §5 tablosu uygulamayı yazar — bileşim tek transaction oturumunu tutar, her modül yalnızca kendi `*Unit`'ini
  görür (test), başka modülün verisi dar okuma sözleşmesiyle.
- Temizlik: ölü kod silindi; webhook iş tanımı yalnızca harness sözleşmesinde; aktarım dosyaları kalktı; §8'e
  prometheus-client ve python-multipart; kendi tiplerimizdeki `Any` tiplendi (çerçeve imzası, JSON ve model çıktısı dış
  sınır olarak kaldı).

**Kanıt.** Tam takım 1819 geçti; `make eval-harness` önce / sonra aynı (boş cevap 0/120, geçersiz argüman ve tur
sınırı 0, beklenen araç 119 / 118 — süre 11.4 → 10.0 sn); konteynerde agent-service, runs-worker, webhook-worker,
ingest-worker sağlıklı; tam E2E 61/61.

**Kalan.** `ops-api` → portal bileşimi bağı (ertelendi, `docs/planlar/BS.md`).

**Önceki ADR'lere ek.** ADR-059 (harness yapısı modülde), ADR-069 (§15.9 kapanışının düzeltmesi).

---

## ADR-071 — Asistana grup erişimi (AY, 2026-10-18)

**Sorun.** Gruplar yalnızca bilgi tabanında uygulanıyordu; yayındaki her asistanı kurumdaki her üye kullanabiliyordu.

**Karar.** `assistants.allowed_groups` (göç 0060), koleksiyon kuralıyla aynı (`can_use`, studio sözleşmesi): boş =
herkes, dolu = grubu kesişen üye, owner/admin hepsi. Tanımın parçası değil: yayın gerektirmez, taslağa ve yayına
birlikte uygulanır, değişiklik denetime (`assistant.access_changed`). Uygulama yerleri: portal liste / ayrıntı (üye
görmez, 404), sohbet (`assistant_access_removed` 403 — eski sohbet okunur, K2), çalışma zamanında tek nokta
`AssistantResolver` (portal sohbet anahtarı: yönetici bayrağı `metadata.manager` ya da grup; gömme: oturumun grubu;
API anahtarı: kapalı ve Agent Protocol listesinde yok — K1 a; alt asistan: son kullanıcının anahtarıyla). Kayıtta
alt asistan daha dar kitleye açıksa uyarı (K3, engel değil).

**Reddedilen.** Erişimi tanımın içinde tutmak (her değişiklik yayın ister, acil kapatma gecikir); API anahtarına grup
(K1 b; ihtiyaç olursa anahtar formuna grup alanı).

**Geri dönüş koşulu.** Kurumlar rol bazlı ince yetki isterse (özel roller) erişim kuralı izin matrisine taşınır;
`allowed_groups` grup tabanlı kural olarak kalır.

---

## ADR-072 — Bağlı sistemlerde kullanıcı başına kimlik (KK; karar 2026-10-19)

**Sorun.** MCP / REST bağlantıları kurum düzeyinde tek kimlikle çalışıyor: üye bir yazma işlemini onaylasa bile işlem
kurumun hesabıyla yapılıyor, kullanıcının o sistemdeki kendi yetkisi denetlenmiyor. Her sistemden çok sayıda MCP
bağlanacak; yetkiyi sistem sistem, kişi kişi yönetmek ölçeklenmez (TL, 2026-10-19).

**Ölçüm.** `docs/planlar/KK.md` § 4b — LiteLLM 1.103'ün hazır akışları yerelde 12 / 12 geçti: kullanıcı başına OAuth
(kayıt, ayrım, yenileme, iptal) ve IdP belirteç değişimi (OBO, RFC 8693). Belirteçler LiteLLM veritabanında şifreli;
ajana hiç gelmez.

**Karar önerisi.**
1. **Bağlantı başına kimlik kipi (K2, TL):** `kurum` (bugün) · `kullanıcı` · `karma` (okuma kurum, yazma kullanıcı).
2. **Kullanıcı kipinde yol, sistemin desteklediği en iyisi** (§6: LiteLLM'in kipleri, kendi akışımız yok):
   - *IdP güveniyorsa* — OBO (`oauth2_token_exchange`): tek giriş, ek onay yok. agent-service kullanıcının giriş
     belirtecini geçide yalnızca sunucu tarafında geçirir (B3: kimlik belirteçten gelir).
   - *Değilse* — kullanıcı başına OAuth (`oauth2` + `authorization_code`): kullanıcı her sistem için bir kez
     "Hesabını bağla". Akışı **portal** yürütür (PKCE, geri dönüş portal alanında; LiteLLM dışarı açılmaz) ve belirteci
     kullanıcının anahtarıyla geçide kaydeder; yenileme ve saklama geçidin.
   - *ID-JAG* (kurum yönetimli yetki): standart ve IdP desteği olgunlaşınca; LiteLLM'de kip var, ölçülmedi.
3. **Ön koşul:** her portal kullanıcısına LiteLLM kullanıcısı (idempotent), sohbet / otonom anahtarı o `user_id` ile;
   harcama yine kurum takımına (ADR-009 değişmez).
4. **Yaşam döngüsü:** portalda "Bağlı hesaplarım" (bağlı sistemler, süre, kaldır); kullanıcı kurumdan çıkınca bütün
   belirteçleri silinir; yönetici bağlantıyı kurum genelinde kapatabilir, kişilerin belirtecini görmez. Otonom koşu
   (OT) sahibinin belirteciyle; düşerse koşu durur, sahibe bildirilir. Her yazma "kim, kimin kimliğiyle" denetime.

**Yetki katmanları (kurumsal federasyon).** Kimlik doğrulama (kim) ile yetki (ne yapabilir) ayrıdır. Federasyon
(Entra / Okta) kimliği ve grupları merkezde tutar; yetkiyi her sistem kendisi uygular. OAuth yeni yetki yaratmaz,
kullanıcının **zaten sahip olduğu** yetkiyi Hisar'a ödünç verir. Bir işlemin geçerli yetkisi dört katmanın
**kesişimidir**; Hisar yalnızca daraltır, hiçbir zaman genişletmez:

| Katman | Yöneten | Belirlediği |
|---|---|---|
| 1. Kurumsal IdP | Kurumun IAM ekibi | Grup üyeliği, uygulama ataması, giriş koşulları (koşullu erişim) |
| 2. Hisar | Kurum yöneticisi (portal) | Asistan erişimi (AY, ADR-071), asistanın bağlantıları, araç kuralları (ADR-049), onay kartı (ADR-040) |
| 3. OAuth kapsamı | IdP yöneticisi (uygulama onayı) + kullanıcı (izin) | Hisar uygulamasının o sistemde isteyebileceği en geniş yetki |
| 4. Hedef sistem | Sistemin kendi yetki modeli (çoğunlukla IdP gruplarından, SCIM) | Kullanıcının gerçek yetkisi; kaynakta uygulanır |

- *Ayrılma:* IdP'de kapatılan kişinin Hisar girişi düşer; Hisar kullanıcıyı kurumdan çıkarınca saklanan bütün
  belirteçlerini siler; IdP'ye bağlı sistemlerde bağlı hesap zaten geçersizleşir.
- *Merkezi uygulama yönetimi:* IdP yöneticisi Hisar uygulamasını kurum için onaylar, kapsamını sınırlar, isterse
  kurum adına ön onay verir (izin ekranı çıkmaz) ve erişimi tek yerden keser.
- *Tam federasyon (OBO, ileride ID-JAG):* hedef sistemin belirteci her çağrıda IdP'nin kurallarıyla üretilir; Hisar
  uzun ömürlü belirteç saklamaz, yetki tamamen IAM'dedir — büyük kurumlarda hedef.
- *Tek grup kaynağı:* IdP grupları Hisar'a eşlenir (kurumsal giriş); aynı grup doküman erişimini (koleksiyon),
  asistan erişimini (AY) ve hedef sistemdeki rolü belirler.
- *Denetim:* her yazma hem Hisar denetiminde (kim, hangi asistan, kimin kimliğiyle) hem hedef sistemde kullanıcının
  kendi adıyla görünür.

**Riskler.** LiteLLM'in MCP kimlik paketi `_experimental` adında; sürüm sabit, yükseltme bu ölçümle tekrar edilir.
Doğrudan belirteç kaydı ucu, sunucuda kimlik bağlama `enforce` iken kapalıdır — o kipte akış geçitten yürütülür.

**Karar (TL, 2026-10-19: "onaylıyorum").** K1: kullanıcı kipinin ilk yolu portal güdümlü kullanıcı başına OAuth;
ardından IdP'si destekleyen kurumlar için OBO. K2: kurum / kullanıcı / karma. Uygulama aşamaları ADR onayından sonra ayrı planda (KK1 ön koşul, KK2 kimlik kipi +
OAuth akışı, KK3 Bağlı hesaplarım, KK4 OBO).

**Uygulama eki (KK0–KK3, 2026-10-19).**
- **Anahtar:** sohbet / arama / değerlendirme anahtarı kullanıcının kalıcı kimliğini `user_id` olarak taşır (takımda
  kalır; LiteLLM kullanıcı kaydı ve takım üyeliği gerekmez — KK0 ölçümü).
- **Kip:** `mcp_connections.identity_mode` (`tenant` | `user` | `mixed`, göç 0062). Kullanıcı kipinde tek LiteLLM
  sunucusu `oauth2` + `authorization_code`; karma kipte kurum kimlikli sunucu okuma, `<ad>_k` sunucusu yazma araçlarını
  taşır (takım izni ikiye bölünür).
- **İstemci:** keşif (RFC 9728 → RFC 8414 / OIDC; yoksa kök `oauth-authorization-server`) ve DCR resmî `mcp` SDK'nın
  yardımcılarıyla; DCR yoksa yönetici istemci bilgisini girer (K4). Sır `API_SECRETS_KEY` ile şifreli (`mcp_oauth_clients`).
  Dış istekler portal-api'den **mcp-egress** vekiliyle (portal-api `egress` ağına eklendi).
- **Akış:** `POST /mcp/oauth/start` (PKCE S256, `state` Redis'te `oauth:` öneki, 10 dk, tek kullanımlık, başlatan
  kullanıcıya bağlı) → sağlayıcı → `GET /mcp/oauth/callback` → kod değişimi → belirteç kullanıcının kimliğiyle geçide
  (2 dk ömürlü, yalnızca o sunucuya izinli geçici anahtarla; geçit yeniler). Hisar veritabanına belirteç yazılmaz;
  yalnızca kayıt (`mcp_user_links`, göç 0063: kim, ne zaman).
- **Katalog:** kullanıcı kipinde kurum kimliği olmadığından araç listesi bağlayan yöneticinin hesabıyla
  (`catalog_subject`); katalogdaki kurum içi kartta bu an onay.
- **Ajan:** kullanıcı kimlikli sunucuda araç önce listelenir (geçit listelenmemiş aracı tanımaz); belirteç yoksa geçit
  oturumu 401 → adım `auth_required` + bağlantının kısa adı → sohbette "<Sistem> hesabını bağla" kartı; model işlemi
  yapmış gibi davranmaz.
- **Yaşam döngüsü:** kullanıcı kendi hesabını kaldırır (Bağlı hesaplarım), yönetici bağlantıda herkesinkini kaldırır
  (`revoke-all`), kullanıcı kurumdan çıkınca `platform.user_removed` olayıyla connections bütün belirteçlerini siler.
- **Kanıt:** arka uç 1975 test; e2e `mcp-oauth.spec.ts` (yerel Keycloak deneme alanı + `scripts.dev_oauth_mcp`):
  bağla → araçlar ve asistan çağrısı kullanıcı adına → kaldır → `auth_required`. OBO (KK4) ayrı plan.

## ADR-073 — Otonom görevler, salt okunur (OT O1, 2026-10-19)

**Bağlam.** Kurumlar asistanlara sohbet açmadan, zamanlanmış iş vermek istiyor (her sabah açık kartların özeti, haftalık
rapor). TL kararı (2026-10-18): tam otonomi tek bir sisteme özel değil, çekirdek özellik; aşama aşama (O1–O4).

**Karar (O1; TL 2026-10-19, K1 zaman + elle, K2 owner/admin).**
- **Görev** (`agent_tasks`, harness, göç 0064): asistan + talimat + cron + sahibi + bildirim tercihi. Owner/admin yönetir.
- **Zamanlama DBOS'un kendi zamanlayıcısıyla** (§6, yığının yeteneği): görev başına `task-<kimlik>`, cron,
  `Europe/Istanbul`, kalıcı ve tek tetiklemeli; durdur / sürdür / şimdi çalıştır DBOS'un. Kendi zamanlama kodu yok.
  Kural: en sık saatte bir (dakika tek sayı). Portalda hazır kalıplar cron'a çevrilir.
- **Tek kod yolu:** tetik (portal-api, `tasks` kuyruğu; ana anahtar yalnızca orada) sahibini (kurumda mı), asistanı
  (yayında mı, sahibine açık mı — AY) denetler, sahibine görev anahtarı basar (`purpose=task`, `user_id` = sahibi — KK
  belirteci onun, grupları ve rolü) ve agent-service'in `/v1/runs` ucunu arka planda çağırır. Koşu `task` kanalında,
  `runs.task_id` ile; kuyruk, işçi, kurtarma, koşu izi ve webhook aynen. `RUNS_KEY_SECRET` portal-api'ye taşınmadı.
- **Kademe 0:** `task` kanalında yazma kararı yok (`deny`): yazma araçları modele hiç verilmez; kurum kuralları `task`
  kanalında da geçerli. Kod çalıştırma görevde kapalı (ADR-086 ile açıldı: görev asistanın yeteneğini değiştirmez).
- **Bütçe ve durdurma:** `tasks_per_tenant` (20; 0 = kurumda kapalı), `task_runs_per_day` (200); koşu başına mevcut ajan
  sınırları. Durdurma: görev, kurum ("Tümünü durdur"), platform (`tasks_per_tenant=0`). Üst üste `task_failures_to_pause` (3; kurum 1–5) başarısız koşu,
  sahibin çıkması, asistanın silinmesi / yayından kalkması ya da erişimin kalkması görevi durdurur ve sahibine bildirir.
- **Sonuç:** görev geçmişi (koşunun cevabı ve adım sayısı; ayrıntı Analitik › Koşular), sahibine e-posta (hiç / hata /
  her koşu; içeriksiz, göreve bağlantı — runs-worker kuyruğa koyar, platform `notify` gönderir).

**Sonuç.** O1 kabul ölçütü canlıda: form → DBOS zamanlaması → şimdi çalıştır → sahibin anahtarıyla `/v1/runs` →
geçmişte tamamlanan cevap (e2e `tasks.spec.ts`, iki boyut). O2: olay tetikleyicisi (imzalı gelen webhook), kademe 1–2
(taslak / onay kuyruğu), üye görevleri.

**Ek — O2 (TL 2026-10-19, "uygundur devam et"; K1 gizli adres yalnızca yönetici, K2 üye kademe 2'yi kendi görevinde
açar, K3 kademe 2'de kurum kimliğiyle yazma).**
- **Kademe** (`agent_tasks.level`, göç 0066; görev anahtarında `task_level`): 0 `deny`, 1 `dry_run` (öneri; "Uygula"
  görevi bir kez kademe 2'yle çalıştırır), 2 `approve` (sahibinin onay kutusu; ömür `task_approval_ttl_s`).
- **Onay:** portal sahibine yeni görev anahtarı basar, `/v1/runs/{id}/actions` arka plan yoluyla sürer; görev anahtarı
  aynı `task_id`'li koşuya erişir, devam koşunun `key_ref`'ini kararı verenin anahtarına çevirir.
- **Olay tetikleyicisi:** `/v1/tasks/{kurum}/{görev}/trigger` (API ana makinesi) — imza giden webhook'un kodu ve biçimi
  (`webhook_delivery.verify`); sır görev başına, şifreli, bir kez gösterilir. Gizli adres (yalnızca yönetici) belirtecin
  yalnızca özetini saklar. Gövde `task_events`'te (7 gün), iş yalnızca olay kimliğini taşır (§2); `Idempotency-Key`
  tek koşu; doğrulanamayan her istek aynı 401.
- **Üye görevleri:** herkes kendi adına (`tasks_per_user`); yönetici hepsini görür, durdurur, siler; düzenleme sahibin.
- **Gözlem:** `hisar_task_runs_total{outcome}`, `hisar_task_auto_paused_total{reason}`, alarm `TaskFailureRateHigh`.

**Sonuç (O2).** e2e `tasks-approval.spec.ts` (iki boyut): imzalı olay → onay kutusu → onay → koşu tamamlandı. Plandan
sapmalar: onay kutusu "Onaylar" ekranı yerine Görevler sayfasının başında (üst çubuk sayacı yok); toplu onay yok;
`hisar_task_approvals_pending` göstergesi yerine `outcome="awaiting"` sayacı; alarm eşiği %50 + en az 4 koşu/saat
(görev hacmi düşük, %30 tek hatada çalardı).

**Ek — görev sonucunu e-postayla göndermek (TB3, TL K-E 2026-10-24: maskeli metin, varsayılan kapalı).** Bugüne kadar
e-posta yalnızca bağlantı taşıyordu ("içerik portalda"). Yeni: görevde `email_result` (göç 0070) ve kurum bayrağı
`task_result_email` (varsayılan 0; kurum sahibi Görev ayarları'ndan açar). Tamamlanan koşuda runs-worker yalnızca kimlik
taşıyan `task_result` bildirim işini kuyruğa koyar (§2); portal-api'deki gönderici cevabı `runs`'tan (harness sözleşmesi,
aynı kiracı işlemi) okur, kurumun koruma kurallarıyla — desen paketinin bütün desenleri ve kurumun kendi kuralları MASKE
kipinde, kurumun "cevabı da tara" ayarından bağımsız (paylaşılan geri bildirimle aynı `GuardrailStorageMasker`,
ADR-036) — maskeler ve kurum SMTP'siyle sahibine yollar. Ek gitmez, bağlantı gider; en çok 8000 karakter. Denetim
`task.result_emailed` (koşu, karakter sayısı). "İçerik loglanmaz" değişmez: log ve denetimde metin yok; e-posta
kullanıcının kendi sonucudur. Gönderimde bayrak ve seçenek yeniden okunur; desen paketi yoksa maskesiz metin gitmez.
**Reddedilenler:** ham metin (KVKK); ek dosyalar (boyut, sızıntı yüzeyi); ajanın bağlı e-posta aracıyla göndermesi
(K-E alternatifi; onaylı yazma olarak zaten mümkün). **Geri dönüş koşulu:** maskeleme kaçağı bulunursa bayrak platformca
0'a çekilir (`make limit-set`), özellik kurum bazında kapanır.

## ADR-074 — Asistan arşivi: silme yerine pasife alma (AR, 2026-10-19)

**Bağlam.** Silme tek adımdı ve onunla açılan bütün konuşmaları, geri bildirimleri, sürümleri, gömme ayarlarını ve
değerlendirme setlerini götürüyordu; süren / onay bekleyen koşu, bağlı görev ve onu alt asistan olarak kullanan asistan
denetlenmiyordu (TL: "işi bitmeden silinememeli").

**Karar (TL 2026-10-19; K1 kalıcı silme yalnızca arşivden, K2 kalıcı silmede konuşmalar silinir).**
- **Arşiv** (`assistants.archived_at`, göç 0065): varsayılan eylem. Arşivdeki asistan hiçbir kanalda çalışmaz —
  katalog okuması bayrağı taşır, harness çözücüsü (portal, API, gömme, alt asistan, değerlendirme) ve portal sohbeti
  `assistant_archived` (409) döner; Agent Protocol listesinde yok; üye listesinde yok; görevler tetikte durur. Konuşmaları
  okunur kalır, analitik ve denetim kaydı adıyla durur. "Arşivden çıkar" geri getirir.
- **Süren iş:** kuyrukta / çalışan / onay bekleyen koşu varken arşivlenmez (`assistant_busy`); `cancel_runs` ile koşular
  iptal edilip arşivlenir (iptal `/v1/runs` iptaliyle aynı anlam). Arşivlemeden önce etki listesi: görevler, onu alt
  asistan olarak kullananlar (taslak ya da yayın sürümü), gömme, son 30 günde API çağrısı.
- **Kalıcı silme:** yalnızca owner, yalnızca arşivden (`assistant_not_archived`); süren koşu, görev ya da onu alt asistan
  olarak kullanan (arşivde olmayan) asistan varsa `assistant_delete_blocked` (ayrıntıyla). Giden veri değişmedi.
- Studio süren işi ve görevleri harness tablolarından dar bir okuma portuyla (`AssistantWorkload`) görür.

**Sapma.** Planda "dört göz açıksa kalıcı silme istekle" vardı; uygulanmadı (kalıcı silme zaten owner'a ve arşive
bağlı). İstenirse dört göz türü olarak eklenir.

## ADR-075 — Otonom görevler, kademe 3: kurala uyan yazma onaysız (OT O3, 2026-10-19)

> **Değişti → ADR-082** (görevin ortak thread'i kalktı).

**Bağlam.** O2'de görevin her yazması sahibinin onay kutusuna düşüyordu. Tekrar eden, sınırları belli işler (ör. "SCRUM
projesinde kapanan kartın notunu ekle") için her seferinde onay iş yükü; ama yazmayı onaysız açmak §7.8'in istisnasıdır.
TL kararı (2026-10-19, "uygundur çerçeveye göre ilerle"; K1 kurum kuralı, K2 `api_auto_tools` taşınmaz, K3 eşikler,
K4 sahibi ister / başka yönetici onaylar, K5 görevin kendi thread'i).

**Karar.**
- **İzin kaynağı kurum kuralı** (ADR-049 eki): `auto` sonucu, tek onaylı yazma aracı, yalnızca `task` kanalı; `deny` /
  `approve` her zaman önce. Çerçeve karşılığı `HumanInTheLoopMiddleware`'in `InterruptOnConfig.when` koşuludur; ara
  katmanın kendisi ADR-059 K2 gerekçesiyle kullanılmaz, karar araç katmanımızda (`write_gate.py`, `api_auto_tools`
  dalının yanında, ikinci yol yok).
- **Kapı** (`domain/autonomy.py` saf, `services/task_gate.py` toplar): kural var; yayındaki sürümün parmak iziyle biten
  son değerlendirme kurumun eşiklerini geçer (`task_autonomy_min_score` 95, `_max_unstable_pct` 5,
  `_min_repeats` 3, `_eval_max_age_days` 30); her `auto` aracı için koşunun anlık soru setinde en az
  `_cases_per_tool` (3) soru beklenen araçla; bağlantı kullanıcı kimlikli (ADR-072 K1: kurum kimliğiyle otonom yazma
  yok). Eşikler kısıttır ve platform aralığıyla yalnızca sıkılaşır (`BOUNDS`).
- **Dört göz** (ADR-052 eki `task_autonomy`): kapı tutunca sahibi ister, başka yönetici onaylar.
- **Çalışma anı:** görev anahtarında `task_level=3`; izin katmanında `task` + 3 → `approve`, `auto` eşleşen çağrıda
  `task_auto` (kademe 3 + kural + kullanıcı kimliği) onayı kaldırır. Bütçe (`task_auto_writes_per_run` 5,
  `_per_day` 50) ve tekrar koruması (aynı araç + argüman `task_auto_dedupe_h` 24 saatte ikinci kez) tutmazsa yazma
  onaya düşer. Her onaysız yazma `task_auto_writes`'a (argüman yok, SHA-256 özeti; göç 0067) ve denetime
  (`task.auto_write`) yazılır, adım "auto" işaretli (geçmişte "Kendisi yaptı").
- **Kendiliğinden iniş:** tetikte kapı yeniden denetlenir; tutmazsa görev kademe 2'ye iner (neden portalda, denetim
  `task.level_lowered`, sahibine e-posta) ve koşu kademe 2'yle yine yapılır. 24 saatte `task_auto_failures_to_lower`
  (3) başarısız onaysız yazma da indirir. Yeniden kademe 3 yeni istekle.
- **Görev belleği (K5, LangGraph'ın zamanlanmış koşu modeli):** görev koşusu görevin kendi thread'inde (thread kimliği
  = görev kimliği): önceki koşular checkpointer'dan bağlamda, koşular sırayla (DBOS bölümü); onayda duran görev yeni
  koşu başlatmaz; asistan değişince ya da görev silinince thread sıfırlanır. `BaseStore` O4'te değerlendirilir.
- **Gözlem:** `hisar_task_auto_writes_total{outcome}`, `hisar_task_level_lowered_total{reason}`; alarmlar
  `TaskAutoWriteFailureRateHigh`, `TaskAutoBudgetExceeded`.

**Reddedilenler.** `ToolCallLimitMiddleware` ile bütçe (aşımda engeller ya da bitirir; bizde onaya düşmeli ve yalnızca
otomatik yazmalar sayılır); görev başına ayrı araç listesi (argüman koşulu yeniden yazılırdı, K1); `api_auto_tools`'u
şimdi kurallara taşımak (API davranışı değişirdi, K2); kurum kimlikli bağlantıda onaysız yazma (ADR-072 K1).

**Ek (O4, ADR-076).** Kademe 4 aynı kapının üstüne kurulur; tetikte kapı tutmazsa iniş bir kademedir (4 → 3 → 2);
kademe değişimleri `task_level_changes`'te.

**Sonuç.** Göç 0067; uçlar `GET/POST /tasks/{id}/autonomy`; hata kodları `task_autonomy_gate`,
`task_autonomy_request`; e2e `tasks-autonomy.spec.ts` (kullanıcı kimlikli bağlantı, kural, 3 tekrarlı ölçüm, dört göz,
imzalı olay → kendisi yaptı). O3 dışında kalan çerçeve boşlukları: onayda `edit` / `respond` kararı, Agent Protocol'de
zamanlanmış koşu ucu, uzun işte plan aracı (O4).

## ADR-076 — Otonom görevler, kademe 4: tam otonomi (OT O4, 2026-10-19)

> **Değişti → ADR-082 / ADR-086** (plan ve belleğin kademe şartı, ayrı `task_memory` anahtarı kalktı).

**Bağlam.** O3'te görev yalnızca kurum kuralına uyan yazmaları onaysız yapıyordu. Sınırları belli, kademe 3'te sorunsuz
çalışmış görevler için her işleme kural yazmak yük; ama onaylı yazma listesinin tamamını açmak §7.8'in en geniş
istisnasıdır. TL kararı (2026-10-19, "plan uygundur"; K1–K5 öneriler; ek: pilot olduğu için kademe 3 geçmişi ve ölçüm
eşikleri kurum bazında iki yönde ayarlanabilir).

**Karar.**
- **Kademe 4:** asistanın onaylı yazma listesindeki bütün araçlar onaysız; kurum kurallarının `deny` / `approve`
  sonuçları geçerli; yalnızca kullanıcı kimlikli bağlantı (ADR-072 K1). Bütçe, tekrar koruması ve hatada iniş O3 ile
  ortak (iniş bir kademe: 4 → 3).
- **Kapı:** O3'ün dört şartı (araçlar onaylı yazma listesinden, her biri için soru, ölçüm eşiği `task_full_min_score`)
  + **kademe 3 geçmişi** (`task_level_changes`: kademe 3'te en az `task_full_min_days` gün, en az
  `task_full_min_auto_writes` onaysız yazma, hata en çok `task_full_max_failure_pct`, iniş en çok
  `task_full_max_lowerings`) + **kurum izni** (`task_settings.full_autonomy`, yalnızca owner; platform bayrağı
  `task_full_autonomy_allowed`). Eşikler pilot için kurum bazında iki yönde (`BOUNDS` geniş aralık; operatör konsolu).
- **Dört göz** (ADR-052 eki): `task_autonomy` isteği `level: 4` ile; yalnızca kademe 3'teki görevden; onaylayan başka bir
  **owner**.
- **Durdurma:** kurumdan tek tık (`POST /tasks/full-autonomy/stop`) ve kurum ayarı kapanınca kademe 4 görevler 3'e
  iner; tetikte kapı tutmazsa bir alt kademenin kapısına bakılır, kalınan kademe yazılır ve koşu yine yapılır.
- **Bütçe (K5):** LiteLLM anahtarının kendi alanları — görev anahtarına `tpm_limit` (`task_tpm`) ve `max_budget`
  (`task_run_max_spend_cents`); aşımda koşu `budget_exceeded` / `quota_exceeded`, sahibine her zaman bildirim.
- **Plan ve bellek (K3):** asistan ayarı `planning` → LangChain `TodoListMiddleware` (`write_todos`); `task_memory` →
  LangGraph `AsyncPostgresStore` üzerinde `hatirla` / `hatirlananlar` (ad alanı `task.<görev>`, `task_memory_items`);
  yalnızca kademe 3–4 görevin kök çalıştırmasında. Bellek portalda listelenir ve silinir; görev silinince gider.
- **Onayda düzenle / not düş (K4):** karar türleri `approve | reject | edit | respond` (HITL biçimi; ara katman ADR-059
  K2 gerekçesiyle kullanılmaz) bütün kanallarda — portal sohbeti, gömme, `/v1/runs`, Agent Protocol `command.resume`,
  görev onay kutusu. Düzenlenen argümanla araç bir kez çalışır ve kurum kuralı yeniden değerlendirilir; not düşülünce
  işlem yapılmaz, not modele araç sonucu olarak döner. Denetimde "edited" işareti; argüman yazılmaz.
- **Şeffaflık:** haftalık özet (pazartesi; yalnızca sayılar), `GET /tasks/weekly`; metrikler
  `hisar_task_auto_writes_total{outcome, level}`, `hisar_task_budget_exceeded_total`,
  `hisar_task_full_autonomy_enabled_total`; alarmlar `TaskFullAutonomyFailures`, `TaskFullAutonomyEnabled`.

**Reddedilenler.** Kendi bütçe sayacı (LiteLLM anahtar alanları var); kendi plan aracı (`TodoListMiddleware` var);
bellek için yalnızca thread geçmişi (bağlam büyür; store küçük ve açık); kurum kimlikli bağlantıda tam otonomi.

**Sonuç.** Göç 0068 (`level` 0–4, `task_level_changes`, `task_settings`, `store`); uçlar `GET/PUT /tasks/settings`,
`POST /tasks/full-autonomy/stop`, `GET /tasks/weekly`, `GET /tasks/{id}/memory`, `DELETE /tasks/{id}/memory/{key}`,
`POST /tasks/{id}/autonomy {level: 3|4}`; e2e `tasks-autonomy.spec.ts` kademe 4 devamı (pilot eşikleri kurum bazında
gevşetilir, owner onayı, kurala uymayan olay da onaysız) iki boyutta.


**Ek — kurumun görev ayarları (OT O4 §10, 2026-10-20).** Kurum sahibi kademe 3–4 eşiklerini ve koruma sınırlarını
portaldan değiştirir (TL K1); kapasite, onay süresi, bütçe ve platform bayrağı operatörde kalır. İkinci bir ayar deposu
yok: aynı `limits` satırı, `LimitsService.change(within_bounds=True)` (yalnızca `BOUNDS` aralığı, iki kat kuralı yok),
aynı `limit.changed` denetimi; kurumun yazdığı `by = kurum:<kullanıcı>`, gerekçe isteğe bağlı (K2, varsayılan "kurum
ayarı"). "Varsayılana dön" yalnızca kurumun koyduğu değerde; operatörün koyduğunu operatör kaldırır. Bütçe bütün görev
koşularında kalır, günlük bütçe yok (K3); `TaskFullAutonomyEnabled` `warning` (K4). Ürün kararı
`harness/domain/task_limits.py`'de, servis `TaskLimitsService`; uçlar `GET /tasks/limits`, `PUT /tasks/limits/{key}`,
`POST /tasks/limits/{key}/reset`; portal Görevler › Görev ayarları; e2e `tasks-limits.spec.ts` iki boyutta.

**Ek — kurumun araç sınırları (DYS, 2026-12-30).** Kurum sahibi `agent_tool_calls_per_run` (5–100) ve `agent_calls_per_tool` (2–50) değerlerini Ayarlar › Asistanlar'dan değiştirir; mekanizma ve izin görev ayarlarınınkiyle aynı. Fark: aralık yalnız kurumun yazmasında geçerlidir (`TENANT_BOUNDS`); operatör 0 (sınırsız) ve daha büyük değer verebilir, iki kat kuralı operatörde sürer. Kurum aynı aracın sınırını toplamın üstüne çıkaramaz. Toplam, kesin tavan değildir: koşu sayacı kalıcı tutulmaz ve süren paralel alt görevler anlık sayılmaz.

Varsayılan `agent_calls_per_tool` 6 → 15. Bu, "tek seferde en çok iki kat" kuralının (docs/11 › Gevşetme süreci) TL onaylı, tek seferlik istisnasıdır. Dayanak: 6 hakkı teklif asistanı denemesinde yetmedi (TL gözlemi, 2026-12-30: "Araç kullanma hakkım doldu"); nedenin bu sınır olduğu ölçülmedi. Geri dönüş: 15 ile asistanların aynı aracı sonuç almadan art arda çağırdığı ya da jeton harcamasının bu yüzden arttığı görülürse varsayılan 6'ya döner; kurumların kendi yazdığı değerler değişmez.


## ADR-077 — Süreç boşlukları: otomatik kapı denetimi, acil durum, anayasa değişikliğinin yürürlüğü (TB5.5, 2026-10-24)

**Bağlam.** ANAYASA §17'de üç süreç boşluğu açıktı: kapı kaydının CI'da denetimi (6), üretim kesintisinde sıra (7),
anayasa / rol dosyası değişikliğinin yürürlük anı (11). Dönüşüm döneminde (§10 notu) denetmen pasif, tek onaycı TL.

**Karar (TL, K-S, 2026-10-24: "önerilenler").**
- **6:** CI'da `Kapı kaydı` işi itilen her commit'in (birleştirmeler hariç) iletisinde `TL onayı: <tarih> — "<söz>"`
  satırını arar; yoksa kırılır. Yalnızca standart kütüphaneli betik (`.github/scripts/tl_onayi.py`), yeni bağımlılık
  yok. Yazım muafiyeti `Kapı muafı: yazım` satırıyla, yalnızca `docs/` Markdown'ında (anayasa ve planlar hariç).
- **7:** acil = üretim kesintisi; TL'nin yazılı onayıyla önce en küçük düzeltme (`Acil: <neden>` satırı), plan ve
  kapılar 24 saat içinde.
- **11:** anayasa ve rol dosyası değişikliği TL onaylı commit'le yürürlüğe girer; denetmen sonradan UYGUN DEĞİL derse
  TL karar verir, gerekirse TL onaylı geri alma commit'i.

**Reddedilenler.** Denetmen kaydı ve plan SHA'sı denetimi şimdi: denetmen pasifken kayıt üretilmiyor, iş hep kırılırdı
(denetmen kapısı açılınca eklenir). Git kancası (yerelde atlanabilir; CI bağlayıcı). Acilde kapısız kalıcı değişiklik.

**Geri dönüş koşulu.** Onay satırı denetimi gerçek işi engelliyorsa (ör. üçüncü taraf otomatik commit'leri) muaf
yazar listesi TL onayıyla eklenir; denetim kaldırılmaz.


## ADR-078 — Tarayıcı ajanı: Playwright MCP sandbox pod'unda (TA, 2026-10-25)

**Bağlam.** Ajan web sayfasını açıp okuyamıyor, form dolduramıyordu; platformda tarayıcı yoktu (Playwright yalnızca
ön yüz e2e'sinde). TL (2026-10-24): "bunu yapalım"; kararlar: kurumun izin listesi, yazan işlemler onaylı, sitelere
giriş ilk sürümde yok.

**Karar.**
- **Bileşen (§6, önce hazır çözüm):** Playwright MCP (Microsoft, Apache-2.0) — tarayıcı denetim kodu yazılmaz.
  Sayfayı erişilebilirlik ağacıyla verir (`[ref=eN]`), görsel model gerekmez. Taban `mcr.microsoft.com/playwright/mcp`
  0.0.83 (2026-09-28, en az iki haftalık), özetle sabit; kendi imajımız `hisar-sandbox-browser:N` (uid 10001,
  başlatıcı `start.mjs`).
- **Yalıtım:** kod çalıştırmayla aynı (ADR-065): agent-sandbox şablonu, kurum namespace'i, Pod Security
  `restricted`, gVisor; tarayıcı, sandboxd'li pod'da ikinci konteyner. Ağ yalnızca çıkış vekilinden ve kurumun alan
  adı listesinden (yalnızca HTTPS CONNECT 443, özel adresler kapalı); Chromium kimlikli vekili Playwright'ın
  `launchOptions.proxy` alanıyla alır. Sayfanın kendi araçları (WebMCP), görsel, pdf, devtools kapalı.
- **Bağlanma:** harness mevcut MCP istemcisiyle, sandbox-service'in geçidi üzerinden. Okuma araçları (açma, geri,
  sayfa ağacı, bekleme, sekmeler) serbest; yazan araçlar (tıklama, yazma, form, seçim, tuş, iletişim kutusu) MCP yazma
  aracı gibi `WriteGate`'ten geçer (onay kartı, görev kademeleri). Keyfi kod (`browser_evaluate`,
  `browser_run_code_unsafe`), dosya yükleme, sürükleme, ekran görüntüsü dışarıda.

**Reddedilenler.** LangChain `PlayWrightBrowserToolkit` (form / yazma aracı yok); browser-use, Stagehand (kendileri ajan
döngüsü: onay ve denetim bizim katmanımızdan geçmez, güçlü / görsel model ister); Chrome DevTools MCP (hata ayıklama
odaklı); kendi Playwright sarmalayıcımız (§6).

**Kanıt (yerel, 2026-10-25).** İmaj salt okunur kökle, 10001 olarak çalıştı; gerçek çıkış vekilimizle izinli alan adı
açıldı, izinsiz alan adı ve düz HTTP vekilde reddedildi (`egress.denied`); araç listesi ve okuma / yazma ipuçları
sunucudan okundu.

**Geri dönüş koşulu.** Tarayıcı kaynak tüketimi sandbox düğümünü zorlarsa ya da gVisor altında Chromium kararsızsa
özellik platform bayrağıyla kapanır; ayrı tarayıcı düğümü (Sandbox ölçeği, §16) değerlendirilir.

**Ek 1 — taban 0.0.86 (GGI, 2026-12-04; Ubuntu 24.04; yayın notları 0.0.84–0.0.86 okundu); geri dönüş koşulu aynı.**

## ADR-079 — Güvenlik tarama araçları (GT, 2026-10-25)

> **Değişti → gecelik tarama** (gecelik Trivy taraması CI'a bağlandı (`security-nightly.yml`); ADR eki yok).

**Bağlam.** TL (2026-10-25): "sistemde full bir security scan yapalım"; araçlar test aracı olarak eklenir, önce rapor.
Yığında güvenlik taraması yoktu (ruff'ın `S` kuralları bilerek kapalı; bağımlılık ve imaj zafiyeti hiç taranmıyordu).

**Karar.** Yalnızca geliştirme ve CI'da, üretimde çalışmayan araçlar; sürümler en az iki haftalık, imajlar özetle sabit:
pip-audit (uv.lock → OSV), npm audit (npm'in kendisi), Trivy (depo: bağımlılık + IaC + sır; bütün imajlar), Semgrep CE
(yalnızca açık kural paketleri, `--metrics=off`), ruff `S` (tek seferlik, ayar değişmez), OWASP ZAP baseline (yalnızca
yerel yığın). Giriş `make security-scan` (`infra/security/scan.sh`); ham çıktılar commit edilmez
(`evals/reports/guvenlik/`, sır bulgusu içerebilir), özet `docs/guvenlik/`. Kaynak kodu dışarı gönderilmez; `.env`
taranmaz.

**Reddedilenler.** Snyk, Semgrep Cloud, GitHub Advanced Security gibi kodu ya da bağımlılık listesini dış servise
gönderen araçlar (§7.11); Bandit (ruff'ın `S` kuralları aynı denetimi yapıyor, yeni araç gerekmez); gitleaks (Trivy'nin
sır taraması yeterli).

**Geri dönüş koşulu.** Bir araç gürültüsü (yanlış pozitif) yararından büyükse kaldırılır; CI'a bağlamak ayrı karar.

**Ek 1 — Trivy istisna dosyası (GGI, 2026-12-04).** TL (2026-12-04): "Evet, bitiş tarihli (Önerilen)". Gecelik
Trivy'de düzeltmesi henüz kurulamayan bulgu (yukarı akışta bekliyor ya da düzeltilmiş sürüm iki haftalık değil)
`infra/security/trivyignore.yaml`'a yazılır; Trivy'nin kendi `--ignorefile` biçimi (`.trivyignore.yaml`, Trivy
0.75.0). Kurallar:
1. Dosya boş başlar (`vulnerabilities: []`); satır eklemek bulguyu kapatmanın yerine geçmez, yalnızca bekleme süresidir.
2. Her satırda `id`, `statement` (gerekçe: neden şimdi kurulamıyor, hangi sürümle kapanacak) ve `expired_at`
   (YYYY-AA-GG) zorunlu. `expired_at` eklendiği günden en çok 45 gün sonrası; test bugünden en çok 45 gün sonrasını
   kabul eder. `purls` ya da `paths` zorunlu; tek pakete daraltılamıyorsa `statement` nedenini yazar ve satır TL
   kararıyla girer. `expired_at`'i geçen satırı Trivy uygulamaz (bulgu geri döner, iş kırmızı); ayrıca
   `backend/tests/test_pip_audit_ignore.py` eksik alanı, geçmiş ya da 45 günden ileri tarihi ve daraltmasız satırda
   `statement`'ta daraltma gerekçesinin yokluğunu kırmızıyla yakalar. Uzatmak TL kararıdır (pip-audit istisnasıyla
   aynı). Sandbox ve tarayıcı imajları (`hisar-sandbox`, `hisar-sandbox-browser`) için satır eklemek `security`
   danışmasıyla.
3. Kapsam: yalnızca imaj taramaları — `security-nightly.yml` › `images` ve `own-images` işleri ile
   `infra/security/scan.sh` imaj adımı. Kilit dosyaları (`locks` işi) ve her push'taki pip-audit / npm audit bu
   dosyayı kullanmaz; pip-audit'in istisnası `pip-audit-ignore.txt`'te kalır.

**Geri dönüş koşulu.** Dosyada aynı anda süresi uzatılmış satır birikirse (uzatma kararı iki kez aynı satıra verilirse)
ya da istisna dosyası bir çeyrek boyunca hiç boşalmazsa mekanizma TL'ye yeniden sorulur; kaldırılırsa
`--ignorefile` bağımsız değişkenleri ve dosya silinir, tarama istisnasız kırmızıya döner.

**Reddedilenler.** `.trivyignore` düz metni (gerekçe alanı ve paket daraltması yok) ve VEX belgesi (bu iş için ağır,
ürün başına beyan ister).

## ADR-080 — Şablon kataloğu: operatörden kurumlara dağıtım (SK, 2026-10-28)

**Bağlam.** TL (2026-10-28): "Tüm kurumlar için sonradan oluşturacağımız şablonları distribute edebilmeliyiz … ayrı bir
rol … ve mekanizma". Şablonlar yalnızca `catalog/*.yaml` idi: yeni şablon commit + `guncelle.sh` ister, her kurumda
aynı görünür, şablon değişince kuruma haber gitmez.

**Karar.** Studio'da kiracısız katalog (pazaryeri kataloğuyla aynı desen, göç 0071): `catalog_templates` (taslak, durum
taslak / yayında / geri çekildi, hedef herkes / seçili), `catalog_template_versions` (yayımlanan belge, değişmez:
`UPDATE` yetkisi yok), `catalog_template_audience` (seçili kurumlar; kiracının satırı, RLS + FORCE, operatöre ayrı
politika). Yazan yalnızca `hisar_ops` (ops-api), `hisar_app` okur, `hisar_ro` görmez. Dosya şablonları "yerleşik"
kalır. Kurumun kataloğu = yerleşik + hedefi kurumu tutan yayındaki son sürümler; ikisi aynı kurallardan geçer
(`studio/domain/template_rules.parse_template`: kısa ad, `Definition.validated`, katalog skill'leri, platform araç
tavanı, `verified` için ≥ 40 senaryo). Yerleşikle çakışan ya da kurala uymayan veritabanı şablonu atlanır (log, içerik
yok); yayımda da reddedilir (adım 3). Asistan şablonu bugünkü gibi kopyalar (`template_slug`, `template_version`).
Operatör işlemleri kiracısız olduğundan kurumun `audit_log`'una değil, studio'nun yalnızca eklenen
`catalog_template_events` tablosuna (göç 0072) yazılır.

**Reddedilenler.** Pazaryeri paketi (ADR-062): mühürlü / kurulan ajan içindir, şablon açık ve kopyalanıp düzenlenir;
şablonları kurum tablolarına kopyalamak (her yayında N kurum yazımı, hedef değişince temizlik); dosya kataloğunu
çalışırken yeniden okumak (dağıtım yine commit ister, hedef yok).

**Geri dönüş koşulu.** Operatör şablonu hiç kullanılmazsa tablolar boş kalır, davranış dosya kataloğuyla aynıdır.

## ADR-081 — Sandbox internet erişiminde kurumun seçtiği kip (IE, 2026-10-28)

**Bağlam.** ADR-053 kod çalıştırmayı (ve ADR-078 ile web tarayıcısını) kurumun alan adı izin listesine bağladı. TL
(2026-10-28): "biz 1000 tane siteyi tek tek mi ekleyeceğiz" / "insiyatifi müşteriye bırak … müşteri kendi karar
versin". İzin listesi toplu eklemeyle ve 200 kayda kadar büyüdü (IE adım 2–3), ama geniş gezinme isteyen kurum için
yine yetmez.

**Karar.** Kurum başına kip (göç 0074, `tenant_sandbox_internet`): `allowlist` (varsayılan, ADR-053 davranışı) ya da
`open` (engel listesi dışında HTTPS ile her genel site). Engel listesi aynı tabloda `kind = block`. Vekil yine durum
tutmaz: oturum belirteci desen taşır — izin listesinde alan adları, açık kipte `*` ve `!` önekli engellenenler
(`host_allowed`: engel önce). Kipten bağımsız kalanlar: yalnızca HTTPS (CONNECT 443), iç / özel adrese çözülen ad
reddedilir, asistanda "İnternete çıkabilir" / "Web tarayıcısı" ayrıca açılmalı, tarayıcının yazan işlemleri onaylı,
her bağlantının alan adı `egress.allowed` / `egress.denied` loguna yazılır. Kipi yalnızca owner / admin değiştirir;
değişiklik denetimde (`sandbox.internet_mode_changed`). Açık kipe geçişte portal riski açıkça yazar.

**Bilinen risk (kurumun kabulü).** Açık kipte sayfa açmak ve okumak onaysızdır: sayfaya gizlenmiş bir talimat ajanı
başka bir siteyi açmaya yönlendirebilir, adres satırıyla veri o siteye taşınabilir (docs/07 › talimat saldırısı).
Platform bunu engellemez, görünür kılar (onay penceresi, log); karar kurumun.

**Reddedilenler.** Platform genelinde açık internet (kurumun kararı olmaktan çıkar); açık kipte de gezinmeyi onaya
bağlamak (her sayfa için onay kartı: kullanılmaz); belirtece ayrı engel alanı (aynı desen listesi harness →
sandbox-service → vekil zincirini değiştirmeden taşır); vekilin sandbox-service'e sorması (ADR-053'ün durumsuz vekil
kararı bozulur).

**Geri dönüş koşulu.** Kip `allowlist`'e alınınca izin listesi aynen geçerli olur (satırlar saklanır).


## ADR-082 — Görev koşusu kendi thread'inde, plan her kanalda, bağlam özeti (AM2, 2026-10-29)

**Bağlam.** Ajan mimarisi değerlendirmesi (`docs/planlar/AM.md`, TL onayı 2026-10-29). SV provasında bozuk bir görev
koşusu, görevin ortak thread'i (OT O3 K5) yüzünden sonraki koşulara taşındı. Ayrıca:
- plan yalnızca kademe 3–4 görevde açıktı;
- uzun geçmiş özetlenmeden düşüyordu;
- uzun görev thread'i sonunda `context_too_long` ile bitiyordu.

**Karar.**
- **Görev koşusu kendi thread'inde:** `uuid5(görev, koşu)`, saklanır; kuyruk bölümü görev.
  - Süreklilik görev belleğinde; bellek araçları her kademede.
  - Görev silinince koşu thread'leri gider; asistan değişince görev belleği sıfırlanır.
- **Plan her kanalda:** `TodoListMiddleware`, asistan ayarıyla, kök çalıştırmada.
  - Adım katmanı çerçevenin `Command` yanıtını korur (önceden metne çevriliyor, `todos` durumu kayboluyordu).
  - Portalda plan kartı.
- **Bağlam özeti:** çerçevenin `SummarizationMiddleware`'i, Türkçe istem, `context_summary_*` kısıtları.
  - Bütçe ara katmanı (ADR-032) son çare olarak kalır.
  - Tur sınırı özetin katladığı turları da sayar.
- **Portal konuşmasının saklı özeti:** `conversation_summaries` (göç 0075; `hisar_ro` kapalı, CASCADE).
  - Kayıtlı konuşmada geçmiş düşmez, özetlenir.
  - Eşik `min(bütçe × %70, chat_history_tokens)`: KV payı ADR-032'deki gibi sınırlı.

**Önceki ADR'lere ek.** ADR-075 / OT O3 K5: görevin ortak thread'i kalktı. ADR-076: plan ve görev belleğinin kademe
şartı kalktı. ADR-032: düşen geçmiş artık özetlenir (portal konuşması).

**Reddedilenler.**
- Görev thread'ini her istek değişiminde sıfırlamak: bozuk koşu yine bir sonrakine taşınırdı.
- Özeti `conversations` sütununda tutmak: `hisar_ro` o satırı okuyor.
- Kendi özet kodumuz: çerçevenin ara katmanı var (§6.1 Ç1).

**Kanıt.**
- Tam takım; özet, tur sınırı, görev thread'i ve konuşma özeti testleri.
- `make eval-patterns` (AM1) sunucuda güçlü modelle önce / sonra; TL koşar, rapor `evals/reports/`.


## ADR-083 — Alt görev: orkestratör ve skill kapsamlı alt ajan (AM3, 2026-10-30)

**Bağlam.** `docs/planlar/AM.md`. Tek düz döngüde ajan bütün araçları görüyor, alt asistana yalnızca metin gidiyordu.

**Karar.** Sabit graf değil orkestratör deseni (Anthropic, Claude Code). `sub_task` aracı, asistanın daraltılmış kopyasını
aynı motordan iç içe grafik olarak koşar. Skill'e `tool_scope` (yalnızca daraltır; göç 0079). Kökte yazma aracı yok. Ortak
çalışma alanı, `response_format` ile tipli sonuç, isteğe bağlı plan onayı. Görev başına sabit sınır yok (TL): sınırlar
varsayılan kapalı, kurum Ayarlar'dan koyar.

**Reddedilenler.** Her işte sabit plan grafı (yalnızca ölçüm gerektirirse, AM7), ayrı rol kavramı, deepagents.

**Kanıt.** Birim testleri; `make eval-patterns path=orchestrator` sunucuda güçlü modelle (TL). Ölçüm sonrası düzeltmeler ayrı.

**Ek (2026-12-02, KY — `docs/planlar/KY.md`).** "Kökte yazma aracı yok" kararı daraltıldı: `subtasks` açıkken kök,
asistanın onaylı yazma araçlarını (bağlı sistem, ADR-040) kanalın izin kararıyla (ADR-044) alır ve tek yazma işini
(kayıt açma, güncelleme, yorum, e-posta) kendisi yapar; onay `WriteGate`'te, kökte tek kart (ADR-054) — `subtasks`
kapalı asistanla aynı yol. Asistan talimatı bir yazma işini belirli bir alt göreve veriyorsa talimat geçerlidir
(`sub_task` açıklamasında öncelik cümlesi; ör. katalog şablonu `vulnerability-impact-analysis`). Alt görev büyük, farklı araç gerektiren ve bağımsız toplama işleri içindir; kapsamı yazma
içeren alt görev yazmaya devam eder. Tarayıcıda yazma kökte kapalı kalır (çok adımlı iş, alt görevde).
**Gerekçe.** Kısıtın amacı sıraydı ("araştırmadan önce yazma"yı yapı gereği zorlaştırmak), güvenlik değil. Ölçüm
(2026-12-02, `hisar-qwen3.8-27b`): model tek kayıt için alt görev açmadı, metinle öneri yazdı (`orchestrator`
`yazma-yeni` 0/2; `engine` 28/28). Sıra `system.md` "önce ara" kuralı ve onay kartıyla korunur.
**Reddedilen.** Tarayıcı yazmasını da köke açmak (TL K1: çok adımlı, ortak oturumlu iş; alt görevde kalır);
LangChain `HumanInTheLoopMiddleware` ile ikinci onay yolu (`WriteGate`'in kurum kuralı, dört göz ve görev kademesi
onda yok; iki onay yolu ayrışır); yazma niyetinde `sub_task`'ı gizleyen ara katman (kalıpla niyet okuma);
`system.md`'ye orkestratör paragrafı (her asistana girer); katalog şablonunun talimatını değiştirmek (kurumdaki
kopyalar eski kalır, öncelik cümlesi ikisini de kapsar).
**Geri dönüş koşulu.** Orchestrator yolunda okumadan yazma ya da mükerrer kayıt örüntüsü engine yolundan fazla
çıkarsa yeniden değerlendirilir.

## ADR-084 — Kullanıcı ve asistan belleği: Store anlamsal dizini (AM5, 2026-11-01)

**Bağlam.** `docs/planlar/AM.md` §1.5, `docs/planlar/AM5.md`. Uzun süreli bellek yalnızca görev belleğinde; kullanıcı
tercihi ve asistana özgü bilgi sohbetler arasında kayboluyor.

**Karar.** LangGraph `AsyncPostgresStore` anlamsal diziniyle (§6.1 "uzun süreli bellek → Store"); şema göçle, `setup()`
çağrılmaz; gömme `embedding` rolü, müşteri anahtarı. Yazma araçla ve görünür; asistan belleği onay kartıyla, yalnızca
asistanı düzenleyebilen onaylar. Okuma koşu başında, sınırlı, "veri" etiketiyle. Varsayılan kapalı; kısıtlar kurum başına.

**Reddedilen.** LangMem (arka planda çıkarım): kullanıcı neyin kaydedildiğini görmez, §8'e yeni bağımlılık, ek model
çağrısı. Yalnızca araçla okuma: model çağırmayı unutabilir. Doğrudan yazılan ortak bellek: kalıcı talimat enjeksiyonu.

**Kanıt.** RLS testi; `make eval-patterns` bellek senaryoları sunucuda güçlü modelle (TL).

**Ek (GY, 2026-12-18, TL: "Uygundur").** Genel sohbette kullanıcı belleği. "Varsayılan kapalı" kuralı kişi
düzeyinde korunur:
- Kurumun genel sohbet bellek anahtarı (ADR-037 GY eki) yalnızca izin verir.
- Kullanıcı kendi bellek ayarında "genel sohbette hatırla"yı açmadıkça genel asistan not okumaz ve yazmaz. Bu tercih,
  var olan kişisel ayar kaydında ayrı bir alandır (`general_chat`, yoksa kapalı). Genel "kapalı" tercihi her şeyi
  kapatır.
- Notlar genel asistanın ad alanındadır. Yazma kuralı aynen: araçla ve görünür; koşuda güvenilmeyen içerik görüldüyse
  onay kartıyla.
- Öteki asistanlarda davranış değişmez.
- Reddedilen: kurumun genel sohbet bellek anahtarının varsayılan kapalı olması. Bu durumda karar kişiden alınır,
  oysa ürün kararı "kişisel bellek kullanıcının tercihi"dir. Kişi düzeyinde varsayılan kapalı aynı korumayı verir.

## ADR-085 — Asistan işlemine dört göz: kurum kuralı "İkinci kişi onaylar" (KK-B, 2026-11-03)

**Sorun.** Onaylı yazmada (ADR-040) işlemi isteyen kişi kendisi onaylıyordu. Düzenlemeye tabi kurum, belirli işlemlerde
(üretim projesi, en yüksek öncelik, silme) ikinci bir kişinin onayını ister; bu sabit bir anahtar değil, işleme göre
değişen bir kural olmalı.

**Karar.**
1. **Kural sonucu, ayrı ayar değil:** kurum kurallarına (ADR-049) `second` sonucu. Koşul (alan değeri), asistan ve
   kanal kapsamı, sıra, etkin / kapalı ve kural değişikliğinin dört gözü (`four_eyes_rules`) olduğu gibi geçerli;
   onaylayıcılar kuralda seçilebilir (kurumun owner/admin'leri; boşsa isteyen dışındaki herhangi biri). Kaydetmek için
   kurumda en az iki yönetici.
2. **Kanal:** ikinci kişiye yalnızca portal sohbetinde ve görevde sorulur. Önizleme / değerlendirmede `approve` (kuru);
   API ve gömmede `deny` — ikinci kişiye sorulamayan kanalda işlem yapılmaz (API `auto` kipi dört gözü atlatamaz).
3. **Mevcut mekanizmalar:** öneri ve kart ADR-040/044 (yeni onay kodu yok); ikinci onay ADR-052'nin değişiklik isteği
   (`agent_action`; e-posta, Onay istekleri, ret gerekçesi, geri çekme, süre). Onay işlemi yürütmez, `second_by` yazar;
   yürütme yine agent-service'in kararında ve kararın kendisi ikinci onayı denetler (veritabanında da isteyen ≠
   onaylayan).
4. **Onaylanan, çalışandır:** dört gözlü işlem düzenlenemez; istek argümanların parmak izini taşır, onay anında işlem
   bekliyor ve aynı değilse istek geçersiz.
5. **Görev:** ikinci onay gelince koşu sahibinin yeni görev anahtarıyla kendiliğinden sürer (OT O2 onay ucu).

**Reddedilen:** kurum geneli tek "dört göz yazma" bayrağı (işleme göre değişmez, her yazmayı yavaşlatır); onaylayanın
argümanı düzenlemesi (onaylanan ile isteyenin gördüğü ayrışır); API'de ikinci onay (anahtarın arkasında kişi yok).

## ADR-086 — Görev yalnızca tetikler; ajan çalıştırıcısı tek kurulum (2026-11-04)

**Sorun.** Sohbette çalışan asistan görevden çalıştırılınca model çağrılmadan `context_too_long` ile düştü. Sebep:
`AgentRunner` iki yerde kuruluyordu — istek tarafı (`get_agent_runner`) ve runs-worker (`build_runner`) — ve
ayrışmıştı: arka planda modelin bağlam boyu verilmiyordu (16384 varsayılanı), sohbette bellek deposu, üye denetimi ve
otonomi bağlı değildi. Ayrıca görev kanalı asistanın davranışını değiştiriyordu (kod çalıştırma görevde kapalı, ADR-073;
plan onayı ve alt görevde görev dalı). TL ilkesi: görev asistanı tetikler; asistan kuralları, skill, sandbox görevin
üzerinde olmaz; modüler monolit ile mimari kararlar arasında boşluk olmaz.

**Karar.**
1. **Tek kurulum:** `build_runner(state, ...)`; istek tarafı yalnızca FastAPI bağımlılıklarını geçer. `model_context`
   zorunlu (sessiz varsayılan yok). Test iki yolun aynı bağımlılıklarla kurulduğunu denetler.
2. **Görevin kapsamı:** kim adına, ne zaman, koşunun durumu / bütçesi / bildirimi, yazmanın onay kipi (kademe 0–4; API
   anahtarındaki `api_write`'ın görevdeki karşılığı, TL 2026-11-04). Asistanın yetenekleri (kod, tarayıcı, plan, alt
   görev), kuralları ve skill'leri görevde sohbettekiyle aynı; kurum kuralları ve dört göz asistandan aynen geçer.
3. **Kod çalıştırma görevde açık** (kanal listesi kalktı); güvenlik gerekçeli kanal sınırı (gömülü pencerede tarayıcı
   yok) kalır. Plan onayı / alt görevdeki görev dalı kalktı (görev koşusu zaten arka plan koşusu, checkpointer'lı).
4. **Görev belleği asistanın belleğinde** (AM5'e üçüncü kapsam): görev koşusunda, asistanın "Asistan belleği" ayarı
   açıksa o görevin notları (`remember` / `recall`; araç adları ve ad alanı `("task", <görev>)` aynı — veri taşıma yok,
   mevcut notlar yerinde). Ayrı `task_memory` anahtarı sihirbazdan kalktı; eski tanımlarda okunur (parmak izi değişmez,
   sihirbazda "Asistan belleği" açık görünür, kapatılınca ikisi de kapanır). Kurum belleği kapatırsa (`memory_enabled`)
   görev notları da kapanır. Kullanıcı ve asistan kapsamı görevde açılmaz: AM5 güvenlik kararı (yazma kişi önünde).

**Reddedilen:** runs-worker'a ayrı bağlam boyu ayarı (iki kurulum yaşamaya devam eder, bir sonraki bağımlılıkta yine
ayrışır); görevde ayrı yetenek seti (aynı asistan iki kanalda farklı davranır).

## ADR-087 — Kurum kapısında sıra; kapasite planı (2026-11-04)

**Sorun.** Kurumun eşzamanlı asistan kapısı (`agent_concurrency` 3) dolunca istek beklemeden `agent_busy` ile
reddediliyordu; alt görev ve alt asistanlar da kapıdan yer aldığı için tek bir orkestratör koşusu kurumun bütün
yerlerini tutup başkalarının sohbetini düşürüyordu; kapısı dolu görev koşusu hata sayılıp hata serisine giriyordu.
Hedef (TL): tek H200 (~40 eşzamanlı kullanıcı), demo sonrası en çok iki kurum, kurum başına 10 kullanıcı rahat.

**Karar.**
1. **Sıra:** kapı doluysa ilk gelen ilk girer. Redis'te kira kümesinin yanında bekleyen kümesi (skor = sıraya giriş)
   ve yaşam sinyali (skor = son yoklama); giriş tek Lua betiğinde (kişinin sıradaki yeri boş yer sayısından
   küçükse). Bekleyen saniyede bir yoklar; sinyali `BEAT_S`'den eski bekleyen (istemci koptu) sıradan düşer.
   Süreç içi kapı aynı davranış. Redis ACL'ine `zrangebyscore`, `zrank`, `zrem`.
2. **Kanal:** sohbet / API `agent_queue_wait_s` (60), arka plan ve görev `agent_queue_wait_background_s` (600) bekler,
   sonra `agent_busy`. Akışta `queued` olayı (sıradaki yer) portal sohbeti, Playground ve gömülü pencereye kadar
   taşınır; akışta kapıya akışın içinde girilir (akış hiç başlamazsa yer tutulmaz, eski süreyle bırakma kalktı).
3. **Alt görev / alt asistan kapıdan yer almaz:** kökün payından, koşu başına `delegate_parallel_max` (3). GPU'da en
   çok `agent_concurrency` × (1 + 3) akış.
4. **Önerilen değerler:** `agent_concurrency` 10, `team_tpm` 2 000 000, `team_rpm` 2000, `task_tpm` 300 000,
   `background_runs_per_tenant` 20, `sandbox_concurrency` 4; süreç ayarı `RUNS_WORKER_CONCURRENCY` 10,
   `CHECKPOINT_POOL_MAX` 5; Postgres `max_connections` 200. Ölçümle (sunucu) operatör konsolundan ayarlanır.

**Reddedilen:** sohbeti DBOS kuyruğuna almak (akış ve canlı cevap kopar; kuyruk arka plan içindir); kapıyı tamamen
kaldırmak (tek GPU'yu bir kurum doldurur); alt görevler için ayrı kurum kapısı (kök koşu bitmeden alt görev yer
bulamazsa koşu kilitlenir).

**Ek (2026-11-04, kokpit).** Operatör kokpiti kurumların kapı yükünü okur: harness sözleşmesinde `GateLoad` ve
`GateProbe` (salt okuma), uygulaması `RedisGateProbe` (süresi dolmamış kira ve sinyali taze bekleyen, `ZCOUNT`);
ops-api `GET /ops/capacity` (operatör). Redis'te `ops` kullanıcısına `%R~gate:*` ve `zcount` (yazma yok).

**Ek (CAK, 2026-12-29; plan `docs/planlar/CAK.md` sürüm 3.1).** Madde 4'teki iki değer değişti: `agent_concurrency` 10 → 30, `sandbox_concurrency` 4 → 36 (30 kök koşu ile alt asistan ve tarayıcı payı). Bu, "tek seferde en çok iki kat" kuralının (docs/11 › Gevşetme süreci) TL onaylı, tek seferlik istisnasıdır; dayanak 30 eşzamanlı kod işinin yerel küme ölçümüdür, sunucu yük denemesiyle kesinleşir. Aynı kapı kod çalıştırma için ayrı anahtarlarla da kullanılır: `sandbox_active_per_tenant` 8, platformda `sandbox_active_total` 10, `sandbox_queue_wait_s` 120. `team_tpm` değişmedi: 30 ağır koşu bu sınırı aşabilir, artırmak ayrı karardır.

---

## ADR-088 — Ses hizmetleri: Whisper + VoxCPM2, voice modülü ve voice-service (SES, 2026-11-07)

> **Değişti → ADR-089 ek 4** (S4b'deki "akmaz" kararı değişti).

**Bağlam.** STT / TTS hizmet olarak, ses stüdyosu, klonlama, ses ajanı ve santral istendi (TL, 2026-11-06 / 07);
veri binadan çıkmamalı. 0. aşama ölçümü (docs/planlar/SES.md): VoxCPM2 TTFA p95 4 eşzamanlıda 338 ms, RTF 0,19;
Whisper turbo WER 48 kHz 0,141 / 8 kHz 0,149 (rakam ↔ yazı ve tek uydurma hariç 0,076 / 0,083).

**Karar.**
1. **Modeller kendi GPU'muzda, roller `stt` / `tts`** (`models.toml`, zorunlu değil — yerelde tanımsız, uçlar kapalı).
   STT Whisper large-v3-turbo (vLLM, MIT), TTS VoxCPM2 (vLLM-Omni, Apache-2.0; `voxcpm` paketi bağımlılıksız
   eklenir — modelin kendi kodu, yama değil). Model türleri `transcription` / `speech`.
2. **Model geçidi LiteLLM** (§16 "ASR / TTS model geçidinden"): ses çağrıları kurum anahtarıyla LiteLLM'in ses
   uçlarından; bütçe, harcama (STT saniye, TTS karakter) ve model izni LiteLLM'in mekanizması.
3. **Yeni modül `voice` ve süreç `voice-service`:** OpenAI uyumlu `/v1/audio/transcriptions`, `/v1/audio/speech`,
   `/v1/audio/voices`. Müşteri LiteLLM'e doğrudan değil voice-service'e gelir: sözlük, Türkçe metin düzeltme, ses
   izni, rıza, filigran ve denetim API'de ve ajanlarda aynı yoldan (S2–S4).
4. **Modelden bağımsızlık:** kod rolü bilir; modele özgü farklar `SpeechEngine` bağdaştırıcısında, `models.toml`
   `family` alanıyla seçilir (`whisper`, `voxcpm`). Model değişimi = katalog + gerekirse bağdaştırıcı.
5. **Sesler:** vLLM-Omni'nin kendi ses kayıt defteri (yükle / listele / sil, diskte kalıcı); istekte yalnızca ses
   adı. S1'de hazır ses modelin `default` sesi; kurum sesleri ve rızası S4.

**Bilinen sınır (TL, 2026-11-07: "s6 geldiğinde akışlı ve akışsız sürece karar verelim").** LiteLLM v1.103.4 ses
yolu `stream` parametresini iletmez, sesi tamamlanınca gönderir: TTS akışsız (ilk ses = cümlenin üretim süresi,
kısa cümlede ~0,25–0,4 sn). API ve toplu işte yeterli; ses ajanı (S6) için akışlı yol (LiteLLM pass-through ya da
yeni sürüm) ölçülerek TL'ye seçenek olarak gelir.

**Reddedilenler.** Bulut STT / TTS (veri çıkar) · XTTS-v2, Fish Speech, MMS-TTS (ticari olmayan lisans) · ses
isteklerini LiteLLM'i atlayıp doğrudan vLLM-Omni'ye göndermek (bütçe, harcama, hız sınırı geçit dışında kalır,
§16'ya aykırı; TL 2026-11-07) · Whisper large-v3 (TL: turbo ile devam, gerekirse sonra) · kendi akış döngümüz (S6'da
Pipecat).

**Geri dönüş koşulu.** Türkçe kalite (dinleme < 4/5 ya da gerçek kayıtta WER > eşik) → katalogda model değişir
(Chatterbox / large-v3), kod değişmez. Telefon trafiği GPU'yu doldurursa ikinci GPU.

**Ek (2026-11-07, S2): Türkçe metin düzeltme kendi kodumuz** (TL: "kendi kodumuzu yaz … İlerde ek bir şey gerekirse
kendimiz güncelleriz"). Seslendirmeden önce sayı, tutar, tarih, saat, yüzde, kısaltma ve IP okunuşa çevrilir
(`modules/voice/domain`). §6'ya bilinçli istisna; adaylar denendi / incelendi:
- `num2words` 0.5.14 (LGPL): Türkçe çıktı bitişik ("binikiyüzellidört", "onbeş"), ayırma seçeneği yok (kaynakta
  bakıldı), tutarda para birimi yok; çıktıyı bölmek yama olurdu.
- `damga` 1.0.5 (Apache-2.0, WFST): ilk sürümü 2026-10-17 — olgunluk yok.
- `turkificate` 0.2.0 (MIT): proje adresi doldurulmamış, kaynağı belirsiz.
Türkçe sayı okuma kısa ve düzenli; tarih, saat, tutar ve kısaltma kuralları her durumda bizim yazacağımız kurallardı.
Geri dönüş: olgun, bakımlı bir Türkçe metin düzeltme kütüphanesi çıkarsa (bizim test setimizi geçerek) yerine konur;
çağıran kod `normalize()` sözleşmesini bilir.

**Ek (2026-11-07): TTS harcaması.** LiteLLM v1.103.4'te (v1.106.3 ve v1.108.2'de de aynı; kaynakta bakıldı) TTS
maliyet hesabı dağıtımın kendi fiyatını (`input_cost_per_character`, dağıtım kimliğiyle kayıtlı) okumaz, genel fiyat
tablosuna bakar → TTS harcaması 0 yazılır; STT doğru. Yükseltme çözmüyor. TL kararı: şimdilik böyle, S8'de (kullanım
ve maliyet) bakılır; seçenekler genel fiyat tablosuna LiteLLM'in kendi mekanizmasıyla yazmak ya da hata ayıklama
loguyla dolaylı yolu doğrulamak. Maliyet hesabı model süresini etkilemez.


**Ek (2026-11-08, S4): kurum sesleri ve klonlama yolu** (TL: "A ile devam auidoSeal'ı onaylıyorum", ardından
"onaylıyorum karışık yol ile devam et"). Kayıt örneğinin istekte gönderilmesi (`ref_audio`) LiteLLM'den geçmiyor:
v1.103.4 ve ana dalda `speech()` modele yalnızca `response_format`, `speed`, `instructions` iletir (kaynakta
bakıldı); yükseltme çözmez, yama yasak. Karar (karışık yol):
- Kayıt örneğinin asıl kopyası kurumun nesne deposunda (`voice` kovası); rıza ve dört göz onayından sonra örnek
  vLLM-Omni'nin ses kayıt defterine anlamsız adla (`v-<rastgele>`) yüklenir (`POST /v1/audio/voices`; v0.26.0,
  diskte kalıcı, açılışta geri yüklenir). Bu yönetim çağrısı modele doğrudan gider (seslendirme değil, harcama yok);
  inference'ın `SpeakerRegistry` portu, adres `models.toml`'dan.
- Seslendirme bugünkü gibi LiteLLM'den, `voice="v-…"` ile: bütçe, harcama, anahtar izni değişmez (yukarıdaki
  "doğrudan vLLM-Omni" reddi seslendirme için geçerli kalır).
- Geri çekme anında: voice-service sesin durumunu her istekte veritabanından okur, onaylı değilse modele gitmez;
  model kayıt defterinden de silinir. GPU diski silinirse örnek ilk kullanımda depodan yeniden yüklenir.
- Sınır: vLLM-Omni'de bütün kurumlar için toplam 1000 ses (`SPEAKER_MAX_UPLOADED`); kurum başına sınır
  (`voice_profiles_per_tenant`) bunun altında.
Reddedilenler: istekte örnek (`ref_audio`; LiteLLM iletmiyor) · klon seslendirmesini LiteLLM'siz doğrudan modele
göndermek (harcama ve bütçe geçit dışında kalır) · LiteLLM'e yama · GPU'da betikle hazırlanan ses dosyası
(`custom_voice_dir`; yalnızca model açılışında okunur, her yeni ses yeniden başlatma ister).
Filigran (S4b): AudioSeal (MIT, kod + ağırlık), `Watermarker` portu arkasında ayrı CPU konteyneri — TL onayı aynı
gün; ayrıntı S4b'de kendi ekinde.

**Ek (2026-11-09, S4b): filigran — AudioSeal, ayrı CPU konteyneri** (TL: "onaylıyorum başla"). Her seslendirmeye
(hazır ses ve klon; API, stüdyo, önizleme) duyulmayan iz gömülür; iz 16 bitlik kurum kodudur (kurum kimliğinin
SHA-256'sının ilk iki baytı — 65 536 değer: başka kurumla çakışma olasılığı düşük ama sıfır değil, ekranda "kurumunuzun
koduyla eşleşiyor" denir, kanıt değil iz).
- **Bileşen:** AudioSeal 0.2.0 (Meta, MIT — kod ve ağırlık; 0.2.1 iki haftadan yeni olduğu için alınmadı), torch
  2.14.1 CPU. `infra/watermark` imajı: paketler `uv.lock`'tan (yalnızca linux), ağırlıklar Hugging Face
  `facebook/audioseal` commit 3c19eba'dan SHA-256 doğrulamasıyla; çalışırken ağ yok. `NO_TORCH_COMPILE=1`
  kütüphanenin kendi anahtarı (CPU imajında derleyici yok). 0.2.0'da `detect_watermark` yanlışlıkla bağlam
  yöneticisi olarak işaretli; dedektörün kendi `forward`'ı kullanılır (yama değil, genel API).
- **Örnekleme hızı:** AudioSeal 16 kHz'te eğitildi ve 0.2'den beri içeride yeniden örneklemiyor: iz 16 kHz'e
  indirilmiş seste üretilir, özgün hıza (VoxCPM2 48 kHz) çıkarılıp eklenir; okumada ses 16 kHz'e indirilir (scipy
  `resample_poly`).
- **Akış:** voice-service modelden WAV ister, izi gömer, istenen biçime (wav, flac, mp3, opus, pcm) servis kodlar
  (soundfile / libsndfile 1.2.2). Seslendirme artık parça parça akmaz, tamamı hazır olunca döner; gecikme sunucuda
  ölçülür, S6 (ses ajanı) akış kararına girdi olur.
- **Kapalı kapı:** filigran servisi yoksa ya da hata verirse ses verilmez (`watermark_unavailable`, 503).
- **Yerel ölçüm (Apple M, 2 iş parçacığı, 7 sn Türkçe ses):** gömme ve kodlama yaklaşık 1,5 sn; iz okundu: wav,
  flac, mp3, opus, 8 kHz telefon, mp3 → 8 kHz, AAC 32 kbps (olasılık 0,84), 3 sn kırpma (0,98, kod doğru); 1 sn
  kırpmada iz var ama kod hatalı → kod en az 2 sn seste okunur. İzsiz ses 0,00–0,04.
Reddedilenler: imzalı üst veri / C2PA (dosya dönüştürülünce kaybolur; ses telefon hattında ve kayıtta yeniden
kodlanır) · izi GPU'da vLLM-Omni içinde gömmek (model sunucusuna yama). Seçim TL'nin S4 onayıyla (AudioSeal).

**Ek (2026-11-09, S5): toplu transkripsiyon ve analiz** (TL: "onaylıyorum devam et"; bağlı kaynak ve konuşmacı ayrımı
yok, saklama 90 gün). Kurum çok sayıda kaydı yükler (portal ya da `/v1/audio/batches`); her kayıt yazıya dökülür
(kurum sözlüğü ipucu olarak) ve `strong` rolüyle analiz edilir: özet, duygu, konular, kurumun soruları.
- **Kuyruk:** DBOS (yığında; H17). Yeni süreç `voice-worker` (voice modülü, `apps/voice_service/worker.py`; aynı
  imaj), kuyruk `voice-batch` kurum başına bölümlü, global eşzamanlılık `voice_batch_concurrency` (GPU sohbetle
  paylaşılır). Gece penceresi: iş `night` işaretliyse pencere başına ertelenir (saatler `limits.toml`, İstanbul saati).
- **Anahtar (ADR-009, ADR-048 deseni):** çağrılar kurumun anahtarıyla. API'de müşterinin anahtarı, portalda kişinin
  adına basılan toplu iş anahtarı (`CallKeys.batch_key`, en çok 24 saat, önbelleksiz) satırda şifreli (SecretBox,
  `VOICE_BATCH_KEY_SECRET`, bağlam = iş kimliği); işçi açar ve LiteLLM'den yeniden doğrular — iptal edilmiş anahtar ya
  da durdurulmuş kurumda iş başlamaz. DBOS'ta yalnızca kimlikler (§2).
- **Analiz:** inference'ın yeni `ChatGateway` portu (LiteLLM `/v1/chat/completions`, `response_format: json_schema`,
  sıcaklık 0) — ajan döngüsü değil, tek yapılandırılmış çağrı; harness'ın ajan çağrıları değişmez.
- **Veri:** ses ve transkript kurumun `voice` kovasında (`<kurum>/batches/<iş>/…`); analiz (özet, duygu, konular,
  cevaplar) satırda (RLS, hisar_ro kapalı). Saklama `voice_batch_retention_days` (90); süre dolunca ses, transkript ve
  satır silinir.
Reddedilenler: işlemeyi portal-api'nin DBOS'unda yapmak (ağır iş web sürecinde; kullanıcı istekleri yavaşlar) ·
kişinin 1 saatlik portal anahtarını saklamak (gece penceresine yetmez) · analizi harness ajanıyla yapmak (araç ve
döngü gerekmiyor; tek şemalı çağrı) · bağlı kaynak (santral klasörü, SFTP) ve konuşmacı ayrımı (S7'de).

**Ek (2026-11-15): merkezi telaffuz sözlüğü** (TL: "önce merkezi sözlüğü yap … bu sözlüğü her kuruma kopyalamamak
lazım. Görmelerine de gerek yok"; plan onayı "uygundur başla."). Her kurum aynı kısaltma ve kelime için ayrı düzeltme
girmesin: bütün kurumlarda geçerli okunuşlar. İlk sürüm `catalog/voices/lexicon/*.yaml` dosyalarındaydı; aynı gün TL
"operatör konsoluna da ekle" dedi: kayıtlar `voice_central_lexicon` tablosunda (göç 0094; 308 kayıt göçle taşındı,
dosyalar kaldırıldı), operatör konsolunda Ses › Merkezi sözlük (alan: kısaltma, kurum, finans, hukuk, birim,
teknoloji, kelime). Yazan `hisar_ops` (ops-api; platform-operator ya da catalog-editor), her yazma işlem kaydına;
seslendirme uygulama rolüyle okur, 60 sn önbellek — değişiklik dağıtım beklemeden en geç bir dakikada geçerli.
- **Öncelik:** kurum sözlüğü > merkezi sözlük > genel kurallar. Kurumun aynı yazılıştaki kaydı (harf duyarlılığından
  bağımsız) merkezi kaydı ezer. Kuruma kopyalanmaz, kurum görmez, kurumun kayıt sınırına sayılmaz; okunuş
  önizlemesinde merkezi düzeltme "kural" olarak işaretlenir.
- **Kayıt:** varsayılan harf duyarlı ("BES" kaydı "bes" kelimesine dokunmaz). Kök kaydı (`stem`) çekimli biçimi de
  yakalar ("rica" → "ricası"). Noktalı kısaltma cümle sonundaysa nokta okunuşta kalır. Harf harf okunuş
  büyük harf ve boşlukla ("E F T", "K V K K'ye"; genel kural da aynı): TL Ses Stüdyosu'nda dinledi — "e fe te" ve
  bitişik "efete" kötü, büyük harfli biçim düzgün; "c" sesi "dj" ile ("rica" → "ridja"). Yeni okunuş önce kurum
  sözlüğünde dinlenir, sonra merkeze taşınır; Ses › Sözlük ekranında ipucu olarak yazılı. Para birimleri tutar kuralının.
- **Yalnızca seslendirme.** Whisper ipucu kısa (~224 token); kurumun kendi kelimelerine kalır.
- **Doğrulama:** yazılış kurum kaydıyla aynı kural; aynı yazılış (harf duyarsız) bir kez, yalnızca ikisi de harf
  duyarlıysa harfleri farklı iki kayıt ("Sn." · "sn."; `central_term_exists`); en çok 3000 kayıt (3000 kayıtta
  400 karakterlik metin ~4 ms).
- **Konsolda "Dinle" yok:** operatörün kurum bağlamı yok; seslendirme kurum anahtarı, filigran ve seslendirme kaydı
  ister. Okunuş önce bir kurumun sözlüğünde dinlenir (ekranda ipucu).
Reddedilenler: dosyada tutmak (ilk sürüm; operatör dağıtım bekliyordu) · merkezi kayıtları kurum tablosuna kopyalamak (her kurumda aynı satır, güncelleme yayılmaz) ·
merkezi listeyi kuruma göstermek (TL: gerek yok).
## ADR-089 — Ses ajanı: Pipecat oturumu, harness beyin, DPDFNet gürültü bastırma (SES S6, 2026-11-09)

**Durum:** kabul (TL: "hepsini onaylıyorum başla").

**Bağlam.** Asistanla gerçek zamanlı sesli konuşma (S6 tarayıcı, S7 telefon). Zor olan modeller değil, aralarındaki
zamanlama: ses taşıma, kullanıcının sözünü bitirdiğini anlama, araya girince konuşmayı kesme, STT → LLM → TTS akışı,
ölçüm. Bunları kendimiz yazmak §6'ya aykırı.

**Karar.**
- **Ses oturumu: Pipecat 1.14.0** (BSD-2, Python kütüphanesi; 1.15.0 iki haftadan yeni). Ayrı sunucu yok: yeni süreç
  `voice-agent` (voice modülü) içinde çalışır. Konuşma algılama Silero VAD (MIT, ONNX; Pipecat'in çekirdek bağımlılığı,
  torch yok); söz sırası ve araya girme Pipecat'in tur stratejileri (araya girme varsayılan açık, asistan ayarıyla
  kapatılır).
- **Beyin harness olarak kalır.** Pipecat'in model döngüsü kullanılmaz; LLM adımı harness'ı (agent-service) kişinin kısa
  ömürlü portal anahtarıyla akışlı çağıran bir işlemcidir — kural, onay, denetim, bütçe değişmez. Ses kanalında yazma
  araçları kapalı; istemde "kısa, konuşma dilinde, madde işaretsiz" kuralı.
- **STT / TTS mevcut voice yolundan:** Pipecat'in parçalı STT tabanı (`SegmentedSTTService`) içinde `Speech.transcribe`
  (Whisper + kurum sözlüğü), TTS tabanı (`TTSService`, cümle birleştirme) içinde `Speech.synthesize` (filigran ve kayıt
  aynen). TTS akmadığından ilk ses ilk cümleyle başlar.
- **Taşıma: WebSocket** (Pipecat FastAPI WebSocket taşıyıcısı + protobuf; tarayıcıda `@pipecat-ai/client-js` +
  `@pipecat-ai/websocket-transport`, BSD-2). Traefik'ten geçer, ek port yok. Pipecat belgeleri tarayıcı üretimi için
  WebRTC'yi önerir; kötü ağ ölçülürse geçiş yolu kendi sunucumuzda SmallWebRTC (LiveKit gibi ayrı medya sunucusu yerine).
- **Gürültü bastırma: DPDFNet** (Ceva, Apache-2.0; DeepFilterNet2 + çift yollu RNN, nedensel, 8 / 16 / 48 kHz) —
  çalışma zamanı **sherpa-onnx 2.0.0** (Apache-2.0, ONNX, CPU, torch yok). Pipecat'in ses filtresi arayüzüne
  (`BaseAudioFilter`) küçük bağdaştırıcı; varsayılan kapalı, ayarla açılır. Tarayıcıda yankı engelleme her zaman açık;
  sunucu filtresi açıkken tarayıcının gürültü bastırması kapatılır (çift bastırma yok). Varsayılan ölçümle (Whisper hata
  oranı + gecikme) belirlenir; telefonda (S7) 8 kHz modeli. Model dosyası sabit sürüm + SHA-256.
- **Oturum güvenliği:** portal tek kullanımlık, 60 sn'lik bilet verir (Redis); WebSocket bu biletle `voice-agent`'a
  bağlanır. Kısıtlar `voice_calls_concurrent_per_tenant`, `voice_call_max_minutes` (Pipecat'te belgeli üst süre yok —
  kendi zamanlayıcımız `EndFrame`), platform geneli eşzamanlılık (`Lease`).
- **Kayıt:** `voice_calls` yalnızca üst veri (asistan, kişi, süre, tur, STT / LLM / TTS gecikmeleri, bitiş nedeni);
  konuşma metni ve ses tutulmaz.

**Reddedilenler.** LiveKit (ayrı medya sunucusu + Redis + TURN + SIP servisi; birebir görüşmede işletim yükü fazla;
ölçek ya da WebRTC kalitesi gerekirse yeniden değerlendirilir) · Pipecat'in kendi LLM döngüsü (harness'ın kural / onay /
denetim katmanı atlanırdı) · DeepFilterNet (son sürüm 2023, bakım durgun) · RNNoise (kalite düşük) · Asterisk (S7;
Pipecat için Asterisk WebSocket kanalı topluluk paketi `pipecat-asterisk` var, S7'de değerlendirilir).

**Sonuç.** Yeni süreç `voice-agent`, yeni tablo `voice_calls`, backend'e pipecat-ai + sherpa-onnx, ön yüze iki npm
paketi. Gecikme bütçesi: kullanıcı susunca ilk ses < 1,5 sn (VAD bitişi ~0,2 sn + STT + LLM ilk cümle + TTS + filigran);
filigran CPU'da bütçeyi aşarsa GPU'ya taşınır (`Watermarker` portu değişmez).

**Ek (2026-11-09, adım 3; TL: "Evet 2. seçenek yani ayrı bir servis ile devam et").** Pipecat `protobuf<7` istiyor,
backend'deki `k8s-agent-sandbox` `protobuf>=7.36`; aynı ortama sığmıyor. Karar: `voice-agent` **ayrı ince servis**
(`infra/voice-agent`, kendi `pyproject.toml` + `uv.lock`, imaj `hisar-voice-agent`); pipecat-ai ve sherpa-onnx
backend'e girmez. Servis iş kuralı taşımaz, modül değil medya geçididir:
- STT / TTS voice-service'in genel ses uçlarından (`/v1/audio/transcriptions`, `/v1/audio/speech` pcm), cevap
  agent-service'ten (`/v1/chat/completions` akışlı, `metadata.hisar_channel = voice`) — hepsi görüşmenin anahtarıyla
  HTTP; sözlük, filigran, sentez kaydı, bütçe, kanal kuralları yerinde kalır.
- Bilet: portal-api `POST /api/voice/agent/sessions` kişinin asistana erişimini denetler, ses kanalı ve yayın
  şartını arar, taze kısa ömürlü portal anahtarı basar (`CallKeys.fresh_key`, önbelleksiz) ve bileti Redis'e yazar
  (`vt:<bilet>`, 60 sn); voice-agent GETDEL ile bir kez okur. Anahtar tarayıcıya gitmez.
- Kurum sınırı Redis sayacı (`vc:<kurum>`, süre + 2 dk yaşar), süreç sınırı semafor (`VOICE_AGENT_MAX_SESSIONS`, 8)
  — `Lease` yerine: tek süreç, sayaç kendiliğinden temizlenir. WebSocket kapanış kodları 4401 (bilet geçersiz),
  4429 (kurum sınırı), 4503 (süreç dolu).
- Kayıt voice-service iç ucuna (`POST /internal/voice/calls`, Traefik'ten açılmaz); göç 0091 `voice_calls`.
- ONNX Runtime'ın Microsoft 1DS telemetrisi kapalı (`ORT_DISABLE_TELEMETRY=1` + `disable_telemetry_events()`; §7.11).
Redis'te yeni ACL kullanıcısı `voiceagent` (yalnızca `vt:*` GETDEL, `vc:*` sayaç).

**Ek 2 (2026-11-09, adım 4; TL: "client-js + kendi taşıyıcımız").** `@pipecat-ai/websocket-transport` 1.8.1 mikrofonu
varsayılan olarak Daily SDK'sıyla (`@daily-co/daily-js`) açıyor: SDK çalışma kodunu Daily'nin CDN'inden
(`c.daily.co/call-machine/…`) yükler, içinde Sentry var — veri binadan çıkmaz ilkesine aykırı. Paketin Daily'siz ses
yöneticisi (`WavMediaManager`) AudioWorklet'i `blob:` adresinden yüklüyor; CSP `script-src 'self'` gevşetilmeden
çalışmaz. Karar: yalnızca **`@pipecat-ai/client-js` 1.15.0** (BSD-2; Daily bağımlılığı yok; RTVI 2.2.0 — sunucuyla
aynı) + kendi ince taşıyıcımız (`frontend/src/lib/voice-call`, `Transport` arayüzü): WebSocket, Pipecat protobuf
çerçeveleri **`@protobuf-ts/runtime` 2.11.1** (Apache-2.0) ile kod üretmeden (şema `frames.proto`; bayt uyumu testle),
mikrofon worklet'i portalın kökeninden (`/voice-call/mic-worklet.js`, 16 kHz 20 ms), asistan sesi Web Audio ile sıralı
çalma, araya girmede kuyruk boşaltma. `@pipecat-ai/websocket-transport` kullanılmaz. CSP değişmez.
Yerel doğrulamada düzeltilenler: redis-py `incr` / `decr` sunucuya INCRBY / DECRBY gönderir (ACL buna göre, testli);
uvicorn WebSocket satırı bileti (`?t=`) INFO'da yazıyordu → `--log-level warning`; Pipecat DEBUG'da konuşma metnini
yazıyordu → loguru süzgeci (kütüphaneler WARNING, `agent` INFO; testli); Pipecat servis ayarları açıkça verilir (eksik
alan her görüşmede ERROR yazıyordu); client-js `connect()` kendi çağırdığı `initDevices` hatasını yutuyor → mikrofon
izni bilet alınmadan önce açık `initDevices()` ile.


**Ek 3 (2026-11-10, S6b; TL: "sesi tutmayacağız, ama görüşme detaylarını yani textleri tutmamız lazım, bu bir denetim
izi, 30 gün retention koy şimdilik ama bunu operatör kanalına bir parametre olarak ekle").** S6'nın "görüşme metni
saklanmaz" kararı değişti: **her sesli görüşmenin metni saklanır** (denetim izi; asistan başına anahtar yok), ses
saklanmaz.
- Turlar göç 0092 `voice_call_turns` (sıra, rol `user` / `assistant`, metin, görüşme başından ms, araya girildi mi;
  RLS + FORCE, hisar_ro kapalı). voice-agent turları ve konuşma ölçülerini Pipecat'in kendi olay ve gözlemcileriyle
  toplar (`on_user_turn_stopped`, `on_assistant_turn_stopped`, `UserBotLatencyObserver`, `SpeakingObserver`); görüşme
  sonunda iç uca bir kez gönderir (geçici hatada yeniden dener). Metin loglanmaz.
- Saklama `voice_call_retention_days` (30): süre dolunca transkript ve analiz silinir, içeriksiz üst veri (süre, tur,
  hata, gecikme) eğilim için kalır. Operatör kuruma özel değeri ops konsolunun kurum kısıtı kanalından verir (gerekçe,
  denetim kaydı). Tavanlar `voice_call_turns_max`, `voice_call_transcript_chars`.
- Görüşme analizi (voice-worker, `voice-call` kuyruğu): S5'in deseni — `strong` rolü, ChatGateway, katı JSON şeması;
  özet, duygu, en çok 3 konu, çağrı nedeni ve asistanın **kalite kontrol listesi** (ses kanalı ayarı, en çok 10 madde;
  madde başına uydu / uymadı / geçersiz + kanıt cümlesi; puan = uyan / değerlendirilen). Anahtar: görüşmenin kendi
  çağrı anahtarı, kayıtta SecretBox ile satırda (S5 gibi), analizden sonra silinir; anahtar ömrü dolmuşsa analiz
  `failed`. Kurum kısıtı `voice_call_analysis` (1/0) kapatır. Kullanıcının konuşmadığı görüşme analiz edilmez.
- Erişim: Analitik › Sesli görüşmeler (yalnızca yönetici / sahip; Ses menüsünde değil). Transkripti açmak denetim
  kaydı yazar (`voice.call_viewed`). Sesli görünümün notu saklama süresini söyler.
Reddedilen: asistan başına isteğe bağlı saklama (denetim izinde boşluk bırakır) · ses kaydı (TL: tutulmaz) · kendi tur
izleyicimiz (Pipecat'in olayları var, §6).

**Ek 4 (2026-11-14; TL: "b uygun", "uygundur başla. Bu yaptığımız şeyi de mimaride mecburen seçilen bir yol olarak
yaz. Başka diğer yerlerde yine standartlara uyacağız.") — akışlı TTS, zorunlu mimari istisna.**
- **Sorun:** sesli görüşmede TTS cümlenin tamamını üretip, filigranlayıp, kaydedip tek parça veriyordu; "ilk ses"
  ortalaması 1,87 sn, en yavaş 7,6 sn. Sunucuda ölçüm (2026-11-14, ~9 sn'lik ses): vLLM-Omni akışsız 1,12 sn; **akışlı
  ilk parça 0,04 sn**; LiteLLM üzerinden akışlı istekte ilk bayt = toplam (1,12 sn): **LiteLLM `/audio/speech` sesi
  tamponluyor**; sesin tamamına filigran (CPU) 1,07 sn.
- **Neden istisna:** LiteLLM'in geçiş ucunda kimlik doğrulama (`auth: true`) Enterprise (ticari) özellik; ücretsiz
  sürümde LiteLLM yalnızca doğrulamasız röle olurdu ve akışı geçirdiği de belgeli değil. Hazır çözümün akışı
  geçirmediği ölçüldü; kendi aracı katmanımızı yazmak (yama) yerine model sunucusunun kendi akış ucu kullanılır.
- **Karar (yalnızca akışlı TTS):** voice-service akışlı seslendirmede **modele doğrudan** gider
  (`SpeechStreamer` portu, `OmniSpeechStream`: vLLM-Omni `POST /v1/audio/speech` `stream: true`, SSE
  `speech.audio.delta` → PCM; adres `models.toml`, kurum sesi kayıt defteriyle aynı yol ve güvenlik duvarı).
  Müşteri anahtarı yine LiteLLM'de doğrulanır (`/key/info`); anahtarın kendi bütçesi dolmuşsa akış açılmaz;
  harcama seslendirme kaydından (karakter, süre). **Başka her model çağrısı LiteLLM'den** (akışsız TTS, STT, sohbet,
  gömme, yargıç); bu tek istisnadır, yeni istisna ADR ve TL kararı ister.
- **Filigran parça başına:** parçalar ilk ~0,2 sn, sonra ~0,5 sn birleştirilir; her parça kurumun koduyla izlenir
  (filigran servisi ham PCM kabul eder, `input_rate`); doğrulama bütün kayıtta çalışır. Parça başına süre ilk sesi
  hedefin (400–500 ms) üstüne çıkarırsa canlı akış filigransız çalar, iz arka planda asenkron işlenir (TL'nin yedek
  kararı).
- **Ölçü:** TTS = her cevabın ilk seslendirmesinde ilk parçaya kadar (kullanıcının beklediği); sonraki cümleler
  ilk çalarken üretildiğinden beklemeye girmez, tamamı `tts.total_ms` (yük). Seslendirme kaydı akış bitince.
- **API:** `POST /v1/audio/speech {…, stream: true}` yalnızca `pcm`; akış kapalı kurulumda `streaming_unavailable`
  (409), voice-agent akışsız yola düşer. Fiyatlandırma birimi (TTS karakter, STT dakika, sesli görüşme dakika) S8.

**Ek 5 (2026-11-16; TL: "deneyimi tasarlamak lazım … araç belge arıyorsa, tool calling yapıyorsa mantıklı şeyler
gözükmeli. Prompt ile sadece akışı yönetiriz", "konuşmada sessizlik olursa bunu da yönetmek lazım"): bekleme deneyimi.**
Bekleme kırılımı (göç 0095, Pipecat `UserBotLatencyObserver`) gösterdi ki modellerle tipik bekleme ~2,5 sn (hedef
2,5 sn'ye çekildi), en uzunu araçlı turlar. Süreyi zorlamak yerine bekleme anı tasarlandı:
- **Bekleme ifadeleri kataloğu (studio, göç 0096):** tür başına yazı modu durum satırı ve sesli ara cümleler; türler
  araçlar (belge, bağlı sistem, hesaplama, kod, web, alt asistan, bellek, diğer) ve yalnızca ses (uzun bekleme,
  sessizlik, veda). Merkezi varsayılan operatör konsolunda, kurum kendi ifadesini girer (boş alan merkeziyi
  kullanır). Koda gömülmez.
- **Araç başladı olayı (harness):** adım katmanı her araç başlarken LangGraph akış yazıcısıyla `step_started` (tür,
  durum satırı, sıradaki cümle; araç adı yok). Yazı modunda durum satırı (sohbet, Playground, gömülü pencere), seste
  ara cümle.
- **Ses (voice-agent):** araç başlarken ara cümle; araç olayı gelmeden cevap `VOICE_AGENT_WAITING_AFTER_S` (3 sn)
  gecikirse uzun bekleme cümlesi; cevapta en çok bir tane, cevap başladıysa söylenmez (Pipecat `TTSSpeakFrame`,
  bağlama asistanın sözü olarak girer). Araç ara cümlesi hemen değil, asistan ayarı `filler_after_s` (varsayılan 2 sn,
  0–10, 0,5 adım) içinde cevap gelmezse söylenir; hızlı cevapta duyulmaz (TL: her soruda tekrar mekanik). Ön arama da
  araç gibi duyurulur. Playground çalışma paneli seste de dolar: voice-agent koşu olaylarını (adım, cevabın kaynakları)
  Pipecat RTVI sunucu mesajıyla (`RTVIServerMessageFrame`) tarayıcıya iletir. Sessizlikte (Pipecat `on_user_turn_idle`) önce soru, asistan sustuktan sonra
  yine sessizse veda + kapanış; kullanıcı konuşursa baştan. Asistan cevap hazırlarken sessizlik sayılmaz (araçlar
  harness'ta, Pipecat sayacı onları görmez ve ara cümleden sonra sayar; `HisarAgent.busy` iken tetikleme yok sayılır,
  cevap seslendirilince sayaç yeniden kurulur). Asistan ayarı `filler`, `silence_check` (varsayılan açık;
  açıkken tanıma yazılmaz, parmak izi değişmez).
Reddedilenler: ara cümleyi prompt'la yaptırmak (deterministik değil; kaynak koruması dayanaksız metni akıtmaz) ·
cümleleri koda gömmek (TL: dinamik yönetilsin) · süreyi kısaltmak için ilk parçayı yarım cümlede kesmek (TL: ses
kalitesi ve koruma riski).

**Ek 6 (2026-11-26, KV; TL: "Önerilerle onayla"): konuşmacı doğrulama.**
- **Sorun:** Silero VAD her insan sesini kullanıcı sayıyor; kullanıcının yanındaki kişilerin sesi yazıya dökülüyor ve
  botu kesiyor (kesme VAD başlangıcında, `VADUserTurnStartStrategy`).
- **Karar:** görüşmenin ilk kullanıcı konuşmasından (bot susarken, `voice_speaker_enroll_ms`) oturum içi ses izi; VAD
  Pipecat'in `VADProcessor`'ına taşınır, ardından `SpeakerGate` her konuşma parçasının ilk penceresini
  (`voice_speaker_window_ms`) izle karşılaştırır (kosinüs ≥ `voice_speaker_threshold_pct`). Ret edilen parça STT'ye ve
  tur denetleyicisine ulaşmaz: yazıya dökülmez, botu kesmez. Üst üste ret emniyeti kapıyı görüşme boyunca açar. Model
  3D-Speaker CAM++ (Apache-2.0), çalışma zamanı sherpa-onnx (süreçte tek çıkarıcı, oturum başına akış). Kurum başına
  bayrak `voice_speaker_check`, varsayılan kapalı; değerler önerilen varsayılan, sunucu ölçümüyle güncellenir.
- **Gizlilik:** ses izi biyometrik veri sayılır; yalnızca oturum belleğinde, görüşme bitince bırakılır; diske, loga,
  görüşme kaydına yazılmaz. Logda yalnızca içeriksiz sayaçlar ve görüşme başına 10 dilimlik puan sayımı (kalıcı
  tanı ölçüsü, eşik ayarı için; parça başına puan ve zaman yok); bu satır görüşme kaydına gitmez.
- **Bedel:** etkin durumda kesme `window_ms` kadar gecikir; kullanıcı susunca ilk ses bütçesi değişmez.
- **Sınır:** VAD kararından önceki ≤ `start_secs` ses STT'nin ön tamponuna girer; reddedilen parçadan hemen sonra (1 sn
  içinde) kabul edilen parçanın başına bir hece kadar eklenebilir. Aynı parçada önce ret sonra kabul olursa o parçanın
  VAD öncesi başı da STT'nin ön tamponunda kalır.
- **Değişim yolu:** başka bir konuşmacı modeli aynı `Embedder` arayüzü ve sherpa-onnx `SpeakerEmbeddingExtractor` ile
  kullanılır; yalnızca model dosyası ve SHA-256 değişir. Çalışma zamanı değişirse `speaker_model.py` bağdaştırıcısı
  değişir.
- **Geri dönüş:** kurum bayrağı (`voice_speaker_check`) 0 yapılır, etkisi anındır. Sunucu ölçümünde eşik ayarıyla
  kabul edilebilir yanlış ret ve gecikme sağlanamazsa özellik bir ADR ekiyle kaldırılır; hat `VADProcessor` biçiminde
  kalır.
- **Reddedilenler:** ses filtresi (`BaseAudioFilter`; parça bağlamı yok) · kullanıcı susturma stratejisi (STT'yi
  durdurmaz) · tur başlangıç stratejisi + STT'de ikinci denetim (arka plan sesi STT'ye gider, iki karar boş tur
  üretir) · Krisp / ai-coustics (ticari SDK, yığında yok) · pyannote / SpeechBrain (torch, yığında yok) · WeSpeaker
  VoxCeleb ağırlığı (veri kümesi lisansı CC BY 4.0 atıf, 3D-Speaker'a üstünlüğü yok).

## ADR-090 — Karşılama sayfası hareketi: Motion (Framer Motion), yalnızca landing (2026-11-10)

**Durum:** kabul (TL: "Framer motion'ı kuralım", "harika, kodlamaya geç").

**Bağlam.** Karşılama sayfası yeni tasarımla (Charcoal #21232E, Royal Blue #105BFF, iris vurgu) yenilenir: hero'da
katmanlı levha yığını (silikon → Model Hub → kurum bilgisi → agent'lar), altında nokta Türkiye haritası ve ondan yükselen
ışık dalları. Giriş akışı (başlık satırları sırayla, sonra metin, düğmeler, çipler) ve azaltılmış hareket desteği
gerekiyor; bunu elle zamanlayıcıyla yazmak §6'ya aykırı.

**Karar.**
- **Motion 14.6.0** (`motion`, eski adı Framer Motion; MIT; bağımlılıkları `framer-motion`, `motion-dom`,
  `motion-utils`, `tslib`; kurulum betiği, `eval` ya da dış adres yok — paket incelendi). Sürüm tam sabit
  (`--save-exact`); 14.7+ iki haftadan yeni.
- **Kapsam yalnızca karşılama sayfası:** `motion` yalnızca `src/features/landing/` altından import edilir (mimari testi).
  Portal ekranları mevcut CSS geçişleriyle kalır.
- Giriş akışı `motion/react` (`motion.*`, `stagger`, `useReducedMotion`); levhaların sürekli döngüsü (salınım, sinyal,
  nokta parıltısı) CSS animasyonu — sürekli döngüde JS çalışmaz. Azaltılmış harekette ikisi de durur, sahne durağan görünür.
- Görsel tamamen kendi CSS / SVG'miz: dış video, görsel ya da CDN yok (lisans belirsizliği, CSP; "veri binadan çıkmaz"
  diyen sayfa dışarıdan dosya çekmez). Yazı tipi: projede kurulu Inter (`@fontsource-variable/inter`), yeni paket yok.

**Reddedilenler.** Elle `IntersectionObserver` + CSS sınıfı (§6: hazır çözüm var) · GSAP (lisansı kısıtlı, ağır) ·
motionsites hazır video arka planı (dış CDN, lisans belirsiz) · Web Animations API ile kendi zaman çizelgemiz (kendi kod).

**Geri dönüş.** Bağımlılık yalnızca `features/landing`'de; kaldırılırsa giriş akışı CSS sınıflarına döner, sahne aynen
kalır.

**Ek (2026-11-12; TL: "A olsun tüm bunlarla birlikte kodlamaya geç").** Karşılama sayfası alt bölümleri de Motion ile
(görünüme girince belirme, kaydırmaya bağlı kelime aydınlanması, çizgilerin çizilmesi); kamuya açık ad Fabreon ve
"Katman-F" işareti. Kapsam yalnızca karşılama sayfası: portal, e-posta, Keycloak teması, kod / paket / veritabanı
rolleri ve alan adları Hisar olarak kalır; yeniden adlandırma ayrı plan ve TL kararıyla. `useDocumentTitle`'a marka
parametresi (varsayılan Hisar).

**Ek 2 (2026-11-12; TL: "uygundur e-postaları da ekle").** Keycloak giriş / kayıt ekranları ve e-postaları Fabreon
görünümünde (tema kimliği `hisar` ve sayfa şablonları aynen, ADR-027): her zaman koyu Charcoal zemin, cam kart, iris
birincil düğme, Katman-F işareti, Inter (font dosyası temaya kopyalandı, OFL; Open Sans kaldırıldı); sekme başlığı
"Giriş yap · {realm}". Müşteri realm'inin görünen adı **Fabreon** (`displayName` / `displayNameHtml`, `make kc-portal`)
ve SMTP gönderen adı Fabreon (`make kc-smtp`); operatör realm'i (hisar-ops) aynı temayı kullanır, adı ve gönderen adı
Hisar kalır. E-posta: Charcoal başlık bandı, satır içi Katman-F, iris çizgi, beyaz gövde (istemci uyumu için tablo).
Sunucuda: `git pull`, `make kc-portal`, `make kc-smtp`, Keycloak yeniden başlatma (üretimde tema önbelleği).

**Ek 3 (2026-11-12; TL: "Tamam platformun logosunu da güncelle, login olduktan sonraki kısım ve ismini" ve "operatör
konsolunda da isim güncellensin").** Portal ve operatör konsolu da Fabreon: kenar çubuğu ve sade düzen başlığında
Katman-F (`components/shared/fabreon-mark.tsx`), sekme başlığı "… · Fabreon", `index.html` başlığı ve favicon;
görünen metinlerde Hisar → Fabreon (ses filigranı, SSO grup eşlemesi, değer raporu, örnekler, operatör girişi).
Operatör realm'inin görünen adı "Fabreon Operatör", iki realm'in SMTP gönderen adı Fabreon. Değişmeyen teknik adlar:
`X-Hisar-*` başlıkları, `Hisar.mount` gömme API'si, sınıf / işlemci / paket / veritabanı / realm kimlikleri, alan adları.
Gömülü widget ve backend bildirim metinleri ayrı iş.

**Ek 4 (2026-11-26, KT; TL: "B olsun. Başlayalım uyarlamaya.", plan: "Önerilerle onayla (Önerilen)"): karşılama teması
yenilendi.**
- **Karar:** palet gece laciverti `#061827` zemin, buz `#F0F6FF` yazı, magenta `#C91268` birincil eylem, lime `#C6FF3A`
  vurgu, turkuaz `#08D1D1` → magenta sahne geçişi; bölümler üç tonda (turkuaz, mor, lacivert) sırayla değişir,
  aralarında kavisli ışık çizgisi. Hero katmanları alttan üste mavi, mor, magenta, turuncu (güvenlik küresinin tonları),
  harita levhalarla aynı eğimde, harita ile yığın arası ışık çizgileri kaldırıldı. Güvenlik bölümü kalp atışı gibi atan
  küre çevresinde altı maddelik yörünge; sektör çözümleri ayrı kartlar. Renkler yalnızca landing CSS dosyalarında (S2),
  hareketler `prefers-reduced-motion`'da durur. Esin: hazelcast.com renk dili (logo, yazı tipi, görsel alınmadı).
- **Logo karosu** Royal Blue `#105BFF` kalır (portal ve Keycloak ile aynı marka işareti).
- **Keycloak teması (Ek 2) bu ekle değişmez:** giriş, kayıt ve e-postalar ayrı bir planla yeni palete uyumlanana kadar
  önceki karşılama paletiyle (Charcoal, iris) kalır; takip `docs/planlar/KT.md` › İleride.
- **Reddedilenler:** Keycloak'ı bu plana katmak (devops sahipli tema, ayrı prova) · harita için turkuaz → magenta (katman
  tonlarına mavi → magenta daha uygun) · güvenlikte beş madde (yörünge altı düğümle dengeli) · tek renk katman (levhalar
  birbirine karışıyor).
- **Geri dönüş:** değerler yalnızca `.landing-theme` token'larında ve landing CSS sınıflarında; eski değerlere bu dosyalar
  geri alınarak dönülür, bileşen yapısı (hero sahnesi) aynı kalır.

**Ek 5 (2026-11-26, KG; TL: "keycloak temasını da buna göre güncelleyelim, ayrıca keycloakta bu ekran tamamen eski bunu
atlamayı unutma", "fabreon logosunu da yeşil, lime, magenta renklerle güncelle"; logo seçimi "A (Önerilen)").**
- **Giriş yüzeyleri** karşılamanın paletinde (Ek 4): portalın panel dışı ekranları (`AuthLayout`: oturum aç,
  operatör girişi, başvuru / bekleme / ret) her zaman koyu, `.landing-theme` tokenlarıyla (tek yer
  `frontend/src/brand-theme.css`), cam başlık, alt kenarda kavisli ışık çizgisi, tema düğmesi yok. Keycloak giriş /
  kayıt ekranları (Ek 2 mekanizması, yalnızca CSS değerleri) gece laciverti zemin, magenta birincil düğme, turkuaz
  bağlantı ve halka; e-postalar gece laciverti başlık, turkuaz → magenta çizgi, magenta bağlantı.
- **Logo "Katman-F"** (geometri aynı): gece laciverti karo `#0B3A4A → #062634`, turkuaz `#08D1D1` kenar, çubuklar
  üstten alta lime `#C6FF3A`, turkuaz `#08D1D1`, magenta `#C91268`; portal, karşılama, Keycloak, e-posta (karo düz
  `#0B3A4A`) ve favicon'da aynı.
- **Güvenlik yörüngesi** (Ek 4) onaylı tasarımdaki tam çembere getirildi: ≥1440 px yarıçap 360, 1280–1439 px 300;
  başlık sol üstte; ikonlarda lime ayrıntı (lucide ikon sınıfıyla).
- **Renk sadeleştirmesi** (TL: "KG'ye ekle"): renk cümbüşü yalnızca hero katmanları ve güvenlik küresinde; magenta
  eylem ve marka işaretlerinde (düğme, logo çubuğu, geçiş çizgileri, hero / küre, bölüm ışığı), düz metin ve kart
  zemininde magenta yok; lime yalnızca küçük işaret (nokta, onay, rozet), metin vurgusu açık turkuaz `--lp-label #7FE6E6`;
  sektör kartları tek turkuaz ton (sektörü ikon taşır); mor ve turkuaz bölüm tonları yarı yoğunlukta.
- **Hero tek ton ve Başla** (sürüm 9; TL: "katmanlı yapıyı tek renk turkuaz yapalım. ayrıca başla butonu da bizim
  yeşilimsi ton olsun."): hero levhaları, etiket noktaları ve zemin kurdeleleri tek ton turkuaz (`#08D1D1`, açığı
  `#5EE6E6` / `#7FE6E6`); Türkiye haritası da turkuaz; karşılamadaki "Başla" çağrısı lime `#C6FF3A`
  dolgu, gece laciverti yazı, turkuaz odak halkası. Portal ve Keycloak birincil düğmeleri magenta kalır. Böylece renk
  cümbüşü yalnızca güvenlik küresinde. Bu madde aynı ekteki üç ifadenin yerine geçer: "Renk sadeleştirmesi" maddesindeki "renk cümbüşü yalnızca hero katmanları ve güvenlik küresinde" → yalnızca güvenlik küresinde; magentanın "hero / küre" kullanımından "hero" kalkar (küre kalır); "lime yalnızca küçük işaret" (ve Ek 4'ün yerine geçen madde 4) → lime küçük işaret ve karşılamadaki Başla dolgusu. Ek 4'ün reddettiği "tek renk katman (levhalar birbirine karışıyor)" TL kararıyla seçildi; levhalar tonla değil öğeleri (yonga, model kutuları, bilgi dalgaları, agent'lar) ve etiketleriyle ayrışır (adım 8 tarayıcı görüntüsü, 1440 ve 375). Ek 4'ün harita reddindeki "katman tonlarına mavi → magenta daha uygun" gerekçesi de katman tonu kalktığı için düşer; harita turkuaz → açık turkuaz. Geri dönüş: `hero-tones.css`, `.hx-map` ve `.lp-cta` değerleri.
- **Ek 4'ün yerine geçen maddeleri:** (1) "Logo karosu Royal Blue `#105BFF` kalır" → yukarıdaki logo; (2) "Renkler
  yalnızca landing CSS dosyalarında (S2)" → renk değişmezi landing CSS dosyalarında, `src/brand-theme.css`'te ve
  `app/auth-layout.css`'te (S2 konum kümesi buna göre); (3) "Keycloak teması (Ek 2) bu ekle değişmez" → bu ekle yeni
  palete uyumlandı; (4) "lime `#C6FF3A` vurgu" → lime yalnızca küçük işaret, metin vurgusu `--lp-label`.
- **Reddedilenler:** giriş ekranlarına kullanıcının portal temasını bırakmak (karşılama → giriş → Keycloak akışında
  tema üç kez değişiyordu) · Keycloak'ta iris geçişli düğmeyi korumak (magenta eylemle çelişir) · logoda turkuaz →
  magenta ya da magenta → mor karo (seçenek B, C) · Keycloak sayfa şablonlarını değiştirmek (CSS yeterli; şablon
  değişikliği sürüm yükseltmesini zorlaştırır) · tasarımdaki el çizimi ikonları kopyalamak (kendi ikon kodu; lucide
  yeterli).
- **Geri dönüş:** `fabreon.css` / `template.ftl` değerleri, `AuthLayout` sınıfları ve `auth-layout.css` geri alınır
  (token dosyası karşılamada kalır); logo beş kopyada eski değerlere döner; yörünge `security-orbit.css`'teki özel
  özellik değerleri ve başlık konumu geri alınarak elipse döner; sadeleştirme `tones.css` / `solutions.css` değerleri,
  `--lp-label` kullanımları ve kart ton alanı geri alınarak döner.

## ADR-091 — Sır kasası: OpenBao; static seal ile otomatik kilit açma; LiteLLM ana anahtarı iç servise (2026-11-16)

**Durum:** kabul (TL: "uygundur yap, otomatik açılsın şimdilik", "B ile devam et", "hepsi uygundur başla").

**Bağlam.** Servis güvenliği incelemesi (`docs/planlar/SG.md`, B1/B2/B5/B8): sırlar `.env`'de düz ve bütün servislere
aynı dosyadan; on uygulama servisi tek `hisar_app` parolasıyla bağlanıyor; müşteri sırlarının şifreleme anahtarları
ortamda ve döndürme yolu yok; LiteLLM ana anahtarı internete açık portal-api'de. Banka kurulumları merkezi kasa
(CyberArk / Conjur) bekliyor.

**Karar.**
- **OpenBao** (Linux Foundation, MPL-2.0; Vault 1.14 çatalı, API'si Vault ile aynı): KV v2 (uygulama sırları), transit
  (şifreleme hizmeti), veritabanı motoru (süreç başına kullanıcı; SR ekiyle sabit rol, parolası döndürülür), AppRole (servis kimliği; kümede servis
  hesabı, F3), denetim kaydı (Loki). Tek düğüm, gömülü depolama; kümede aynı depolama çok düğüme çıkar.
- **Kilit otomatik açılır: static seal** (OpenBao 2.4.4+, yerleşik). Anahtar dosyası sunucuda, veri volume'undan ve
  `.env`'den ayrı, kök sahipli. Sınır: sunucuda kök yetkisi alan kilit anahtarına da ulaşır; kazanç yedeğin / diskin
  çalınmasına karşı. HSM gelince yalnızca `seal` bloğu değişir (PKCS#11 KMS eklentisi).
- Uygulama kasayı `Secrets` / `Crypto` portlarıyla görür; istemci **hvac** (Apache-2.0). Ayarlar pydantic-settings'in
  özel kaynağıyla kasadan dolar; servis kodu değişmez.
- LiteLLM açık kaynak rol modeli ana anahtarın yerine geçmiyor (v1.103.4 kaynağı: yönetici sahipli `allowed_routes`
  anahtarı `/key/generate` ile kısıtsız anahtar üretebilir; takım yöneticisi lisanslı). Ana anahtar yalnızca iç
  **`litellm-admin`** servisinde ve ops-api'de; portal-api niyet uçlarını çağırır.

**Reddedilenler.** HashiCorp Vault (BSL, açık kaynak değil; hizmet olarak sunduğumuzda lisans riski) · Infisical
(geçici sır ve şifreleme hizmetinin kapsamı sürüme göre değişiyor, Vault API'si değil) · Conjur / CyberArk ana kasa
olarak (kurumun kasası olarak F4'te bağlanır) · OpenBao Agent kenar kapsayıcısı (servis başına ek kapsayıcı, ortam
dosyası diskte) · elle kilit açma (her yeniden başlatmada müdahale; TL kararı) · portal-api'ye dar LiteLLM anahtarı.

**Bilinen eksik.** OpenBao'nun ticari destek sözleşmesi / SLA'sı yok; banka kurulumunda kurumun kasasına bağlanılır ya
da üçüncü taraf destek alınır.

**Geri dönüş.** Portlar arkasında: başka Vault API'li kasa yalnızca adres ve kimlik; farklı API'li kasa yeni adaptör.
Geçiş boyunca ortam değişkeni önceliklidir; kasa kaldırılırsa sırlar `make bao-export` ile `.env`'e döner.

**Ek (2026-11-22, SR — veritabanı kimliği sabit role).** TL: "1 ile ilerle", "Plan uygun" (`docs/planlar/SR.md`).
Geçici kullanıcının kirası onu alan belirtece bağlıydı; servis belirteci yenilenmeyip yeniden giriş yapıldığından
eski belirteç saatte bir düşünce kasa veritabanı kullanıcısını da siliyordu. Postgres silinen kullanıcının açık
bağlantılarını kapatmadığı, havuz yoklaması (`SELECT 1`) şema yetkisi istemediği için servisler saatte bir
`permission denied for schema dbos` veriyordu (sunucuda 72 saatte 182.969). Karar: aynı veritabanı motorunun **sabit
rol** kipi — süreç başına kalıcı `hisar_svc_<süreç>` (yalnızca `hisar_m_core` + kendi modül rolleri, NOBYPASSRLS;
`make db-module-roles`), kasa yalnızca parolasını döndürür (`database/static-roles/<süreç>`, `db_rotation_period`
24 sa, `services.toml`); servis `static-creds/<süreç>`'ten okur. Kullanıcı silinmez, döndürme açık bağlantıyı
düşürmez; kira yenileme kodu kalktı; kasaya ulaşılamazsa eldeki parolayla sürer. Reddedilen: geçici kullanıcıda kalıp
belirteç yenileme + silmede bağlantı kesme (çalışır, karmaşıklık kalır); kasasız düz parola (F1'den geri adım).

## ADR-092 — Kurum belirteci ve yetkinin kaynağı Keycloak; kurum başına realm (2026-11-17)

**Durum:** kabul (TL: "biz yetkilendirmeyi keycloak üzerinden yapmamız lazım", "kurum başına realm daha güvenilirse
bunu yapalım. Sen yine de yapmadan ölç getir.", "uygundur commit et ve başla"). Planlar: `docs/planlar/SG-F2.md`,
`docs/planlar/YT.md`.

**Bağlam.** F1 sonrası (ADR-091) portal trafiğinde kurum ve grup iddiasının kaynağı portal-api (bastığı kısa ömürlü
LiteLLM anahtarı), sandbox'a giden kurum bildirimini agent-service imzalıyor. Kurum içi yetki üç sabit rol
(`users.role`) ve 134 dağınık `require_role` çağrısı; kurum rol tanımlayamıyor, gruba rol verilemiyor, kaynak
düzeyi yönetim yok. Bütün kurumlar tek realm'de, organizasyon olarak.

**Karar.**
- **Kurum başına realm** (`t-<kısa ad>`, şablondan; operatör `hisar-ops`, `master` yalnızca Keycloak yönetimi).
  Ölçüm (Keycloak 26.7.5): tek realm'de organizasyon grubuna bağlanan rol etkin rollere ve belirtece geçmiyor;
  kurum başına realm'de grup → bileşik rol → izin rolleri belirtece giriyor, 30 ek realm bellek ve açılışta
  ölçülebilir fark yaratmadı.
- **Yetkinin kaynağı Keycloak:** ince izinler `hisar-portal` istemci rolleri (izin kataloğundan), sistem ve kurum
  rolleri bileşik rol, gruba rol ve SSO grup eşlemesi Keycloak'ta. Uygulamada yetki matrisi yok; izin kataloğu
  kodda, kaynak bağları kaydın yanında. Kurum yöneticisi rolleri portaldan yönetir (realm yönetim istemcisi).
- **Kurum belirteci:** portal-api kullanıcının oturumunun yenileme belirteciyle kurum realm'inden `hisar-internal`
  hedef kitleli, 5 dakikalık erişim belirteci alır (kimlik + izinler + gruplar; SG-F2 §10.3: değişim kaldırıldı). İç
  servisler çevrimdışı doğrular (realm başına JWKS); portal oturumdaki izinleri en geç 5 dk'da tazeler. Kullanıcısız
  trafikte müşteri anahtarı ve iş kaydı (`task`, değerlendirmede `portal-job`); sandbox'a bütün çağrılar kasada
  (transit) imzalı iş belirteciyle (agent-service, runs-worker ayrı anahtar).
- **Reddedilen:** Keycloak Authorization Services (her kaynağı Keycloak'a eşitleme, her kararda ağ çağrısı, arama
  süzgecinde kullanılamaz); uygulama içi rol tabloları, Casbin, OpenFGA (Keycloak'ın yığındaki rol yeteneğini
  tekrar eder); tek realm + ad önekli roller (yalıtım tamamen bizim kodumuzda); belirteci portal-api'nin
  imzalaması (F0.2'yle aynı zayıflık).

**Sonuçlar.** Giriş akışına kurum bulma adımı; N realm'e şablon uygulama (`make kc-sync-realms`); var olan kurumlar
taşınır (parola özeti taşınmaz, parola belirleme e-postası). Realm sayısı yüzleri aşarsa Keycloak kümesi
parçalanır (F3). Organizasyon modeli kalkar. **Kapsam sınırı:** portal-api yönetim düzlemidir — `portal-client` imzası
her kurum realm'inde kullanıcı yönetimi yetkisi taşır; ele geçen portal-api her kurumda hesap ve rol yönetebilir ve
kullanıcısız iş anahtarı basabilir. Kurum belirteci etkileşimli trafikte portalın kimlik iddiasını kaldırır, portalın
kendisinin ele geçmesini değil (yönetimi ayırmak F3 / F4; SG-F2 §6).

**Geri dönüş.** Doğrulama `org_token` modülünde ve izin kararı `require(izin)` tek kapısında; kimlik sağlayıcı
değişirse yalnızca doğrulama ve yönetim bağdaştırıcısı değişir.

**Ek (2026-11-22, DZ1 A4 — YT2 / YT3'ün anayasa kalemleri).** TL: "Hepsini yap sonra denetmene kontrol ettir . Bitene
kadar tüm planı uygula ." (`docs/planlar/DZ1.md` A4). Düzenli denetim (`docs/denetim/2026-11-22-duzenli-yigin-altyapi.md`,
bulgu 12) iki anayasa değişikliğinin ADR'siz girdiğini buldu; bu ek onları kayda alır.
- **B6 katalog istisnasına kaynak kademe sözlüğü** (`hisar_core/resource_access.py`; `fe4aa8e8`, YT3 K6, TL
  2026-11-20): kademe adları (kullanır < görür < düzenler < siler), saf kademe kuralı, etkin grup açma (grup yolu üst
  gruplarıyla) ve kaynak kayıt defteri `RESOURCES` (hangi modülün hangi tablosunun hangi sütunu hangi kademe).
  **Gerekçe:** kademe kuralı izin kataloğu gibi her süreçte çalışır (portal oturumu, harness anahtarı, gömme); bir
  modülde dursa çekirdek ve öteki modüller o modüle bağımlı olurdu. Sözlük veritabanına dokunmaz, her tabloyu sahibi
  modül yazar (B1); kaynağın kendisi, kademeyi isteyen uç ve kararın sonucu sahibi modülde kalır. **Geri dönüş
  koşulu:** sözlük davranış ya da veritabanı erişimi kazanmaya başlarsa (modüle özgü kural, SQL, ağ çağrısı) ya da
  kayıt defterini yalnızca tek modül kullanır hâle gelirse istisna kalkar ve sözlük sahibi modülün sözleşmesine
  taşınır.
- **§15.30 YT2 taşıma kodu** (`41d548a4`, `docs/planlar/YT2.md` §5.4, §5.7): `kc-sync-realms`'in `users.groups` →
  Keycloak grubu ve `tenant_sso.group_map` → Keycloak IdP eşleyicisi taşımaları (`GroupProjection` ekleme kısmı,
  `SsoGroupMigration`, `KeycloakRealmSso.migrate_group_map`, `SsoRepository.legacy_group_map`). **Gerekçe:** var olan
  kurumların grup ve SSO eşlemesi yeni yetki kaynağına (Keycloak) bir kez taşınmalı; §1.1'e göre geçiş kodu §15'te
  aşaması ve kaldırma koşuluyla yazıldığı, yeni kullanımı yasak olduğu için yama değildir. **Kaldırma (geri dönüş)
  koşulu:** sunucuda YT2 sürümüyle `kc-sync-realms` raporu (b) için "taşındı" / boş verdikten sonra `group_map`
  sütunu göçle düşer, (b) kodu ve (a)'nın ekleme kısmı kalkar (izdüşüm uzlaştırması kalır); §15.30 silinir.

## ADR-093 — Dönüşüm dönemi kapandı: denetmen kapıları yeniden zorunlu, kayıt CI'da denetlenir; anayasa belge düzeltmeleri (DZ1, 2026-11-22)

**Durum:** kabul (TL: "Hepsi uygun" — §10 dönüşüm notunun kalkması; "Hepsini yap sonra denetmene kontrol ettir . Bitene
kadar tüm planı uygula ."). Plan: `docs/planlar/DZ1.md` §A (sürüm 4 @ `79058e88`, denetmen UYGUN:
`docs/denetim/2026-11-22-dz1-v4-tasarim.md`). Kaynak: düzenli denetim
`docs/denetim/2026-11-22-duzenli-yigin-altyapi.md` (bulgu 5, 9, 16, 17, 20).

**Bağlam.** ANAYASA §10'daki dönüşüm notu (2026-10-12) denetmeni `docs/20-donusum-plani.md` bitene kadar pasif
bırakıyordu. docs/20'nin aşamaları 2026-10-16'da kapandı (`3aee8691`; M1–M7, F1), ama belge "taslak" kaldığı için not
ölçülebilir bir bitiş olmadan sürdü: docs/20'de olmayan yeni yapı taşlarını (SES, OT, YT, SG F1 / F2, SR, TA, AM …) da
kapsadı; son 30 günde 34 plan dosyası (117 plan commit'i) / 2 denetmen kapı kaydı (`git log --since=2026-10-23
10a14aad~1 -- docs/planlar/`; aynı sürede ayrıca 3 düzenli denetim kaydı). ADR-077 kayıt ve plan SHA'sı denetimini "denetmen kapısı
açılınca" eklemeyi ertelemişti. Aynı denetim §8 ve §2'de gerçeği yansıtmayan satırlar buldu.

**Karar.**
1. **§10 dönüşüm notu kalkar;** tasarım ve teslim kapıları, `docs/denetim/` kaydı ve reviewer turu yeniden zorunlu.
   docs/20 "tamamlandı"; açık maddeleri §15.9, §15.30 ve §17.10'da izlenir. CLAUDE.md'deki "Dönüşüm dönemi"
   satırı kalkar.
2. [**ADR-105 madde 7 ile değişti:** kayıt yalnızca sona eklenir; karar son tasarım bölümünden okunur.]
   **CI › Kapı kaydı genişler** (`.github/scripts/tl_approval.py`, yalnızca standart kütüphane, yeni bağımlılık yok):
   - Kapsam: `backend/`, `frontend/`, `infra/`, `catalog/`, `evals/`, `.github/` ya da alan belgelerinden (`docs/`
     altında; `docs/ANAYASA.md`, `docs/adr/`, `docs/planlar/`, `docs/denetim/` dışı) birini değiştiren commit
     iletisinde `Denetim: docs/denetim/<kayıt>.md @ <plan-sha>` satırı.
   - Muaf: (i) yalnızca anayasa / ADR / `CLAUDE.md` / `.claude/` / plan / kayıt değiştiren commit (§10: TL onaylı
     commit'le yürürlük, inceleme sonra), (ii) `Acil:` satırlı commit (kapılar 24 saatte sonradan), (iii) `Kapı
     muafı: yazım`.
   - Kayıtta `^KARAR: \**UYGUN(?!\**\s*DEĞİL)\b` (`re.M`): ŞARTLI UYGUN ve UYGUN DEĞİL reddedilir.
   - Atıf yapılan SHA kaydın `PLAN SÜRÜMÜ` satırında geçer (en az 7 hex önek ya da tam SHA), commit'in atasıdır ve
     kayıttaki plan yolu için `git diff <sha> <commit> -- <plan>` boştur (plan değişirse karar düşer).
   - Yalnızca denetimin eklendiği commit'ten sonrası denetlenir; geçmiş yeniden yazılmaz.
3. **Belge düzeltmeleri (anayasa gerçeği yazar):**
   - §7.2: "kasanın verdiği geçici kullanıcı" → süreç başına kalıcı kullanıcı (`hisar_svc_<süreç>`), parolası
     kasada döndürülür (ADR-091 eki SR). Gerekçe: SR sonrası §8 ve §15.28 güncellenmiş, §7.2 kalmıştı; anayasa kendi
     içinde çelişiyordu.
   - §8 Keycloak satırı: "kurum başına realm ve belirteç geçişte" → yürürlükte. Gerekçe: §15.29'a göre bütün
     kurumlar kurum realm'inde, eski yol koddan çıktı.
   - §8 sır kutusu satırı: `SecretBox` "geçişte" yerine şifreleme kasada (transit); `LocalCrypto` yalnızca kasasız
     test / CI'da, kaldırma koşulu yeni §15.31. Gerekçe: §15.28 kod kapandı; yerel yedek yol §1.1'e göre geçiş kodu
     olarak §15'te yazılı olmalıydı.
   - §8 sürümler kilit dosyasına göre: dnspython 2.9.0, `langgraph-checkpoint-postgres` 3.1.3 (`backend/uv.lock`).
   - §8 Gözlem satırı: node-exporter uygulama ve GPU sunucusunda (DZ1 B3 uygulama sunucusunun diskini izlemeye alır;
     yeni teknoloji değil, GPU sunucusundaki imajın aynısı).
   - §2 süreç listesine `litellm-admin` (ADR-091) ve `watermark` (ADR-088 eki) eklenir.
   - §15.20 modül sayısı: on bir (`backend/modules/` altında 11 modül; `tests/modules/` aynı).
   - CLAUDE.md modül listesine evaluation, voice, marketplace; docs/08 alarm tablosuna kural dosyalarında olup
     tabloda olmayan 8 alarm.

**Reddedilenler.** Dönüşüm notuna yeni bitiş tarihi yazmak (kapsamı belirsiz muafiyeti uzatır; aşamalar zaten
bitti). Denetimi geçmiş commit'lere uygulamak (geçmiş yeniden yazılmaz; eski commit'lerde kayıt yok). Git kancası
(yerelde atlanabilir; CI bağlayıcı, ADR-077).

**Geri dönüş koşulu.** Kayıt denetimi gerçek işi engelliyorsa (ör. kapsam dışı kalması gereken otomatik commit'ler,
kayıt biçimini okuyamayan yeni bir plan türü) muafiyet ya da okuma kuralı TL onayıyla daraltılır; denetim
kaldırılmaz, denetmen kapıları pasife dönmez. Belge düzeltmelerinde geri dönüş yok: gerçekle çelişirse yeniden
düzeltilir. `LocalCrypto` §15.31'deki koşulla kalkar.

**Ek (2026-11-22, anayasa incelemesi şartları — `docs/denetim/2026-11-22-dz1-anayasa-incelemesi.md`, ŞARTLI UYGUN).**
TL kararları (2026-11-22):
- **`LocalCrypto` geçiş kodu değil, `Crypto` portunun kalıcı test / CI bağdaştırıcısıdır.** §15.31 silindi (yukarıdaki
  "kaldırma koşulu yeni §15.31" ve son cümle bu ekle geçersiz); §8 sır kutusu satırı ve §7.16 "Geçiş §15.28 kapandı;
  üretimde kasasız açılış DZ3 A5 ile engellenir" der (2. tur ekiyle "engellenecek" olarak düzeltildi). Gerekçe: testler şifrelemeyi port üzerinden bu bağdaştırıcıyla
  sınar, kaldırma koşulu süresizdi; üretim yoluna düşmeyi engelleyen mekanizma DZ3 A5'tir. **Geri dönüş:** testler
  kasayla (transit) koşabilir hâle gelirse bağdaştırıcı kaldırılabilir; bu ayrı bir plandır.
- **Adım commit'leri ve teslim kapısı (bugünkü uygulama yazıldı):** aşama içindeki adım commit'leri tasarım kaydıyla
  (`Denetim:` satırı) yerel `main`'e girer; teslim kapısı aşama sonunda, push'tan önce; push TL isteyince. §10 sıra
  5, 8 ve 9 ile §12 › Teslim kapısı buna göre. Teslim kapısı UYGUN değilse push edilmez, düzeltme yeni adım commit'iyle (2. tur ekiyle geçersiz kılındı). Gerekçe: CI adım commit'lerini tasarım kaydıyla zaten kabul ediyordu; yazılı sıra ile CI ayrışıyordu.
  **Geri dönüş:** adım commit'lerinin main'de birikmesi sorun olursa aşama dalına geçilir (TL kararı).
- **Kayıt bütünlüğü:** yazım muafiyeti ADR ve kayıtlarda da geçmez (anayasa, ADR, plan ve kayıtlar hariç); betik
  kaydın eklendiği commit'ten beri değişmediğini denetler (değiştiyse karar düşer) ve `PLAN SÜRÜMÜ` satırındaki
  yalnızca ilk SHA'yı kabul eder (`docs/denetim/README.md` biçimi).
- docs/08 alarm tablosuna `JobsWaitingTooLong`, `JobsFailing`, `OpenBaoDown`, `OpenBaoSealed`; §2'de `rag-service`
  yolu `apps/rag_service`; Bağlam'daki plan sayısı ölçülerek düzeltildi.

**Ek (2026-11-22, anayasa incelemesi 2. tur — `docs/denetim/2026-11-22-dz1-anayasa-incelemesi-2.md`, ŞARTLI UYGUN).**
TL kararı (2026-11-22):
- **Aynı anda tek aşama kodu:** bir aşamanın kodu teslim kapısından geçmeden sonraki aşamanın kod commit'i atılmaz;
  öteki aşamalarda yalnızca plan / kayıt commit'i. Push edilen aralıktaki her adım commit'inin aşaması teslim
  kapısından UYGUN almış olmalıdır; değilse push edilmez. Gerekçe: push `origin/main..HEAD` aralığının hepsini
  götürür; birden çok aşamanın kodu iç içe olursa teslim kapısından geçmemiş kod da uzak depoya girer ve CI bunu
  ayırt edemez. Reddedilenler: aşama dalı (bugünkü akışı değiştirir; geri dönüş olarak kalır), yalnızca push öncesi
  liste (mekanizma değil, disiplin). **Geri dönüş:** paralel aşama ihtiyacı doğarsa aşama dalına geçilir (TL kararı).
- **Teslim kapısı sonucu:** ŞARTLI UYGUN ise şartlar UYGUN planın kapsamında yeni adım commit'leriyle karşılanır ve
  teslim kapısı yeniden yapılır (yeni kayıt dosyası). UYGUN DEĞİL ise iş durur ve TL karar verir; plan değişecekse
  yeni plan sürümü, TL onayı ve tasarım kapısı gerekir; geri alma revert commit'iyle, geçmiş yeniden yazılmaz. Önceki
  ekteki "UYGUN değilse … düzeltme yeni adım commit'iyle" cümlesi bununla geçersizdir.
- **§7.16 ve §8:** kasasız üretim açılışının reddi henüz kodda yok; ifade "DZ3 A5 ile engellenecek (o zamana kadar
  üretimde kasa yapılandırması `make check-env` ve dağıtımla güvencede)" oldu (3. tur ekiyle düzeltildi). DZ3 teslim kapısında ifadenin kodla
  tuttuğu denetlenir.
- §10 sıra 8: push öncesi yerelde `python3 .github/scripts/tl_approval.py origin/main HEAD` yeşil olmalı.
  `docs/denetim/README.md`: kayıtlar yeniden adlandırılmaz (betik kaydın değişmediğini yol geçmişiyle denetler).

**Ek 3 (2026-11-22, anayasa incelemesi üçüncü tur — `docs/denetim/2026-11-22-dz1-anayasa-incelemesi-3.md`):**
- **Acil düzeltme yolu (TL: "Ayrı daldan"):** "push edilen aralıktaki her adım commit'inin aşaması teslim kapısından
  UYGUN almış olmalı" kuralı, bir aşama sürerken acil düzeltmeyi ya engelliyor ya da kapıdan geçmemiş adımlarla
  birlikte gönderiyordu. Acil düzeltme `origin/main` üzerinden ayrı bir dalda yapılır, yalnızca o commit push edilir,
  yerel `main` onunla birleştirilir (geçmiş yeniden yazılmaz); "tek aşama kodu" sayımına girmez. Reddedilen: önce
  süren aşamanın teslim kapısını bitirmek (kesintiyi uzatır). Geri dönüş: aşama dalı modeline geçilirse acil dal
  kuralı oradaki birleştirme kuralına bağlanır.
- **§7.16 ve §8 gerekçesi:** `make check-env` kasa yapılandırmasını denetlemez; kasasız üretim açılışı DZ3 A5'e kadar
  compose'da servis başına sabit `BAO_ADDR` / `BAO_SERVICE` ayarıyla güvencededir; metin buna göre düzeltildi.
- **Ek 1'deki cümle:** silinen "Teslim kapısı UYGUN değilse push edilmez, düzeltme yeni adım commit'iyle." cümlesi
  ADR dosyasının kuralı gereği geri kondu ve "(2. tur ekiyle geçersiz kılındı)" diye işaretlendi.

---

## ADR-094 — Taban listeli kod standardı ve koruma kuralları; tür denetleyicisi pyright (DZ2, 2026-11-22)

**Durum:** kabul (TL: "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."; TL kararları
2026-11-22: pyright ve yeri `tools/pyright/`, sahip rolü kuralı, veri girişi formu kuralı). Plan:
`docs/planlar/DZ2.md` §0 (sürüm 3 @ `e85e17c7`, denetmen UYGUN: `docs/denetim/2026-11-22-dz2-v3-tasarim.md`).
Kaynak: düzenli denetim `docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md`,
`docs/denetim/2026-11-22-duzenli-kod-standardi-{backend,onyuz}.md`.

**Bağlam.** Anayasanın temiz kod (§4.2) ve katman (§4) kurallarının çoğu yalnızca incelemeyle denetleniyordu; düzenli
denetim bunlarda yüzlerce ihlal saydı. Katman tablosu domain ve services için kapalı liste (yasaklar) veriyordu,
`hisar_core`'un IO taşıyan modüllerini ayırmıyordu; §4 süreç kökü cümlesi lafzen uygulanınca §2'deki "router
modülün servisini çağırır" kalıbıyla çelişiyordu. Bu ADR kuralları önce yazar ve makineyle denetlenir kılar; bugünkü
ihlaller taban listesine girer, temizlik DZ4 / DZ5'tedir. Davranış değişmez.

**Karar.**
1. **§8 satırı — pyright** (Microsoft, MIT; npm paketi `pyright` 1.1.414, 2026-09-09 yayımı, tek isteğe bağlı
   bağımlılık `fsevents`): "Tür denetleyicisi (geliştirme / CI)", durum *karar* (DZ2 adım 5'te kurulur). Kurulum
   `tools/pyright/package.json` + `package-lock.json` (yalnızca bu bağımlılık, tam sürüm, §7.14); yapılandırma
   `backend/pyproject.toml` `[tool.pyright]`, standart kip + `strict` yol listesi.
   - Gerekçe: §4.2.10 "tipler zorunlu" bugün denetlenmiyor; TL seçimi pyright. Ayrı `tools/` dizini Python aracını
     ön yüzün yaşam döngüsünden ayırır (ön yüz `npm ci`'ı ve Docker derlemesi pyright indirmez, ön yüz yükseltmesi
     backend CI'ını etkilemez).
   - Reddedilenler: PyPI `pyright` sarmalayıcısı (npm paketini çalışma anında indirir, kilit dışı, §7.14);
     `pyright[nodejs]` (nodeenv ile Node indirir; aynı sorun — mekanizma yanlış yazıldı, ekle düzeltildi); basedpyright (taban özelliği var ama TL seçimi pyright,
     §8'de yok); mypy (TL kararı); `frontend` devDependency (tek kilit, ama iki yığın birbirine bağlanır).
   - Geri dönüş: denetim yalnızca `[tool.pyright]` ve tek CI adımında; araç değişirse yapılandırma ve o adım değişir.
2. **§4 katman tablosu — domain açık listesi:** stdlib + `DOMAIN_CORE` (`hisar_core.errors`, `.permissions`,
   `.resource_access`, `.identity`, `.text`, `.urls`, `.limits.catalog`, `.limits.service`; `hisar_core.limits`
   paketinden yalnızca `Limit`, `Scope`) + `modules.*.contract` + modülün kendi `domain`'i. Liste
   `tests/arch_rules.py`'de tek kaynak; §4 ona atıf verir.
   - Gerekçe: bugünkü kullanımın tamamı (errors 40, permissions 4, resource_access 3, identity / limits / text 2,
     limits.catalog / limits.service / urls 1) bu listede ve IO'suz (dosya başına üçüncü taraf import taraması,
     DZ2 §0 tablosu). IO taşıyan çekirdek modüller (`db`, `durable`, `objectstore`, `vault`, `ratelimit`,
     `org_token`, `metrics`, `crypto`, `secretbox`, `sealedbox`, `job_token`, `service_token`, `config`,
     `frontmatter`, `limits.pg_store`, `limits.defaults`) ve paketin dosya okuyan `load_defaults` / `load_hints`'i
     listede yok. `errors.py` FastAPI istisna işleyicisini de barındırır; anayasa domain'e `hisar_core.errors`'ı
     açıkça verdiği için listede kalır (`AppError`'ın ayrı dosyaya alınması DZ4 adım 2'ye öneri).
   - Reddedilen: kapalı liste (`FRAMEWORKS`; listede olmayan yeni çerçeve ve IO'lu çekirdek modülü sessizce geçer);
     `hisar_core`'un tamamı (IO taşıyan modülleri domain'e açar).
   - Geri dönüş: yeni IO'suz çekirdek modülü gerekirse listeye adıyla eklenir (bu ADR'ye ek); liste kapalıya dönmez.
     Bağlayıcı liste anayasa §4 tablosundadır, `tests/arch_rules.py` makine kopyasıdır (ek).
3. **§4 katman tablosu — services açık listesi:** stdlib + `hisar_core` (IO adaptörleri hariç: `SERVICES_DENIED_CORE`
   = `db`, `durable`, `objectstore`, `vault`, `ratelimit`, `org_token`, `limits.pg_store`) + `modules.*.contract` +
   kendi `domain` / `ports` / `services`; `services → adapters / repositories` bunun sonucu olarak yasak. **Harness
   istisnası (§6.1):** yalnızca `modules/harness/services/` için `langchain`, `langchain_core`, `langgraph`,
   `pydantic`.
   - Gerekçe: pydantic — LangChain araç şeması `args_schema` Pydantic modeli ister (`gateway_model.py`,
     `harness.py`); araç şeması çerçevenin kendi mekanizması (§6 madde 1). (Yanlış gerekçe, ekle düzeltildi.) Platform'daki `jwt`
     (`services/org_tokens.py`) istisna değil, taban listesinde (DZ4 adım 10).
   - Reddedilen: kapalı liste (fastapi, httpx, sqlalchemy dışındaki IO kütüphaneleri geçiyordu); harness istisnasını
     bütün modüllere açmak (çerçeve harness'ındır, §6.1).
   - Geri dönüş: başka modülde çerçeve gereksinimi doğarsa istisna ADR ekiyle ve gerekçesiyle eklenir.
4. **§4 süreç kökü ve `apps/` alt katman tablosu:** kökte yalnızca `__init__`, `main`, `config`, `dependencies`,
   `ports` ve adıyla giriş noktaları (`cli`, `ops_main`, `ops_dependencies`, `runs_worker`, `webhook_worker`,
   `worker`, `egress`); bağlama ("hepsi") yalnızca `dependencies`, `ops_dependencies`, giriş noktaları (`main`, `cli`,
   `ops_main`, `runs_worker`, `webhook_worker`, `worker`) ve `wiring/`. Öteki alt paketler: `api/` → `contract`,
   `services`, `domain`, `api`; `views/` → `contract`, `ports`; `adapters/` → `contract`, `ports`, `domain`; öteki
   her dosya (ör. `ops_api/commands/`) → yalnızca `contract` (`tests/arch_rules.py` `APPS_LAYERS`).
   - Gerekçe: §2 "router modülün servisini çağırır" ile §4 süreç kökü cümlesi çelişiyordu; lafzen uygulanınca meşru
     router kalıbından ~200 import'luk anlamsız taban çıkıyordu. Bu tabloyla bugünkü ihlal 2
     (`apps/portal_api/api/platform/security.py` → `modules.platform.ports`, `apps/ops_api/commands/realms.py` →
     `modules.platform.adapters.pg_ops`; DZ4 adım 10). `worker`: `apps/voice_service/worker.py` bir giriş noktası
     (`infra/compose.yml` `python -m apps.voice_service.worker`).
   - Reddedilen: süreç kökü cümlesini lafzen uygulamak (router kalıbını yasaklar); `apps/`'i denetim dışında bırakmak
     (bugünkü durum; B2 süreçte tanımsız kalıyordu).
   - Geri dönüş: yeni bir `apps/` alt paketi türü gerekirse tabloya satır ADR ekiyle eklenir.
5. **§4 dosya boyutu:** backend `tests/` 400 satır sınırının dışındadır; büyük sahte dosyalar sözleşme başına
   bölünür (DZ3 A1). Ön yüz §4.1 madde 8 değişmez (testler dahil; bugün aşan yok).
   - Gerekçe: anayasa testlere sınırın uygulanıp uygulanmadığını söylemiyordu (`docs/denetim/2026-11-22-dz2-tasarim.md` bulgu 14); karar
     yazılır. Büyük olan sahte dosyaları sözleşme başına bölünür (DZ3 A1).
   - Reddedilen: sınırı backend testlerine de uygulamak (DZ2 E tablosu: "hayır").
   - Geri dönüş: anayasa değişikliğiyle sınır testlere de uygulanabilir.
6. **§4.2 "Kod standardı" alt bölümü:** her kural, gerekçesi ve denetleyen test / araç (ruff kuralları, pyright,
   `tests/test_code_standard.py` S2–S12, mimari testler, `frontend/src/architecture.test.ts`,
   `frontend/src/code-standard.test.ts` S1–S17); ayrıntı docs/10 ve testlerde. §4.1 son cümlesi `code-standard.test.ts`'i
   sayar. Ruff tabanı ruff'ın kendi mekanizmasıyla (`--add-noqa`, RUF100 cırcırı); yeni bastırma ekleyen bir ruff
   kuralı olmadığı için `tests/test_ruff_baseline.py` seçili kodların bütün bastırma biçimlerini etiketten bağımsız
   sayar.
   - Gerekçe: kural yazılı ama denetlenmiyordu (§4.2.2, 3, 6, 7, 10); makine denetimi düzenli denetimde sayılan
     ihlallerin yeniden birikmesini engeller.
   - Reddedilen: ruff için kendi JSON karşılaştırıcısı (kurallar editörde görünmez, CI'daki `ruff check` dışında
     kalır, seçili olmayan kuralın `noqa`'sı RUF100'le çakışır); `knip` / `jscpd` (yeni bağımlılık; kendi kısa
     taramalarımız S16, S17, backend S7 yeter); eslint `eslint-comments` eklentisi (yeni bağımlılık; gerekçe kuralı
     regex'le).
   - Geri dönüş: bir kural yanlış alarm üretiyorsa tespit yöntemi düzeltilir (ADR eki); kural taban listesiyle
     gevşetilmez (§1.1 madde 5).
7. **§15 taban listeleri:** tabanlar `backend/tests/baselines/*.json`, `frontend/src/baselines/*.json`, ruff `noqa`
   yorumları (`DZ2 taban (ADR-094)` gerekçeli) ve pyright standart kip listesi; hepsi tam eşitlikle (yeni ihlal ve
   tabandan silinmemiş giderilmiş ihlal kırmızı), anahtar dosya → öğe (satır numarasından bağımsız). "Testle izlenen"e
   madde 32: her taban ve onu boşaltacak adım (DZ4 / DZ5 / DZ3), boşalınca kural tam yasak. §15.9'a kaldırma aşaması:
   `apps/ops_api → apps/portal_api` tabanı `(dosya, import)` düzeyinde (8 dosya, 26 import satırı), kaldırma
   `docs/planlar/BS.md` ile ("ops-api ayrı imaja ya da ağ bölgesine alınırken"). Madde 33 açık konu: pyright `tests` ve
   `migrations`'ı kapsamıyor.
   - Gerekçe: tek sayılı ya da yalnızca küçülme denetimi, düzeltilenin yerine yeni ihlalin girmesine izin verir; tam
     eşitlik ve öğe anahtarı bunu kapatır. Taban dosyası diff'te küçülmeyi gösterir.
   - Reddedilen: satır numarası anahtarı (her düzenlemede kırılır); yalnızca sayı ya da yalnızca küçülme denetimi
     (yukarıdaki gerekçe).
   - Geri dönüş: yok; tabanlar boşaldıkça dosyalar silinir.
8. **§7.18 — sahip rolü** (TL kararı 2026-11-22): kod eylemi yapanın rol adına göre karar vermez; hedef kaydın rol
   değeri veri olarak yalnızca `features/users/roles.ts`'te karşılaştırılır (backend aynası
   `modules/platform/domain/users.py`, `Role.OWNER`). CI regex'i rol adı değişmezine her karşılaştırmayı yakalar, izinli
   tek dosya gerekçesiyle listede.
   - Gerekçe: `features/users/roles.ts:24,28` hedef kaydın rolünü (`r.value !== "owner"`, `target !== "owner"`)
     karşılaştırıyor; karar yine aktörün iznine (`platform.users.owner`) bağlı, rol değeri hedef kaydın verisi.
     Bugünkü regex (`backend/tests/test_permissions.py`, yalnızca `role ===` biçimi) bunu yakalamıyordu; tek yere
     bağlanmazsa rol adıyla karar yasağı denetlenemez.
   - Reddedilen: hedef kaydın rol değerini her yerde serbest bırakmak (aktör / hedef ayrımı regex'le
     denetlenemez, yasak aşınır).
   - Geri dönüş: TL kararıyla; sahip kaydını ayıran başka bir veri gelirse karşılaştırma ona geçer ve izinli dosya
     listeden çıkar.
9. **CLAUDE.md dizin düzeni:** `tools/` satırı (TL kararı 2026-11-22: `tools/pyright/`).

**Geri dönüş koşulu (genel).** Kalemlerin kendi geri dönüşleri yukarıda. Tabanlar yalnızca küçülür; bir kural
kaldırılacaksa (ör. araç değişimi) bu ADR'ye ekle ve anayasa değişikliğiyle yapılır, taban büyütülerek değil.

**Ek (2026-11-22, anayasa incelemesi — `docs/denetim/2026-11-22-dz2-anayasa-incelemesi.md`, ŞARTLI UYGUN).**
TL kararları (2026-11-22; tavanlar ve izin listeleri TL onaylı DZ4 / DZ5 planlarında yazılı, yeni karar değil):
- **İzin listesi (bulgu 1).** İzin listesi kuralın parçasıdır, taban değildir; her girdi gerekçesiyle adıyla
  yazılır, kural başına tavanı bu ADR'de. Ekleme ya da tavanı büyütme ADR eki + TL onayıyla; taban girdisini izin
  listesine taşımak §1.1 madde 5. Ruff'ta ayrı etiket `izin (ADR-094): <gerekçe>`; `test_ruff_baseline.py` tabanı ve
  izin listesini ayrı sayar, tavanı denetler. §15.32: boşalınca kural, izin listesi dışında tam yasaktır.
  Gerekçe: onaylı planlar boşalmayacak gerekçeli istisnalar öngörüyordu; tanımsız kalırsa taban ile ayırt
  edilemez ve tabandan izin listesine taşıma kapıyı atlatırdı. Reddedilen: istisnaları taban saymak (taban hiç
  boşalmaz). Geri dönüş: tavan ya da liste yalnızca ADR ekiyle değişir; izin listesi kaldırılırsa kural tam yasak.
  **Tavanlar ve izin listeleri:**
  | Kural | İzin listesi / tavan | Kaynak |
  |---|---|---|
  | FBT001 / FBT002 | en çok 10; yalnızca imzası dışarıdan dayatılan geri çağırma (LangChain, DBOS, Starlette), gerekçeli `noqa`, teslimde liste | `docs/planlar/DZ4.md` §E |
  | C901 / PLR0915 | en çok 4; tek geçişli tarayıcılar (`voice/domain/normalize.py`, `knowledge/domain/documents/parsers/text.py`, `parsers/structure.py`, `knowledge/domain/chunking.py`) | DZ4 §E |
  | S7 (backend kopya blok) | en çok 5 dosya; tablo adı taşıyan SQL metinleri (`pg_group_refs` / `pg_tables`) pencereye girerse | DZ4 §E |
  | Ön yüz veri girişi formu | 3 dosya (`collections/components/search-panel.tsx`, `evaluations/components/record-panel.tsx`, `components/shared/chat/chat-conversation.tsx`) + `ActionNote` (tek alanlı not); ölçüt tek alanlı denetim, sohbet girişi | `docs/planlar/DZ5.md` adım 8 |
  | Ön yüz S5 (`alert-dialog` yalnızca `confirm-dialog`) | `unsaved-guard` | DZ5 adım 3 |
  | S9 ortam okuma | `hisar_core/config.py`, `vault.py`, `scripts/` (kuralın tanımı) | `docs/planlar/DZ2.md` B2 |
  | §7.18 rol adı karşılaştırması (ön yüz) | `features/users/roles.ts` (tek dosya) | DZ2 C1 |
- **Harness pydantic gerekçesi (bulgu 2).** Madde 3'teki "`args_schema` Pydantic modeli ister" yanlıştır:
  `langchain-core` 1.6.9 (`backend/uv.lock`) `langchain_core/tools/base.py` `ArgsSchema = TypeBaseModel | dict[str,
  Any]`, docstring "A subclass of pydantic.BaseModel … or A JSON schema dict"
  (https://github.com/langchain-ai/langchain/blob/master/libs/core/langchain_core/tools/base.py);
  `harness.py:52` zaten sözlük kullanıyor. Doğru gerekçe: LangChain `BaseChatModel` bir Pydantic modelidir, alt
  sınıf yapılandırması `ConfigDict` ister (`gateway_model.py:29`); tipli doğrulanan araç argümanları Pydantic
  modelidir (`harness.py:33,80` `_SubTaskArgs`, `_DelegateArgs`). İstisna değişmez; anayasa §4 paragrafı buna göre.
- **`pyright[nodejs]` gerekçesi (bulgu 3).** Doğrusu: PyPI `pyright` (ekli ya da eksiz) pyright npm paketini çalışma
  anında `npm` ile önbelleğe indirir, kilit dışıdır (§7.14); Node'u eksiz kurulumda nodeenv, `[nodejs]` ekiyle
  nodejs-wheel getirir (https://github.com/RobertCraigie/pyright-python/blob/main/README.md, 2026-11-22'de okundu).
  Ret sonucu değişmez.
- **§15.32 boşaltan adımlar (bulgu 4):** DZ4 §E ve DZ5 adım numaralarıyla; boşaltan planı olmayan tabanlar (ruff `N`,
  `BLE001`, `evals/` 18, `infra/` 43, `tests/` altındaki C901 / PLR0915 / BLE001) adıyla "boşaltan plan yok — DZ2
  teslim raporunda TL'ye; karar verilene kadar açık". Kurallar DZ2 adım 2–7 ile kurulur.
- **§7.18 kapsamı (bulgu 5; TL'nin "kod eylemi yapanın rol adına göre karar vermez" kararının kapsamı):** ön yüzde
  hedef kaydın rol değeri yalnızca `features/users/roles.ts`'te; arka uçta hedef kaydın rolü `Role` enum'uyla veri
  olarak (sahip koruması `modules/platform/domain/users.py`, rol sorgusu `with_role`), aktörün rolüyle karar yasağı
  `test_permissions.py` `ROLE_DATA` / `ROLE_AUTH`. Ön yüz denetimi DZ2 adım 6 / 7 ile kurulur (bugünkü regex
  `roles.ts`'teki biçimi yakalamıyor); §4.2 tablosuna satır. Madde 8'deki "CI regex'i … yakalar" şimdiki zamanla
  yazılmıştı; bu ekle "adım 6 / 7 ile kurulur" olarak okunur.
- **Bağlayıcı kaynak (bulgu 6):** bağlayıcı liste anayasa §4 tablosundadır; `tests/arch_rules.py` makine kopyasıdır;
  listeyi değiştirmek (`DOMAIN_CORE`'a ekleme, `SERVICES_DENIED_CORE`'dan çıkarma, `SERVICES_EXTRA`, `APPS_LAYERS`)
  anayasa değişikliğidir (bu ADR'ye ek). Madde 2'deki "Liste `tests/arch_rules.py`'de tek kaynak" bu ekle geçersiz.
- **§4.2 tablosu (bulgu 7):** S11'in otomatik kısmı ve S13 ön yüz satırına eklendi.

**Ek 2 (2026-11-23, DZ2 sürüm 5 — B3 ve C3; plan `docs/planlar/DZ2.md` @ `eb95ddf1`, denetmen UYGUN:
`docs/denetim/2026-11-23-dz2-v5-tasarim.md`).** TL kararları (2026-11-23): "Hatalı dosyalar tabanda", "DZ4 adım
10'a ekle", "Daralt", "İzin listesine al".

- **pyright taban yöntemi (B3).** Karar: satır bastırma (`# pyright: ignore`) ve dosya düzeyi `# pyright: basic`
  yazılmaz; hata veren dosyalar tam eşitlikli `backend/tests/baselines/pyright_errors.json` tabanındadır, anahtar
  §15 ile aynı: dosya → (kapsayan tanımın adı + kural) → sayı (pyright satır verir, kapsayan ad AST ile kurulur).
  Eski dosyalar standart kipte (`pyright_standard.json` dosya listesi), yeni dosyalar `strict` listesinde. Tek CI
  kapısı `tests/test_type_checking.py`: pyright'ı `--outputjson` ile koşturur, çıkış koduna değil tabana bakar;
  tabanda olmayan dosyada hata, sayı artışı ve düşüp güncellenmeyen taban kırmızıdır.
  Gerekçe: ölçüm (2026-11-22) standart kipte 740 dosyada 486 hata (150 dosya); basic kip baskın kuralları
  düşürmediği için (478) "basic + satır bastırma" yolu plandaki 100 satır sınırını aştı. Reddedilenler: basic + satır
  bastırma (yüzlerce bastırma yorumu, sınırı aşar); hatalı dosyaları denetim dışı bırakmak (TL'nin öbür seçeneği;
  dosyalar denetimsiz kalır). Geri dönüş: DZ4 adım 11 dosyaları düzelttikçe taban boşalır; pyright taban özelliği
  kazanırsa yöntem ona geçer (ek). Madde 7 ve §15'teki "pyright standart kip listesi" ifadesi bu ekle bu yönteme
  göre okunur; anayasa §15 girişi ve §15.32 güncellendi, "basic kip" ifadesi kalktı.
- **Kaynağa dönüş (C3; kural tanımının daraltılması, izin değil).** Kaynak tanım
  `docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md:156-166`. Her kalem "Yama değildir, çünkü …":
  - **S2 logo dosyası** (`components/shared/fabreon-mark.tsx`): kaynak renk literalini "izinli logo dosyalarında"
    serbest bırakır, DZ2 C2 de "izinli logolar" der; izin listesi eksik kurulmuştu, giderilen uygulama hatasıdır.
  - **S11 otomatik kısım:** kaynağın otomatik kısmı `k("…(en çok|en fazla|en az) \d…")` kalıbıdır; sürüm 3'ün "rakam
    yasak" tanımı kaynaktan genişti. Yalnızca `t("…")` / zod mesajında "en fazla / en çok / en az <sayı>" ve
    `schemas.ts`'te `.max(<sayı>)` sayılır; `.min(0)` / `.min(1)` ve kısıtla ilgisiz rakamlı metin §7.10 konusu
    değildir.
  - **S6 harf katlama** (`toLocaleLowerCase` / `toLocaleUpperCase`): kuralın dayandığı docs/10 tasarım kuralı 7 tarih ve
    sayı biçimini konu alır; harf katlama (arama) konusu değildir. Sabit `"tr-TR"` alt kuralı sayılmaya devam eder.
  - **S12 ad kalıpları:** kaynak "ad kalıbı izin listesi (`parts`, `sections`, `fields`)" der; `*-parts.tsx`,
    `*-sections.tsx`, `*-fields.tsx` kural içidir.
  Geri dönüş: kaynak tanım değişirse (düzenli denetim + TL) kurallar ona göre; tabanlar yeni tanımla yeniden ölçülür,
  yalnızca küçülür.
- **§1.1 yazılı izin kalemleri (kaynakta olmayan genişletmeler; TL "Daralt" / "İzin listesine al").** İzin kaydı
  `docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md`; anayasa §15.34; kodda yerinde `YAMA(TL izni: docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md)`
  işareti (DZ2 adım 7b).
  | Kalem | Gerekçe | Tavan | Geri dönüş (kaldırma) |
  |---|---|---|---|
  | S12 `*-charts.tsx` | tek ekranın dört küçük grafik bileşenini (`FunnelBars`, `LatencyBudget`, `DailyOutcome`, `WeeklyMood`) birlikte dışa aktarır; `charts` kaynak kalıp listesinde yok | 1 dosya (`features/analytics/components/voice-charts.tsx`) | DZ5 adım 11 kaynak ad kalıbına taşır |
  | S12 `features/landing/components/sections/*.tsx` | her dosya karşılama sayfasının birden çok bölümünü (ör. `trust.tsx`: dört bölüm) ya da ortak parçaları (`kit.tsx`) dışa aktarır; kaynak kalıp `sections` dosya adı içindir, dizin adı değil | 6 dosya | DZ5 adım 11 `*-sections.tsx` kalıbına taşır |
  | S5 `components/shared/playground/layout.tsx`, `run-details.tsx` (`sheet`) — **ek 3 ile kaynağa dönüşe taşındı, izin kalemi değil** | playground iki dosyada da tetikleyicili sağ panel (`SheetTrigger`) kullanır; `SidePanel` denetimli (`open` / `onOpenChange`) form paneli iskeletidir, bu kullanımı karşılamıyor | S5 tavanı 1'den 3'e (`unsaved-guard` + bu iki dosya) | DZ5 adım 3 `side-panel`'e taşır |
  Kaldırma tarihi: DZ5 teslim kapısı, en geç 2027-01-31 (§1.1 "kaldırma koşulu ve tarihi"); kalkmamışsa TL karar
  verir. Yeni kullanımı yasak: tavan büyümez, kalıba yeni dosya giremez. Reddedilen: bu dosyaları kaynak tanımı
  genişleterek kural içine almak (kuralı görünmez kılar, §1.1 madde 5); tabanda bırakmak (TL "İzin listesine al").

**Ek 3 (2026-11-23, adım 4b anayasa incelemesi — `docs/denetim/2026-11-23-dz2-4b-anayasa-incelemesi.md`, ŞARTLI
UYGUN).** TL kararları (2026-11-23):
- **S5 playground kaynağa dönüş (bulgu 1, TL seçeneği b).** `components/shared/playground/layout.tsx` ve
  `run-details.tsx`'in `sheet` içe aktarımı kalıcı izin listesi girdisidir, §1.1 izni değil. Yama değildir, çünkü
  kaynak tanım (`docs/denetim/2026-11-22-duzenli-kod-standardi-onyuz.md`, S5) `sheet`'i "`side-panel` ve izinli
  playground"da serbest bırakır; onaylı DZ2 sürüm 3 C2 bunu eksik yazmıştı. S5 izin listesi tavanı 1 → 3
  (`unsaved-guard` + bu iki dosya) bu ekte kalır (§4.2 › İzin listesi). Ek 2'deki S5 satırının "DZ5 adım 3
  `side-panel`'e taşır" kaldırma koşulu bu ekle geçersiz (gerekçesiyle çelişiyordu: `SidePanel` tetikleyicili kipi
  karşılamaz). Geri dönüş: kaynak tanım değişirse ya da `SidePanel` tetikleyicili kip kazanırsa girdi silinir (ek).
  Anayasa §15.34'ten ve izin kaydından çıktı; §15.34 artık "onaylı tanımda (DZ2 sürüm 3 C2) olmayan girdiler" der.
- **Kaldırma koşulu planda (bulgu 2).** S12 girdilerinin kaldırılması `docs/planlar/DZ5.md` sürüm 10 @ `546ee33d` adım 11'de yazılıdır ("DZ2 izin listesi
  girdilerinin kaldırılması"); ek 2'deki "DZ5 adım 11 … taşır" satırları bu işe atıftır.
- **S11 anayasa metni (bulgu 3).** §4.2 tablosu ek 2'deki daraltılmış tanıma çekildi.
- **Sahipsiz ruff tabanları (bulgu 4; TL "DZ4 adım 10'a ekle").** §15.32: boşaltanı DZ4 adım 10 (sürüm 12 @
  `b0b65134`); DZ4'te yazılı olmayan `infra/` E501 / E741 girdileri "boşaltan plan yok".
- **İzin kaydının adı (bulgu 5).** `docs/denetim/README.md` biçimine göre `docs/denetim/2026-11-23-yama-izni-dz2-izin-listesi.md`; ek 2'deki atıflar güncellendi.
- **§4.2 pyright satırı (öneri).** Tek CI kapısı `tests/test_type_checking.py`; pyright çıkış kodu 2–4'te (ölümcül
  hata, yapılandırma, parametre) tabana bakmadan kırmızı.

**Ek 4 (2026-11-23, DZ2 adım 8 — plan D "sayılar §15 maddesiyle çelişiyorsa TL onaylı ayrı commit").** pyright DZ2
adım 5'te (`a7590d7d`) kuruldu: §8 satırının durumu *karar* → *yürürlükte*; değişim yolu sütunundaki "tek CI adımı"
"tek CI kapısı `tests/test_type_checking.py`" oldu (CI'da ayrı pyright adımı yok; ek 2). §15.32'deki sayılar
(`evals/` 18, `infra/` DZ2 kuralları 43, `infra/` E501 16 / E741 1) depodaki `noqa` sayımıyla tutarlı; değişmedi.
Karar değişikliği yok.

**ADR-094 ek 5 (2026-11-23, DZ3 A5):** §7.16 ve §8 sır kutusu satırındaki "DZ3 A5 ile engellenecek" ifadesi, mekanizma
yerine geldiği için şimdiki zamana çevrildi: `hisar_core/crypto.py` `make_crypto` gevşek olmayan ortamda
(`infra/env_secrets.py` `RELAXED_ENVS` dışı: `staging`, `prod`) kasa yapılandırması yoksa açılışta hata verir;
`make check-env` aynı koşulu (kasa kimlik dosyaları) denetler; kasa kullanan her backend süreci compose'da
`HISAR_ENV` alır (`test_compose_hardening`). Karar değişikliği yok (ADR-093 eki 2. tur bunu DZ3 teslim kapısına
bırakmıştı).


**ADR-094 ek 6 (2026-11-23, DZ4 adım 0 — `docs/planlar/DZ4.md` §0.1 sürüm 18 @ `210f71fc`, denetmen UYGUN:
`docs/denetim/2026-11-23-dz4-v18-tasarim.md`).** TL kararları (2026-11-23): "DZ4'te kural yazılsın" (DZ3 teslim kaydı
öneri 1, `docs/denetim/2026-11-23-dz3-teslim.md`), "Üç listeye de". §15.32'ye **taban taşıma kuralı**: taban anahtarı
kapsayan tanımın adı olduğu için yeniden adlandırma ya da çıkarmada öğe yeni tanıma taşınır; aynı kural, aynı ileti
ve (dosya, kural) toplamı değişmiyorsa bu §1.1 madde 5 anlamında taban satırı eklemek sayılmaz. "Aynı ileti" taban
başına: pyright — aynı kural ve pyright iletisi; type_ignore — aynı yorum metni aynı deyimle; ruff — aynı `noqa` kod
listesi, ileti `ruff check --ignore-noqa`'dan; kodsuz `[*]` ve dosya düzeyi `<file>` öğeleri taşınamaz. Commit
iletisinde `Taban taşıma: <taban> <dosya> <eski tanım> → <yeni tanım> [kural] "<ileti>"` satırı; teslim kapısında
denetmen bakar. Kod taşınmadan başka tanımda doğan hata taşıma değildir. Mekanizma değişmez (`tests/baseline.py`
`assert_baseline` tam eşitliği). Aynı commit'te §15.32'deki `infra/` E501 16 / E741 1 girdisi "boşaltan plan yok"tan
DZ4 adım 10'a geçti (DZ4 sürüm 15, TL 2026-11-23 "DZ4 adım 10'a ekle"); ek 3'teki ilgili cümle bununla geçersiz.

**ADR-094 ek 7 (2026-11-23, DZ4 + DZ5 teslim kapısı bulgu 1–2 — `docs/denetim/2026-11-23-dz4-dz5-teslim.md`, TL
kararı `docs/denetim/2026-11-23-tl-karar-dz45-teslim.md`).** TL kararları (2026-11-23): "Anayasaya yaz", "Domain'e izin
ver". §4 katman tablosu: `DOMAIN_CORE`'a `hisar_core.digest` (kanonik JSON ve SHA-256; stdlib `json` / `hashlib`) ve
`hisar_core.json_values` (JSON değer tip daraltıcıları; yalnızca `typing`) girer: ikisi de IO'suz saf yardımcıdır.
Services satırına `SERVICES_CORE_NAMES`: yasaklı `hisar_core.ratelimit`'ten yalnızca saf tip ve sabitler
(`RateBucket`, `PER_MINUTE`, `PER_HOUR`, `PER_DAY`; `DOMAIN_CORE_NAMES` emsali); sayaç işlevleri ve Redis erişimi yasak
kalır. `tests/arch_rules.py` makine kopyası bu metinle hizalanır (`DOMAIN_CORE_NAMES` ve `SERVICES_CORE_NAMES` kopya
listesine yazıldı). Gerekçe: DZ4 adım 6 ve 8 bu izinleri anayasa değişikliği olmadan koda koymuştu (§4 ihlali,
denetmen tasarım kapısında kaçırdığını kaydetti); `json_values` izinli olmadığı için daraltıcı ~17 domain dosyasına
kopyalanmıştı (§1.1 madde 3 / 5). Sonuç: kopyalar silinir, tek kaynak `hisar_core.json_values`.
**Reddedilenler:** (b) yapı değişikliği — `RateBucket` / `PER_*`'ı yasaklı olmayan ayrı saf çekirdek dosyaya taşımak ve
kanonik özet çağrısını domain'den servise çekmek (TL "Anayasaya yaz"ı seçti: iki yardımcı zaten IO'suz, taşıma yalnızca
dosya sınırı için kod oynatır); daraltıcı kopyalarını modül domain'lerinde tutmak (§1.1 madde 3 / 5, S7 kopya kuralıyla
çelişir). **Geri dönüş koşulu:** `hisar_core.ratelimit` modül düzeyinde çalışma anı IO'su ya da IO taşıyan bir içe
aktarma alırsa (bugün `redis` yalnızca `TYPE_CHECKING` altında) `SERVICES_CORE_NAMES` istisnası kalkar ve tip ayrı saf
dosyaya taşınır; `digest` ya da `json_values` stdlib dışı ya da IO taşıyan bir içe aktarma alırsa `DOMAIN_CORE`'dan
çıkar. Değişiklik yine anayasa değişikliğidir (bu ek).

**ADR-094 ek 9 (2026-11-25, BK A1 — `docs/planlar/BK.md` sürüm 5 @ `5d64ba53`, denetmen UYGUN:
`docs/denetim/2026-11-25-bk-v5-tasarim.md`; taslak `docs/planlar/BK-anayasa-A1.md` @ `5d64ba53`, anayasa incelemesi UYGUN:
`docs/denetim/2026-11-25-bk-a1-anayasa-incelemesi.md`).** TL kararları (2026-11-25): K4,
K5 "Hepsi kabul (Önerilen)" (EN2 K10 "Lint kuralı, ayrı iş"). **Karar:**
1. **`!` ve güvensiz tip dönüşümü (ön yüz, ürün kodu):** `@typescript-eslint/no-non-null-assertion` ve tip bilgili
   (`parserOptions.projectService`) `@typescript-eslint/no-unsafe-type-assertion` `error`. Kapsam ürün kodudur; test
   dosyaları (`*.test.*`, `src/test/**`, `e2e/**`) dışarıda (K5).
   - Bugünkü `!` yerleri (17 bildirim, 15 satır, 10 dosya) BK adım 19'da düzeltilir, tabana girmez.
   - Güvensiz tip dönüşümü (ölçüm 109; `lib/sso.ts` düzeltilince 108) ESLint'in kendi toplu bastırma dosyasına yazılır:
     `frontend/eslint-suppressions.json`.
   - Kuralın kendisi `calculateConfigForFile` ile ölçülür: ürün dosyasında `error`, test dosyasında kapalı.
2. **Bastırma dosyası tabandır (§15):** tam eşitliklidir. ESLint 10, artık oluşmayan bastırmada çıkış 2 verir
   (`lib/cli.js`). Sayıyı aşan dosyada bütün iletileri raporlar (`suppressions-service.js`).
   - Dosyaya **yalnızca kuralın açıldığı commit'te** `--suppress-rule` ile yazılır. Sonra yalnızca `--prune-suppressions`
     ile ya da kod düzeltilerek küçülür.
   - Sonradan `--suppress-rule` / `--suppress-all` ile girdi ya da sayı eklemek §15'e göre yeni ihlaldir ve yasaktır.
   - ESLint eklemeyi kendisi engellemez. Bu yüzden dosyanın diff'i yalnızca silme / azaltma olmalıdır; reviewer her
     incelemede, denetmen teslim kapısında `git diff <taban> -- frontend/eslint-suppressions.json` ile bakar.
3. **S17 (kopya blok):** içe aktarma bildirimlerinin (`ts.ImportDeclaration`) satırları pencereye girmez.
   - Bugünkü 4 taban girdisinin hepsi 7 üyeli `@/components/ui/dialog` içe aktarma listesidir; gerçek kopya değil,
     yanlış pozitiftir.
   - Kırmızı örnek iki şeyi ölçer: aynı içe aktarma listesi 3 dosyada → 0 ihlal; gerçek 8 satırlık kopya hâlâ 3 ihlal.
   - Taban girdileri kuralı düzelten commit'te silinir (ADR-098 ek 4 madde 2 b).
Gerekçe: EN2 null kuralının kalan riski: `MAP[alan!]` / `MAP[alan as A]` TS2538'i susturur, alan boşsa `undefined`
döner. Kural bunu derleme yerine lint'te yakalar. S17'de kodu yeniden biçimleyerek atlatmak kuralı görünmez kılardı
(§1.1 madde 5); düzeltme kuraldadır.
Reddedilenler: yalnızca `!` kuralı (`as` inceleme maddesi kalırdı); `consistent-type-assertions: never` (132 taban,
güvenli dönüşümü de yasaklar); kendi sayım kodumuzla `frontend/src/baselines/` tabanı (ESLint'in kendi cırcırı var,
§6); testleri kapsama (37 + 90 yer; testte boş değer testi zaten kırar).
Geri dönüş: typescript-eslint tip bilgili kuralı kaldırır ya da lint süresi CI'da ölçülen bütçeyi (bugün tip bilgisiz
9,8 sn, tip bilgili 12,8 sn) iki katından fazla aşarsa `no-unsafe-type-assertion` inceleme maddesine döner (yeni ek);
ESLint toplu bastırmayı kaldırırsa taban `frontend/src/baselines/`'e taşınır.

**ADR-094 ek 10 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 4 @ `5b70276a`).** TL kararları (2026-11-25): K2
"Sıfırla (Önerilen)", K9 "ADR'de dış sınır istisnası (Önerilen)". **Karar:**
1. **Güvensiz tip dönüşümü tabanı sıfırlanır ve dosya silinir.** `frontend/eslint-suppressions.json`'daki girdiler (107)
   kodla düzeltilir: react-hook-form `useWatch({ control, compute })`, zod şeması, tip yüklemli değer kümesi denetimi
   (`lib/lookup.ts` / `lib/sso.ts` deseni), daraltma. Dosya SON F4e'de silinir ve yeniden yazılmaz; ek 9 madde 2'nin
   "yalnızca küçülür" cümlesi "dosya yok; yeniden yazılmaz (`--suppress-rule` / `--suppress-all` yasak)" olur.
2. **`src/components/ui/**` kural dışı:** `no-unsafe-type-assertion` bu yolda kapalıdır (shadcn üretimi, elle
   düzenlenmez; ön yüz kural testleri de bu yolu dışarıda tutar: `architecture.test.ts:139–146`,
   `test/rules/layers.ts:84`). Yapılandırma `calculateConfigForFile` ile ölçülür: `components/ui` dosyasında kapalı,
   öteki ürün dosyasında `error`.
3. **Dış sınır izin listesi (kuralın parçası, taban değil; §4.2 › Kod standardı):** genel sınırda kaçınılmaz tip
   dönüşümü satır içi
   `// eslint-disable-next-line @typescript-eslint/no-unsafe-type-assertion -- izin (ADR-094 ek 10): <gerekçe>`.
   **Tavan 8**, izinli dosyalar: `src/lib/api-client.ts`, `src/lib/enum-map.ts`, `src/lib/i18n.ts`,
   `src/lib/voice-call/transport.ts`. Liste ve tavan yalnızca küçülür; SON F4b'de ölçülen kesin liste bu ekin
   kapanış notuna yazılır (A2). `src/code-standard.test.ts` sayar: gerekçesiz, etiketsiz, izinli dosya dışında ya da
   tavanı aşan bastırma kırmızı (kırmızı örnekle). `reportUnusedDisableDirectives: 'error'` açık kalır. [Kapanış notu (SON F4e): izinli dosyalar `src/lib/api-client.ts`, `src/lib/enum-map.ts`, `src/lib/voice-call/transport.ts`, izin satırı 3; tavan 3'e iner.]
4. **Yama değildir, çünkü** (K9; §4.2 "taban girdisini izin listesine taşımak §1.1 madde 5 sayılır" cümlesiyle ilişki):
   bu girdiler kuralın görmezden geldiği ihlaller değil, kural tanımının eksik kalan **dış sınır istisnasıdır**. Ek 9
   kuralı açarken, tip bilgisinin derleyiciye dışarıdan geldiği sınırı (HTTP yanıt gövdesinin üretilen tipe bağlandığı
   tek yer `api-client`, derleyicinin denetlediği `enumMap` dönüşümü, i18next kaynak tipi, pipecat RTVI mesaj tipi)
   tanımlamadı; §4.2.10'un arka uçtaki "`Any` yalnızca dış sınırda" istisnasının ön yüz karşılığı yoktu. Bu ek, istisnayı
   kural tanımına ADR ekiyle sonradan yazar. Ayırt edici koşulların hepsi aranır: (i) girdi dış sınırdadır ve izinli
   dosya listesindedir; (ii) kodla düzeltilebilen her taban girdisi düzeltilmiştir (SON F4b–F4e); (iii) girdi başına
   gerekçe yazılıdır; (iv) tavan sabittir, yalnızca küçülür; (v) kırmızı örnek izinli dosya dışındaki dönüşümü
   yakalamaya devam eder. Bu koşullardan birini sağlamayan girdi izin listesine taşınamaz; o taşıma §1.1 madde 5'tir.
Gerekçe: TL kararları; tabanın tamamı kurulu yığınla düzelir, kalan yerler tipin dışarıdan geldiği sınırdır.
Reddedilenler: tabanı yalnızca küçülür bırakmak (TL K2); kalan girdileri yama izni kaydıyla, kaldırma koşullu almak (TL
K9; kaldırılabilecek bir koşulu yok, sınır kalıcıdır); `components/ui`'yi elle düzeltmek (shadcn kuralı); genel sınırda
her yanıtı çalışma anında zod ile doğrulamak (bütün API yanıtları için şema; üretilen tipler varken tekrar).
Geri dönüş: typescript-eslint kuralı kaldırırsa ek 9'un geri dönüşü; tavan aşılması gerekirse yeni ek ve TL; izinli bir
dosyada dış sınır dışı bir dönüşümün izinle bırakıldığı bir teslim bulgusu çıkarsa madde 3–4 yeniden TL'ye gelir.

**ADR-094 ek 11 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 4 @ `5b70276a`).** TL kararı K5 (2026-11-25):
"Hepsi kabul (Önerilen)". **Karar:** ruff `DTZ` (flake8-datetimez; kurulu ruff 0.16.10) `select`'e girer; kapsam
backend, `evals/`, `infra/` (CI ruff kapsamı). Ürün kodunda gün ya da an süreç saatinden alınmaz: kurum günü
`apps/shared/views/days.py` `tenant_today`, UTC gün `datetime.now(UTC).date()`. Taban ve izin listesi yok: SON
hattında bütün yerler (37: ürün 3, test 11, evals 22, infra 1; ayrıca CI kapsamı dışındaki
`catalog/skills/pdf-report/scripts/report.py:108`) düzeltilir, kural düzeltmelerden sonraki commit'te (SON P6) açılır.
Gerekçe: BK'den kalan üç `date.today()` elle bulundu; kural yenisini CI'da yakalar. §4.2 "saat dilimi değişmezi"
kuralının eşi.
Reddedilenler: `git grep` ile elle izleme; yalnızca ürün koduna uygulamak (testler de süreç saatine bağlı gün
üretmesin; `tests/**` ruff kod listesi `test_ruff_baseline.py`'de sınırlı).
Geri dönüş: ruff kuralı kaldırırsa elle inceleme maddesine döner.

---

**ADR-094 ek 8 (2026-11-24, EN2 adım 7a — `docs/planlar/EN2.md` sürüm 3 @ `9f901cfb`, denetmen UYGUN:
`docs/denetim/2026-11-24-en2-v3-tasarim.md`).** TL kararları (2026-11-24): K1 desen `--enum-values` + `enumMap` +
`z.enum(xValues)`, K5 "Kapsamı genişlet", K7 S18 ayrı dosyada. Yeni ön yüz kuralı **S18 — üretilen değer kümesi
tüketimi**:
- **S18a (sonuç denemesi):** `typescript` derleyici API'siyle `tsconfig.app.json` ve `tsconfig.test.json` programları
  kurulur; özel `CompilerHost` iki `*.gen.ts`'i bellekte değiştirir (her çok değerli dize birleşimine ve tek değerli adlı
  şemaya `"zz__"`, `<ad>Values` dizilerine aynısı). Ortaya çıkan her tanı yalnızca bir `enumMap(…)(rows)` çağrısının
  `rows` argümanında olabilir; dışarıdaki her tanı ihlaldir. Biçimden bağımsızdır (`Record`, `satisfies`, `as const` +
  indeksleme, form `z.enum`, dar parametre, elle kopya tip).
  [**kapsam notu (EN2 adım 7c):** "biçimden bağımsız" yalnızca yeni değerde derlemeyi kıran biçimler içindir; yeni
  değerde kırılmayan elle kopya değer listesini S18a görmez (ADR-098 ek 3 kapsam notu). S18a, denemenin değer eklemediği
  `enumMap` çağrısını da ihlal sayar: üretilen `<ad>Values`'a başvuran (yayma dahil) her `enumMap` çağrısının `rows`'unda
  deneme tanı üretmelidir, üretmeyen çağrı ihlaldir; tamamen elle değer dizisiyle kurulan çağrıyı S18a görmez
  (`enum-map.ts` belge yorumundaki "elle liste değil" koşulu inceleme maddesidir). Üretilen dosya eksikse ya da aynı
  adlı dizi iki dosyada farklıysa S18 hata verir (EN2 ba729d60, reviewer düzeltmesi).]
  Taban anahtarı `dosya` + kapsayan tanım adı + tanı kodu.
- **S18b (bekleyen raporu):** her `enumMap(values)<…>({…})` çağrısında değer kümesinde olmayan satır anahtarı
  `it.todo("bekleyen: …")` olarak raporlanır (çıkış 0); teslim kapısında bekleyen 0 ya da planda değer adıyla ve
  gerekçeyle yazılı (K4).
- **Kapsam:** S18a test programını da derler (kaynak commit ölçütü `tsc -b` testleri derler); S18b ve sözdizimsel
  kurallar test dosyalarını `scan.ts` hariç tutmalarıyla dışarıda bırakır.
- **Taban ve boşaltma:** S18 kodu taşınmadan önce tabanla açılır (`frontend/src/baselines/s18-enum-trial.json`, adım 6);
  taban yalnızca küçülür ve EN2 3a–3f'te boşalır (§15 madde 32). Kural ihlalli örnekle kırmızıyı da ölçer.
- **Süre:** tam `tsc -b` ≈ 13 sn; S18 ayrı `frontend/src/enum-maps.test.ts`'te açık zaman aşımıyla (yerelde ve CI'da
  ölçülür), `code-standard.test.ts` hızlı koşusu bozulmaz.
- **Test dosyasındaki bekleyen satır:** test dosyalarındaki `enumMap` çağrılarının bekleyen satırı S18b'de raporlanmaz;
  enum değeri kaldıran plan bunu kaldırma denemesinin iş listesine yazar (EN2 › Sıra kuralları, kaldırma adımı 3) ve
  teslim kapısı o listeyi denetler.
- **Karar 6 ile ilişki:** ADR-094 karar 6'daki ön yüz kural aralığı S1–S18, denetleyenler `code-standard.test.ts` +
  `enum-maps.test.ts` olarak okunur (§4.1 son cümlesi de iki dosyayı sayar).
Gerekçe: ADR-098 ek 2 düzeltme 2'nin geri dönüş koşulu ("ön yüzde üretilen enum'a anahtarlı eşlemeler tek bir desene
bağlanır ve yeni değer derlemeyi kırmadan eklenebilir hâle gelirse kalem listeden çıkar") ancak yeni değerin kırabileceği
tek yerin `enumMap` satırı olduğu makineyle ölçülürse sağlanır; S18a bu ölçümdür, S18b fazla (bekleyen) satırı görünür
tutar.
Reddedilenler: sözdizimsel kural (EN2 sürüm 1; `as const` / form / parametre kaçtı); kuralı `code-standard.test.ts`
içine koymak (her koşu yavaşlar); yalnızca teslimde koşan betik (mekanik koruma zayıflar, K7); tip düzeyli
`enumMap<E,V>` (form ve süzgeç çalışma anında değer listesi ister, K1); bayrak yerine elle değer listeleri (yeni elle
kopya, K1). Geri dönüş: openapi-typescript `--enum-values` kalkarsa ya da derleyici API'si değişirse S18a yeniden
tasarlanır (anayasa değişikliği).

## ADR-095 — Hata kodu kuralı: 502 / 503 / 504, değişiklik notu, dış API duyurusu boşluğu (DZ4, 2026-11-23)

**Durum:** kabul (TL: "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."; TL kararları
2026-11-22: K1, K8). Plan: `docs/planlar/DZ4.md` adım 2, §A, §H (sürüm 18 @ `210f71fc`, denetmen UYGUN:
`docs/denetim/2026-11-23-dz4-v18-tasarim.md`). Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-backend.md`
(kod standardı 2; bulgu 3, 10). Kod DZ4 adım 2–3 ile gelir; anayasa metni (§17 satır 12) DZ4 adım 0'da.

**Bağlam.** Aynı hata kodu farklı yerlerde farklı HTTP durumu taşıyordu (`queue_unavailable` 502 / 503,
`api_bridge_unavailable`, `browser_unavailable` "409 / 502", `sandbox_unavailable` 503 iken öbür "ulaşılamadı"
kodları 502); docs/03 kendi içinde çelişiyordu; `gateway_unavailable` 9, `identity_unavailable` 7 yerde tanımlıydı.
Kod ya da durum değiştiğinde bunun nerede duyurulacağı yazılı değildi; B8 yalnızca modül sözleşmelerini düzenler.

**Karar.**
1. **Genel kural:** **502** = üst servise ulaşılamadı ya da bozuk yanıt → `<servis>_unavailable`; **503** = özellik
   bu kurulumda kapalı ya da yapılandırılmamış → `<servis>_disabled`; **504** = üst servis zaman aşımı
   (`model_timeout`, `api_timeout`). Her kod tek HTTP durumu taşır (DZ2 S4); iki anlam taşıyan kod ikiye bölünür.
2. **Kod başına karar tablosu** `docs/planlar/DZ4.md` §A (K1). Seçenekli satırlarda TL kararı: (a) görüşme kaydı
   kapalılığı ayrı `call_records_disabled` 503; (b) tarayıcının kurulumda kapalı olması `browser_disabled` 503
   (kurum ayarı `browser_not_configured` 409, ulaşılamama `browser_unavailable` 502); (c) `sandbox_unavailable`
   502; (d) `speech_disabled` 503 / `speech_unavailable` 502; (e) `sso_url_not_public` ayrı kalır (metadata adresi,
   başka kural); (f) yıkıcı işlem reddi mevcut `mcp_destructive_tool_blocked`. Öbür satırlar: `queue_disabled` 503 /
   `queue_unavailable` 502, `api_bridge_disabled` 503 / `api_bridge_unavailable` 502, `watermark_disabled` 503 /
   `watermark_unavailable` 502, `voice_engine_unavailable` 502, `gateway_rejected` sabit 400, `url_not_public` /
   `url_unresolvable` 422 (`mcp_` öneki kalkar), `mcp_identity_mode_mismatch` 409, `assistant_not_found` tek ad.
3. **Çekirdek katalog sınırı:** `hisar_core/errors.py` yalnızca birden çok modülün paylaştığı altyapı kodlarını taşır
   (`gateway_unavailable`, `model_timeout`, `identity_unavailable`, `url_not_public` …); modüle özgü kod modülde kalır
   (B6). İç servis aktarımı tek `relay` kuralıyla (§B), LiteLLM eşlemesi tek işlevle (§C).
4. **Değişiklik notu:** docs/03 `## Hata biçimi` altında `### Hata kodu değişiklikleri` alt bölümü; satır başına
   tarih, eski kod / durum, yeni kod / durum ve etkilenen uç. [Bölüm adı ADR-099 ile `### Dış sözleşme değişiklikleri` oldu.]
5. **Dış API duyurusu (K8):** dış HTTP API'de (genel ses / RAG API'si, `/v1/runs`, API anahtarlı istemciler) kod /
   durum değişikliğinin duyurusu ve sürümlenmesi anayasa boşluğudur (§17 satır 12). Geçici uygulama: docs/03 "Hata
   kodu değişiklikleri" bölümü sürüm notu sayılır; dış API'de eski kod için eşanlamlı dönüş tutulmaz. [**ADR-099 ile değişti (2026-11-25, SON):** duyuru, istek / yanıt geçişi ve değer değişiklikleri ADR-099'da; bölüm adı `### Dış sözleşme değişiklikleri`; geçici uygulama kalktı.]

**Reddedilen seçenekler.** Aynı kodu iki durumla bırakmak (S4 ile çelişir; ön yüz iki ayrı eylemi karıştırır, ör.
`errors.ts` "ulaşılamıyor" metni kapalı kurulumda); 503'ü "ulaşılamadı" için de kullanmak (kapalı özelliği yeniden
denemek boşuna; `batch_service.py` `TRANSIENT` kümesinde yalnızca `speech_unavailable` kalır); MCP kimlik kipi
çakışması için genel `conflict` kodu ya da 422 (gövde geçerli, 422 anlamı bozar); çekirdekte bütün kodların kataloğu
(B6, bulgu 10).

**Sonuçlar.** Durumu değişen kodlar ve değişen LiteLLM davranışı (harness'ta 401 / 403 → `chat_model_not_allowed`
403, kalan 4xx sabit 400, 400 içinde bütçe aşımı 429, akış ortası hata `gateway_unavailable`) değişiklik notuna
girer. `tests/test_error_codes.py` docs/03'teki HTTP sütununu da karşılaştırır; bir kodun docs/03'te birden çok
durumla geçmesi test hatasıdır. Yeni ya da yeniden adlanan her kod docs/03 ve `frontend/src/lib/errors.ts`'e girer.
Dış API sürümleme kararı verilince §17 kuralı gereği madde ilgili bölüme taşınır ve geçici uygulama kalkar. [Karar verildi: ADR-099; kural ANAYASA §13 › Uç nokta'da.]

---

## ADR-096 — İş akışı örnekleri (DBOSConfiguredInstance) ve boşaltarak dağıtım (DZ4, 2026-11-23)

**Durum:** kabul (TL: "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."; TL kararları
2026-11-22: eski işler için kuyruğu boşaltıp dağıt, K6, K7; "12a bakım penceresi"). Plan: `docs/planlar/DZ4.md`
adım 9, §H (sürüm 18 @ `210f71fc`, denetmen UYGUN: `docs/denetim/2026-11-23-dz4-v18-tasarim.md`; mekanizmanın
ayrıntısı sürüm 3–10 kayıtlarındaki şartlarla). Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-backend.md`
(kod standardı 9; bulgu 1). Kod DZ4 adım 9 ile gelir; anayasa metni (§8 DBOS satırı ve ölçek maddesi) DZ4 adım 0'da.

**Bağlam.** 9 iş akışı dosyası modül düzeyinde `global` + `bind()` kalıbıyla bağımlılık alıyordu (PLW0603).
DBOS'un kendi örnek mekanizması `DBOSConfiguredInstance`'tır; ama DBOS kurtarma ve kuyruktan almada örneği yalnızca
`config_name` doluysa ekler (`dbos/_core.py:1284-1300`) ve bugünkü `ENQUEUED`, `DELAYED`, `PENDING` satırlarında bu
alan NULL. `DBOS.patch_async` bunu çözmez, çünkü satır iş akışı gövdesine hiç girmez.

**Karar.**
1. **Açık adlar ve örnekler:** her sınıf `@DBOS.dbos_class(class_name=<sahibin sözleşmesindeki sabit>)` alır,
   `DBOSConfiguredInstance`'tan türer, `config_name = durable.INSTANCE_NAME` (`"default"`); süreç başına sınıf başına
   tek örnek. İş akışları bugünkü `name=`'i, adımlar `@DBOS.step(name=...)` ile bugünkü kayıtlı adını korur.
   Örnekler bağlamada `durable.launch(..., instances=(...))`'tan önce kurulur, bağımlılığını kurucuda alır.
2. **Üretici tarafı:** `Job` / `Jobs` / `Subscription` portu değişmez (B5). Sahibin sözleşmesi `WORKFLOW_CLASSES`
   (iş akışı adı → DBOS sınıf adı) yayımlar; `DbosJobs.enqueue` `class_name` ve `instance_name` ekler, eşlemede
   olmayan adda `LookupError` verir.
3. **Boşaltarak dağıtım:** kuyruktaki satırın çözümlenmesini değiştiren değişiklik (sınıf / örnek adı, kuyruk ya da
   iş akışı adı) `patch_async` ile yapılamaz; kuyruk boşaltılarak dağıtılır. `infra/host/drain-required` işaret
   dosyası `PREV..HEAD`'de değişince `PLAN_DRAIN=1` (`update.sh --drain` elle; `--clean`'de atlanır). Sıra: Çekirdek
   (`make up`) → Kuyruk boşaltma → Bakım penceresi → göçler → kasa → `make up-app` → zamanlamalar. Boşaltma:
   `dc stop traefik`; yeni backend imajından tek seferlik konteynerde `jobs drain` (`DBOSClient`): zamanlamaları
   `pause_schedule` ile duraklatıp `infra/.drain-state.json`'a yazar, işçiler süren işleri bitirir,
   `list_workflows_async(status=["ENQUEUED", "PENDING", "DELAYED"])` boş dönünce güncelleme sürer.
   `JOBS_DRAIN_TIMEOUT_S = 1800` (K7) dolarsa kalan işler (girdisiz) listelenir, zamanlamalar sürdürülür, Traefik
   açılır, betik hiçbir uygulama servisi değişmeden `exit 1` ile durur; operatör pencere dışında yeniden dener.
   Hata dalı `trap 'drain_restore'` (paylaşılan `hisar-backend:local` etiketi tek kayıttaki eski imaj kimliğine,
   Traefik ve zamanlamalar geri).
4. **Bakım penceresi** (`infra/host/maintenance-required`, `PLAN_MAINTENANCE`; `PLAN_DRAIN=1` pencereyi de açar):
   ön derlemeden sonra bütün uygulama servisleri durur, pencere içinde yedek → göç → `bao-bootstrap` → `make up-app`
   → Traefik. Hata dalları `tag_restore` / `drain_restore` / `maintenance_restore` (servisler kapalı tutulur, Traefik
   ve zamanlamalar açılmaz). `infra/.drain-state.json` iki yolun ortak kaydıdır; başta varsa betik durur
   (`--resume-drain-state`). DZ5 12a yalnızca bu mekanizmayı kullanır.
5. **Aynı boşaltmalı dağıtıma bağlanan adlar:** kuyruk adları `<modül>.<iş>` (K6, ör. `harness.runs`,
   `voice.batch`); `EVAL_WORKFLOW` `"studio.eval"` → `"evaluation.eval"`. DBOS uygulama adları değişmez.

**Reddedilen seçenekler.** `DBOS.patch_async` (eski satırın `config_name` sorununu çözmez); gecikmeli işi iptal edip
yeniden kuyruğa koymak (iş kimliği deterministik, durum satırı modülde; K7); iki aşamalı dağıtım (önce komut, sonra
dönüşüm); boşaltmadan sonra Traefik'i `make up-app` içinde açmak (eski konteynerler yenilenmeden dış giriş açılabilir;
denetmen sürüm 5 kaydı); üretim kodunda DBOS'un iç kayıt defterine (`_registry.instance_info_map`) dayanmak.

**Sonuçlar.** PLW0603 tabanı boşalır. Gece penceresini bekleyen `DELAYED` toplu ses işi ya da uzun dayanıklı
uykudaki webhook varken drain'li güncelleme durur. Süren iş akışları pencerede kesilir, açılışta yeni kodla
kurtarılır. Testler: `tests/db/test_recovery.py` (örnekte kurtarma; eski biçimli satırın kurtarılamadığı),
`tests/test_workflow_wiring.py` (eksik eşleme), `tests/test_update_plan.py` (sıra, işaret dosyaları, hata dalları,
durum dosyası). Belge: docs/08 › Dağıtım akışı / Geri alma, docs/16 "Sürüm yükseltme".

---

## ADR-097 — Modül iç düzeni: `repositories/` yok, depolar `adapters/pg_*`; logger adı `hisar.<alan>` (DZ4, 2026-11-23)

**Durum:** kabul (TL: "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."; TL kararı
2026-11-22: K5). Plan: `docs/planlar/DZ4.md` §0.1, adım 10, §H (sürüm 18 @ `210f71fc`, denetmen UYGUN:
`docs/denetim/2026-11-23-dz4-v18-tasarim.md`). Kaynak: `docs/denetim/2026-11-22-duzenli-kod-standardi-backend.md`
(kod standardı 11). Anayasa metni (§4, §4.3) DZ4 adım 0'da; logger kuralının kodu ve AST testi DZ4 adım 10'da.

**Bağlam.** Anayasa §4 modül iskeletinde `repositories/` dizini ve katman tablosunda `adapters/`, `repositories/`
satırı yazıyordu; kodda böyle bir dizin yok, 76 depo dosyası `adapters/` altında `pg_*.py` olarak duruyor. Logger
adı yazılı değildi: 85 yerde `"hisar.<alan>"`, 9 yerde `getLogger(__name__)`.

**Karar.**
1. **§4 metni koda uyar (K5):** dizin ağacındaki `repositories/` satırı kalkar; katman tablosunda satır "`adapters/`
   (Postgres depoları dahil: `pg_*.py`, modül başına Unit of Work)" olur; `workflows/` satırındaki "repositories"
   "adapters (bağlamadan enjekte edilen ya da DBOS transaction oturumundan kurulan, modülün kendi Postgres deposu; TL
   2026-11-23)" olur. Aynı tutarlılıkla `services` / `api` yasaklarındaki
   "repository" ve `apps/` alt katman tablosundaki `repositories` atfı düşer. Depo adları adım 10'daki S11 kuralına
   uyar (`Db*` → `Pg*`).
2. **Logger adı (§4.3):** `hisar.<alan>` (ör. `hisar.agent`, `hisar.jobs`); `getLogger(__name__)` kullanılmaz. AST
   testi denetler; kural ve test DZ4 adım 10 ile yürürlüğe girer (9 `getLogger(__name__)` aynı adımda geçer).

**Reddedilen seçenekler.** 76 depo dosyasını `repositories/` dizinine taşımak (değer katmaz; K5); logger adını
`__name__`'e çevirmek (85 yerde `hisar.<alan>`, 9 yerde `__name__`; çoğunluk biçimi kural olur).

**Sonuçlar.** Ürün kodu değişmez (madde 1); `tests/arch_rules.py` `APPS_LAYERS` zaten `repositories`'i izin listesinde
taşımıyor. Testlerdeki ölü `.repositories` önekleri adım 10'da silinir. `workflows/` kendi Postgres deposunu DBOS transaction
oturumundan kurabilir (`knowledge/workflows/ingest.py`; TL 2026-11-23). Logger kuralı adım 10'da AST testiyle sabitlenir. Geri dönüş: depolar ayrı katmana ayrılmak istenirse
anayasa değişikliği ve bu ADR'ye ek.

---

## ADR-098 — Mühendislik ekibi yapısı: 14 ajan, önyüklemeli ortak skill'ler (AS, 2026-11-23)

**Durum:** kabul (TL: "13 artı dış api rolü agentları oluştur, kod örnekleri ve standartlarla birlikte"; TL kararları
2026-11-23: "Ortak bilgi skill olsun", "AS'den sonra ayrı plan", "Talimat düzeyinde kalsın", "Evet, onay yetkisi").
Plan: `docs/planlar/AS.md` sürüm 5 @ `3a69dc09` (denetmen UYGUN: `docs/denetim/2026-11-23-as-v5-tasarim.md`; sürüm 3 ve 4
ŞARTLI UYGUN: `-as-v3-tasarim.md`, `-as-v4-tasarim.md`).

**Bağlam.** §11'de 9 ajan rolü vardı; platform 11 modül, 11 süreç, ayrı imajlar, k3s sandbox kümesi, GPU sunucusu ve
izleme yığını taşıyor. `voice`, `marketplace` ve dış API sahipsizdi. Rol dosyaları ince (~40–90 satır) idi: yasakları
söylüyor, doğru yazımı, ortak yardımcıyı, kapı komutlarını ve dersleri söylemiyordu; DZ1–DZ5'in ~200 commit'lik düzen
düzeltmesi büyük ölçüde bu boşluktan doğdu. Altı skill bir rolün asıl bilgisini taşıyor ama ajanlara bağlı değildi.

**Karar.**
1. **14 ajan** (§11 tablosu): `auditor`, `planner`, `platform-engineer`, `public-api-engineer`, `agent-engineer`,
   `integrations-engineer`, `rag-engineer`, `voice-engineer`, `frontend-engineer`, `devops`, `security`,
   `test-engineer`, `ai-quality`, `reviewer`. Kaldırılan adlar: `backend`, `ai-engineer`, `frontend`.
2. **Ortak bilgi önyüklemeli skill'lerde:** `team-workflow` (sahiplik matrisi, akış, görev özeti ve rapor biçimi,
   paralel çalışma ve göç başı, kayıt ve trailer), `multi-tenancy`, `backend-gates`, `frontend-gates`,
   `review-format`; ajan dosyasının `skills:` alanı içeriği ajan açılırken bağlama yükler (Claude Code alt ajan
   belgesi). Role özgü altı skill (`new-endpoint`, `multi-tenant-query`, `portal-screen`, `chunking-strategy`,
   `evaluation-set`, `setup`) ajan dosyalarına ya da ortak skill'e katılır ve silinir.
3. **Ajan dosyası şablonu:** sahiplik ve sınır, yazmadan önce (kapı, ortak yardımcı, yığının API'si), standartlar ve
   örnekler (depodan, satır numarasız çapa: dosyada tek geçen alıntı ya da `dosya::Sembol`), alan bilgisi, rapor.
4. **Dış API sahipliği** router nesnesi ve şema düzeyinde; karışık dosya modül sahibinin, dış yüzey
   `public-api-engineer` onayına tabi (§11 Yetki). §17 satır 12'nin sahibi `public-api-engineer`.
5. **Bağımsızlık** adıyla genişler (`planner`, `security`, `test-engineer`); E2E bakımı `ai-quality`'den
   `test-engineer`'a geçer; denetmen kaydını yönetici (ana oturum) aynen yazar (§10 › Kayıt).
6. **Araç kısıtı:** makinece yalnızca araç adı (`tools`); inceleyen roller yazma aracı olmadan; yol düzeyi sınırlar
   talimatta.
7. **Eskime koruması:** `backend/tests/test_agent_docs.py` — yol, örnek çapası, içe aktarma, kapı komutları,
   sahiplik matrisi, önyükleme, kırık skill atfı.

**Reddedilenler.** Yalnızca mevcut 9 rolü yeniden yazmak (AS sürüm 1; platformun büyümesini karşılamıyor). 20 ajan (AS
sürüm 2; devir maliyeti, yanlış yönlendirme ve eskime ajan sayısıyla artar — `architect`, `api-engineer`,
`data-engineer`, `ui-engineer`, `sre`, `build-fixer`, `doc-writer` birleştirildi). Skill'leri tamamen silmek (ortak
bilgi `skills:` önyüklemesiyle "oku" talimatından güçlü). `docs/ekip.md` ortak belgesi (statü boşluğu; `.claude/skills/`
anayasa düzeyinde korunur). Yol kısıtı için kendi `PreToolUse` hook'umuz (TL "Talimat düzeyinde kalsın"). ECC'yi
(github.com/affaan-m/ECC) kurmak, hook ya da betiğini almak; yalnızca rol ayrımı, dosya düzeni, araç kısıtı ve inceleme
biçimi fikir olarak alındı. Dil başına inceleyiciler (tek yığın).

**Sonuçlar.** Ana oturum yöneticidir: işi sahip ajana verir, kod yazmaz. Her ajan açılışta ortak skill'leri bağlamında
bulur. Rol ya da skill dosyasındaki eski yol, kayan örnek ya da yığın dışı içe aktarma CI'da kırmızıdır. Deneme turu AS
teslim kapısından sonra ayrı plan (`AS-D`).

**Geri dönüş koşulu.** Bir alan sık hata ya da yoğun iş çıkarırsa (göç, tasarım sistemi, izleme) o alan için ayrı ajan
açılır; bir ajan AS-D deneme turunda ve ilk üç işinde boş kalırsa komşu rolle birleştirilir. Claude Code `skills:`
önyüklemesini kaldırırsa ortak bilgi ajan dosyalarına taşınır. Her değişiklik anayasa değişikliğidir (bu ADR'nin eki).

**ADR-098 ek 1 (2026-11-24, RM tasarım kapısı anayasa boşluğu — `docs/denetim/2026-11-24-rm-tasarim.md`; anayasa
incelemesi ŞARTLI UYGUN `docs/denetim/2026-11-24-k9-anayasa-incelemesi.md`, şartları bu metinde).** TL kararı (2026-11-24):
"Evet, kalıcı kural (Önerilen)". Bazı dosyalar testler gereği kaynağı değiştiren commit'te olmak zorunda ama başka sahibin
yolunda. **Karar:** kaynağa bağlı dosyaların kapalı listesi — yalnızca `frontend/src/lib/{openapi.json,ops-openapi.json,api-types.gen.ts,ops-api-types.gen.ts}`, docs/03'ün üretilen bölümleri, `infra/limits.toml`'da yeni kısıt anahtarı satırı ve taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, ruff `noqa` tabanı) kodu düzeltilen ihlalin satırını silme ya da §15 madde 32'ye göre taşıma; mevcut değer kümesine (enum) yeni değer eklendiğinde ön yüzde o üretilen tipe anahtarlı eşlemelerin (`Record<Enum, …>`) yeni değer satırları ve bu satırların getirdiği çeviri anahtarlarının `frontend/src/locales/en/*.json` karşılıkları (ADR-098 ek 2) [**ek 3 ile daraldı:** bu kalem ADR-098 ek 3 madde 1 ile listeden çıktı; geçerli liste ek 3'tedir.] — kaynağı değiştiren sahibin commit'ine
girer; dosyanın sahibi danışılandır; commit iletisinde her biri için `Bağlı dosya: <yol> (sahip: <rol>, danışıldı)`
satırı. Listeye ekleme ADR ekidir. ANAYASA §11 madde 1'e istisna atfı, `team-workflow` › Paralel çalışma'ya liste,
`auditor.md` teslim kapısı madde 10'a istisna koşulu yazıldı; `devops.md` ve `platform-engineer.md`'deki çelişen ifadeler
bu kurala çekildi. **Reddedilenler:** her planda ayrı TL kararı (emsal birikir, tutarsızlık); açık uçlu "üretilen
dosyalar" sınıfı (genişlemeye açık); "kuralla belirlenen sahip" (üretilen dosyanın sahibini değişikliğe göre kaydırmak —
matrisin yol başına tek sahip ilkesini ve eskime testindeki matris denetimini bulanıklaştırır). **Geri dönüş:** üretilen
dosyalar commit dışı (derleme adımı) olursa ya da taban mekanizması değişirse ilgili kalem listeden çıkar.

**ADR-098 ek 2 (2026-11-24, RM teslim kapısı anayasa boşluğu — `docs/denetim/2026-11-24-rm-teslim.md`; düzeltme 1–3 ile güncellendi, ek 3 ile daraldı; geçerli ölçüt düzeltmelerde ve ek 3'te).** TL kararı
(2026-11-24): "Şema önce isteğe bağlı (Önerilen)". Kaynağa bağlı dosya kuralı (ek 1) üretilen tipi kaynağın sahibine
verir; üretilen tip başka sahibin kodunu derleme dışı bırakınca (RM: zorunlu `retrieval_mode`, ön yüz adım 1–7 kırmızı)
kurala uygun çıkış yoktu. **Karar:** şemaya eklenen alan, tüketicisi ayrı adımda ve başka sahipteyse ilk adımda isteğe
bağlı çıkar; tüketici uyumundan sonra gerekirse ayrı adımda daraltılır. `planner` iş bölümü ve `team-workflow` Paralel
çalışma bölümüne yazıldı. **Reddedilenler:** tüketici uyumunu kapalı listeye eklemek (sahiplik istisnası genişler);
iki sahipli tek commit sıralaması (devir maliyeti, sahiplik bulanıklaşır). **Geri dönüş:** şema üretimi tüketiciyle tek
derleme adımına alınırsa kural kalkar.

**ADR-098 ek 2 düzeltme (2026-11-24, anayasa incelemesi ŞARTLI UYGUN `docs/denetim/2026-11-24-ek2-anayasa-incelemesi.md`,
şartları bu metinde).** Ek 2'nin "OpenAPI'de zorunlu olmaz" ölçütü RM kırığını önleyemezdi: `retrieval_mode` OpenAPI'de
zaten isteğe bağlıydı; openapi-typescript 7.13.0'ın `--default-non-nullable` varsayılanı `true` olduğundan (openapi-ts.dev
CLI belgesi: "Treat schema objects with default values as non-nullable") varsayılan değerli alan üretilen TS tipinde
zorunlu çıktı. **Düzeltilmiş karar (genel ilke):** kaynak adımı başka sahipli tüketicinin derlemesini kırmayacak biçimde
sıralanır; ölçüt kaynak adımın commit'inde ön yüz `tsc -b` yeşil. Durumlar: yeni alan → varsayılan değersiz
`T | None = None` (üretilen tipte `?:`), daraltma ayrı adım ya da planda gerekçeli "daraltılmayacak" notu; mevcut alana
yeni enum değeri → önce tüketici uyumu; kaldırma / yeniden adlandırma / daraltma → önce tüketici, sonra sözleşme (§7.9).
[**ek 3 ile daraldı:** enum değeri için yeni değer iki adım (önce ön yüz satırı ve çeviri, sonra kaynak), kaldırma üç
adım (değişmez başvurular → kaynak → satır ve çeviri); alan kaldırma, tip daraltma ve yeniden adlandırma için bu cümle
geçerli.]
Dış şemada daraltma `public-api-engineer` onayı ve docs/03 duyurusu ister. Mekanik koruma: `backend-gates` üretilen tip
değişince ön yüz `tsc -b` koşturur; `auditor` tasarım kapısı madde 11. Üreticinin `--default-non-nullable` ayarını
değiştirmek bu ekin konusu değil (ayrı devops / frontend kararı).

**ADR-098 ek 2 düzeltme 2 (2026-11-24, anayasa incelemesi 2. tur ŞARTLI UYGUN `docs/denetim/2026-11-24-ek2-anayasa-incelemesi-2.md`).**
TL kararı (2026-11-24): "Aynı commit'te uyum (Önerilen)". Mevcut değer kümesine (enum) yeni değer eklenmesinde "önce
tüketici" uygulanamıyor: ön yüzdeki `Record<ÜretilenEnum, …>` eşlemesi tür henüz yeni değeri içermezken yeni anahtarı
reddeder (TS2353), içerince eksik anahtarı reddeder (TS2741) — denetmen denemesiyle gösterildi. **Karar:** bu tek durumda
ön yüzde o üretilen tipe anahtarlı eşlemelerin yeni değer satırları kaynak commit'ine girer; ek 1'in kapalı listesine bu
kalem eklendi (`team-workflow` ve ek 1 metni aynı), commit iletisinde `Bağlı dosya:` satırı, danışılan `frontend-engineer`.
Yeniden adlandırma "ekle (yeni alan kuralı) → tüketici geçer → eski adı kaldır" olarak ayrışır. **Reddedilenler:**
eşlemeleri bilinmeyen değere dayanıklı yapmak (derleme zamanı bütünlük denetimi gevşer, yeni değer sessizce yedekle
görünür, §4.2.6); her seferinde TL'ye sormak (emsal birikir). **Geri dönüş:** ön yüzde üretilen enum'a anahtarlı eşlemeler
tek bir desene bağlanır ve yeni değer derlemeyi kırmadan eklenebilir hâle gelirse kalem listeden çıkar.
[**ek 3 ile daraldı:** geri dönüş koşulu sağlandı (EN2, S18); "yeni değer satırları kaynak commit'ine" kararı ve kapalı
liste kalemi ek 3 madde 1–2 ile geçersiz.]

**ADR-098 ek 2 düzeltme 3 (2026-11-24, anayasa incelemesi 3. tur ŞARTLI UYGUN `docs/denetim/2026-11-24-ek2-anayasa-incelemesi-3.md`).**
TL'nin "Aynı commit'te uyum" kararının kapsamı: yeni enum değerinin `Record` eşleme satırı yeni çeviri anahtarı getirir;
`frontend/src/i18n-keys.test.ts` İngilizce karşılığını ister (ADR-023). Ek 1 kapalı listesindeki kalem bu satırların
`frontend/src/locales/en/*.json` karşılıklarını da kapsar (liste ek 1 metninde ve `team-workflow`'da aynı; ek 1'in listesi
ek 2 düzeltme 2 ve 3 ile genişledi). Ölçüt: kaynak adımın commit'inde ön yüz `npx tsc -b --noEmit` ve
`npx vitest run src/i18n-keys.test.ts` yeşil (`backend-gates`, `planner`, `auditor` madde 11).
[**ek 3 ile daraldı:** kalemin çeviri kapsamı kalemle birlikte çıktı; ölçüt ek 3 madde 2'de `enum-maps.test.ts` ile
genişledi.]

**ADR-098 ek 3 (2026-11-24, EN2 adım 7b — `docs/planlar/EN2.md` sürüm 6 @ `ff679b3a` (adım 3h dahil), denetmen
UYGUN; taslak `docs/planlar/EN2-anayasa-7b.md`; anayasa incelemesi ŞARTLI UYGUN
`docs/denetim/2026-11-24-en2-7b-anayasa-incelemesi.md`, şartları bu metinde).** TL kararları (2026-11-24): K1 desen `--enum-values` + `enumMap` +
`z.enum(xValues)`, K4 teslimde bekleyen 0, K5 "Kapsamı genişlet", K9 "Yardımcı null satırı istemesin", K10 "Lint kuralı,
ayrı iş". Ek 2 düzeltme 2'nin geri dönüş koşulu sağlandı; kapalı liste daralır ve enum değeri ekleme / kaldırma sırası
yazılır. **Karar:**
1. **Kapalı listeden kalem çıkar:** ek 1 listesindeki "mevcut değer kümesine (enum) yeni değer eklendiğinde ön yüzde o
   üretilen tipe anahtarlı eşlemelerin (`Record<Enum, …>`) yeni değer satırları ve bu satırların getirdiği çeviri
   anahtarlarının `frontend/src/locales/en/*.json` karşılıkları" kalemi (ek 2 düzeltme 2 ve 3) listeden çıkar. Kaynağa
   bağlı dosyalar yeniden yalnızca üretilen dosyalar, docs/03 üretilen bölümleri, yeni kısıt anahtarı satırı ve taban
   silme / taşımadır.
2. **Yeni enum değeri (iki adım, aynı aşama):** (1) frontend-engineer `enumMap` satırını ve `locales/en` karşılığını
   yazar (satır fazla sayılır, S18b'de bekleyen); (2) kaynağın sahibi değeri ekler, kaynak commit'inde ön yüz yalnızca
   üretilen dosyaları içerir. Ölçüt her iki commit'te ön yüz `npx tsc -b --noEmit` ve
   `npx vitest run src/i18n-keys.test.ts src/enum-maps.test.ts` yeşil.
3. **Enum değeri kaldırma (üç adım, aynı aşama):** (1) tüketici değerin harita dışı değişmez başvurularını kaldırır
   (karşılaştırma, `case`, varsayılan, test fikstürü, alt küme süzgecindeki ad; değer tipte durduğu için yeşil); iş
   listesi plan zamanında `npm run enum-trial -- --remove <Şema>=<değer>` ile çıkar ve plana yazılır; (2) kaynağın
   sahibi değeri kaldırır (harita satırı bekleyen olur; değer `<ad>Values`'tan düştüğü için form ve seçenek listelerinden
   kendiliğinden kalkar); (3) tüketici `enumMap` satırını ve kullanılmayan çevirisini siler (test dosyalarındaki
   `enumMap` satırları S18b ve `enum-trial` tarafından raporlanmaz; plan zamanında `git grep -n "enumMap(<ad>Values" -- 'frontend/src/**/*.test.*'` (depo kökünden) ile bulunur, kaldırma iş listesine adım 3 kalemi olarak yazılır). Aynı sunucu kümesi api ve ops üretilen
   dosyalarını birlikte besler; araç ikisini birlikte daraltır.
4. **Teslim kapısı:** S18b bekleyen 0, ya da her bekleyen planda değer adıyla ve gerekçeyle yazılı (K4).
5. **B1 kapanır:** EN2'de bulunan "enum değeri eklemenin ve kaldırmanın kurala uygun yolu yok" boşluğu madde 2 ve 3 ile
   kapanır;
   EN2 süresince geçerli ara önlem (enum değeri ekleyen ya da kaldıran her plan TL'ye sorulur, K6) bu ekle kalkar.
Ek 2 düzeltmedeki "kaldırma / yeniden adlandırma / daraltma → önce tüketici, sonra sözleşme" ilkesi alan kaldırma, tip
daraltma ve yeniden adlandırma için geçerli kalır; enum değeri için madde 3'e daralır. §7.9 ile uyum: geriye uyum
tüketicinin üreticiden geniş olmasıdır — eklemede tüketici önce genişler, kaldırmada tüketici önce değişmez başvuruyu
bırakır, üretici sonra daralır. Harita satırı en son silinir, çünkü değer kümede durdukça satır zorunludur; kaynak
değeri kaldırınca satır bekleyen olur ve bekleyen satır çalışma anında haritaya girmez. Eski değerin veride kalması
kaynağın göç / veri dönüşümü işidir (§7.9).
**Gerekçe:** ek 2 düzeltme 2'nin geri dönüş koşulu ("ön yüzde üretilen enum'a anahtarlı eşlemeler tek bir desene
bağlanır ve yeni değer derlemeyi kırmadan eklenebilir hâle gelirse kalem listeden çıkar") sağlandı. Tek desen: `enumMap`
/ `z.enum(xValues)` / `nonNullValues` (ADR-094 ek 8, S18). Kanıt: (a) S18a sonuç denemesi — her üretilen kümeye bellekte
değer eklenince `tsconfig.app.json` ve `tsconfig.test.json` programlarında `enumMap` satırı dışında tanı yok; taban HEAD
8002faa8'de silindi; HEAD 2265b183'te 0 ihlal, 0 bekleyen; (b) kanıt denemesi (`docs/planlar/EN2-anayasa-7b.md` § 0; adım 3h
ve düzeltmesinden sonra HEAD `2265b183`'te yeniden koşuldu — (A) `tsc -b` 2 yalnızca `enumMap` satırlarında, vitest 0; (B) 0 / 0, 2 bekleyen; (C) 0 / 0; kaldırma 1 / 2 / 3 her biri 0 / 0): `Role`
(`as const` haritası ve test fikstürü) ve `RetrievalMode` (form) eklemesinde (B) önce ön yüz ve (C) ardından kaynak
commit'lerinde `tsc -b` 0 ve vitest 0; `DocumentStatus` kaldırmasında üç adımın her birinde `tsc -b` 0 ve vitest 0, adım 1
atlanınca kırmızı (`TS2367`).
[**kapsam notu (EN2 adım 7c):** S18a yalnızca yeni değerde derlemeyi kıran tüketiciyi ölçer. Yeni değerde
derlemeyi kırmayan elle kopya değer listeleri (değişmez dizi, ikili üçlü ifade) S18a'nın dışındadır. EN2 3i'deki yedi
yeri üretilen diziye (`<ad>Values`) ya da `Exclude` alt kümesine çekti; kalan bilinen elle kopyalar (`ROLES`,
`CollectionAccess`) EN2 › İleride'de. Ek 3'ün kararı (kalem çıkışı, sıra kuralları) değişmez; yeni elle kopya için
kural adayı EN2 › İleride'dedir. Geri dönüş koşulundaki "S18a dışına çıkan tüketici deseni" yeni değerde derlemeyi
kıran desendir; derlemeyi kırmayan elle kopya kaynak commit'ini kırmadığı için kalemin geri dönüşünü gerektirmez.]
**Reddedilenler:** kalemi tutmak (desen yerindeyken sahiplik istisnası gereksiz kalır, ek 1'in "dar liste" amacına
aykırı); eşlemeleri bilinmeyen değere dayanıklı yapmak (ek 2 düzeltme 2'de reddedildi, §4.2.6); `Partial` + testte
bekleyen (EN2 sürüm 1; sessiz yedek ya da kırmızı kaynak commit'i); kaldırmada "önce kaynak" iki adım (EN2 sürüm 1;
harita dışı değişmez başvurular kırılır, ölçüldü); her enum değişikliğinde TL'ye sormak (emsal birikir).
**Geri dönüş:** S18a kaldırılır ya da openapi-typescript `--enum-values` ile değer dizisi üretimi kalkarsa (ADR-094 ek 8
geri dönüşü), ya da üretilen enum'a bağlı bir tüketici deseni S18a dışına çıkarsa, kalem ek 2 düzeltme 2 biçimiyle listeye
geri döner (yeni ADR eki).

**ADR-098 ek 4 (2026-11-25, BK A1 — `docs/planlar/BK.md` sürüm 5 @ `5d64ba53`, denetmen UYGUN:
`docs/denetim/2026-11-25-bk-v5-tasarim.md`; taslak `docs/planlar/BK-anayasa-A1.md` @ `5d64ba53`, anayasa incelemesi UYGUN:
`docs/denetim/2026-11-25-bk-a1-anayasa-incelemesi.md`).** TL kararları (2026-11-25):
K1 "Hepsi kabul (Önerilen)", K16 "test-engineer (Önerilen)". **Karar:**
1. **Sahiplik matrisi:**
   - (a) `backend/apps/shared` → platform-engineer, danışılan ilgili modül sahibi. Satır, dizinin doğduğu commit'te
     (BK adım 3) matrise girer: `test_agent_docs` hem yolun var olmasını hem `backend/apps/*`'in sahipli olmasını
     ister.
   - (b) `backend/pyproject.toml` → platform-engineer. Bağımlılık değişikliği TL onayıyla (§6, §8);
     `[tool.pyright] strict` yol satırı madde 2 a'ya göre.
   - (c) `backend/tests/contracts/{conftest,world,deletion_support}.py` → test-engineer (ortak sözleşme fikstürü ve
     desen; `backend/tests/contracts/<m>` modül sahibinde kalır).
2. **Kaynağa bağlı dosyalar kapalı listesine iki kalem:**
   - (a) **`backend/pyproject.toml` `[tool.pyright] strict` listesinde, strict listesine alınan, taşınan ya da
     bölünen dosyanın yol satırı.** Bu kalem yalnızca listeye ekleme ya da yolun yeni adına değiştirilmesi içindir.
     Listeden çıkarma (bir yolu standart kipe düşürme) gevşetmedir ve bu kaleme girmez; ADR eki ister (§15). Gerekçe:
     yeni ya da taşınan dosya strict listede yolu olmadan standart kipe düşer ve
     `tests/test_type_checking.py::test_every_file_is_standard_baseline_or_strict` kırılır. Satır kaynağın commit'inde
     olmak zorundadır.
   - (b) **Taban dosyalarında (`backend/tests/baselines/*`, `frontend/src/baselines/*`, `frontend/eslint-suppressions.json`,
     ruff `noqa` tabanı) kural düzeltmesiyle kalkan (yanlış pozitif) taban satırının silinmesi.** Kuralı düzelten
     sahibin commit'ine girer; tabanın tam eşitlik denetimi aynı commit'i zorunlu kılar. Dört koşulun hepsi aranır:
     - (i) kural düzeltmesi önceden ADR ekiyle ve TL onayıyla kabul edilmiştir (kural kapsamı değişikliği anayasa
       değişikliğidir; §4.2 › Kod standardı);
     - (ii) silinen her satırın kodu o commit'te değişmez, satırı yalnızca kural değişikliği düşürür;
     - (iii) aynı commit'te kuralın kırmızı örneği gerçek ihlali hâlâ yakalar;
     - (iv) commit iletisinde her satır için
       `Bağlı dosya: <yol> (sahip: <rol>, danışıldı; kural düzeltmesi: ADR-<n> ek <m>) <öğe>` yazılır. Denetmen teslim kapısında her silinen öğenin bu dört koşulu sağladığına bakar.
3. Mevcut kalemler (ek 1, ek 3) değişmez.
Gerekçe: (a) dosya taşıyan ve bölen her adım pyproject satırına dokunmak zorunda; kapalı listede olmayan yol "yalnızca
kendi yolların" kuralına takılırdı (BK tasarım kaydı bulgu 4). (b) yanlış pozitif satır kod düzeltilmeden kalkar;
mevcut kalem yalnızca "kodu düzeltilen ihlal"i kapsar (BK tasarım kaydı bulgu 6). Satırın ayrı adımda dosya sahibince
silinmesi mümkün değil: tam eşitlik denetimi kural commit'inde kırılır.
**Kapı atlatma riski ve sınırı (b):** Kalem, bir kuralı körleştirip tabanı "yanlış pozitif" diye boşaltmaya yol
açabilir (§1.1 madde 5). Sınırlar:
- kuralın kendisi bu kalemden önce ayrı bir ADR ekiyle onaylanmış olmalı; kalem kural değişikliğini yetkilendirmez,
  yalnızca onun zorunlu sonucunu sahiplik açısından düzenler;
- kodu değişen satır bu kaleme giremez (eski kalem, kodu düzeltilen ihlal);
- kırmızı örnek gerçek ihlali yakalamaya devam etmeli;
- silinen öğeler iletide adıyla yazılır ve teslim kapısında tek tek denetlenir.
Reddedilenler: (a) için her pyproject satırında platform-engineer'a ayrı adım (taşıyan adım kendi commit'inde kırmızı
kalır); (b) için silmeyi dosya sahibine ayrı adım olarak vermek (tam eşitlik yüzünden kural commit'i kırmızı); (b) için
kalemi geniş yazmak ("tabandan satır silme serbest", koşulsuz) — kural körleştirme riski.
Geri dönüş: kalem (b)'nin koşul (i)–(iv) dışında kullanıldığı bir teslim kapısı bulgusu çıkarsa kalem listeden çıkar,
yanlış pozitif silmeleri yeniden ayrı TL onaylı commit'e döner.

**ADR-098 ek 5 (2026-11-25, SON A1 — `docs/planlar/SON.md` sürüm 4 @ `5b70276a`, denetmen: `docs/denetim/2026-11-25-son-v4-tasarim.md`; taslak
`docs/planlar/SON-anayasa.md` sürüm 3 @ `5b70276a`, anayasa incelemesi: `docs/denetim/2026-11-25-son-anayasa-incelemesi-3.md`).** TL kararı (2026-11-25; sözü
`docs/denetim/2026-11-25-tl-karar-son-kapanis.md`): yönetici kapanış kararı ve hat sonu reviewer; BK teslim kaydı
(`docs/denetim/2026-11-25-bk-teslim.md`) bulgu 2. **Karar:**
1. [**ADR-102 ile değişti:** yetki kalıcıdır, plan başına TL kaydı gerekmez; kapsam ve sınırlar ADR-102 madde 2'de.]
   [**ADR-105 ile kaldırıldı:** kayıt dosyası ve `Yönetici kararı:` satırı yok; uygulama seçimi `Keşif:` satırıdır.]
   **Yönetici kapanış kararı (§10'a sınırlı istisna).** TL bir plan için yetkiyi kendi sözüyle bir `docs/denetim/`
   kaydına (`<tarih>-tl-karar-<plan>-<konu>.md`) yazdırırsa yönetici o planın kapsamı içinde **davranışı değiştirmeyen
   kapanış kararlarını** verir. Tanım: planın açıkça adını vermediği iç ad (yardımcı, sınıf, test kurumu kısa adı) ya da
   planın sırasını belirlemediği hat içi sıra; planın kendisinin listelediği eşdeğer seçenekler arasında seçim.
   Sınırlar:
   - (a) plan dışına çıkmayı yetkilendirmez; §10 "Uygulamada plan dışına çıkmak gerekirse durulur" aynen geçerlidir;
   - (b) kapı atlatmaz; denetmen kararını yorumlamaz ya da değiştirmez; ŞARTLI UYGUN / UYGUN DEĞİL'de TL karar verir;
   - (c) şunlar yetkiye **girmez**: dış yüzey (HTTP uç, şema, hata kodu, dış değer), kullanıcıya görünen davranış, veri
     (göç, saklanan değer), bağımlılık ve teknoloji (§6, §8), §6 hazır çözüm seçimi ve "kendi kodumuz" kararı (§1.1
     madde 1), kabul ölçütü ve test planı (§9; daraltma da), sahiplik ve sahiplik istisnaları (dosyayı başka ajana
     vermek, `Bağlı dosya:`, `TL istisnası:`), yama izni, kural kapsamı değişikliği, güvenlik / kiracı sınırı, veto alanı
     (`security`, `ai-quality`), dış sözleşme onayı (`public-api-engineer`), anayasa ya da `.claude` metninde geçen ad
     ve yol, planın sabitlediği ad ve yol;
   - (d) her karar verildiği gün `docs/denetim/<YYYY-AA-GG>-yonetici-karar-<plan>-<konu>.md` kaydına yazılır (konu,
     seçenekler, karar, gerekçe, (c) listesinin hiçbirine girmediğinin gerekçesi) ve TL'ye raporlanır; kararı uygulayan
     her commit iletisinde `Yönetici kararı: docs/denetim/<kayıt>.md` satırı bulunur; TL kararı geri alabilir (yeni
     commit'le); teslim kapısı kayıtları ve ileti atıflarını tek tek denetler;
   - (e) yetki TL'nin kayıtta adını verdiği planla sınırlıdır; başka plana taşınmaz.
2. [**ADR-105 madde 6 ile kaldırıldı:** ara inceleme ve commit başına veto / onay yok; tek kontrol sonda.]
   **Hat sonu toplu reviewer.** Hat: aynı aşamada aynı sahibin sırayla yürüttüğü adımlar. `reviewer` her adım
   commit'ini ayrı değil, hattın son commit'inden sonra hattın commit'lerini birlikte inceler. **Sahipler arası zincir:**
   bir commit başka sahibin adımının girdisiyse (plan sırasında o adım bu commit'ten sonra başlıyorsa) hat o noktada
   kapanır; reviewer o noktaya kadarki commit'leri bağımlı adım başlamadan inceler, bulgu aynı sahibin düzeltme
   commit'iyle kapanır, bağımlı adım ondan sonra başlar. Plan zincir noktalarını adım adım yazar. Veto alanı
   (`security` / `ai-quality`) ve dış yüzey onayı (`public-api-engineer`) commit başına kalır. Teslim kapısı bütün
   hatların ve zincir noktalarının inceleme sonucuna bakar.
3. **Kaynağa bağlı dosyalar kapalı listesine kalem:** `infra/openbao/db-roles.toml`'da `python -m scripts.db_roles toml`'un
   koddan türettiği satırlar — **yalnızca komutun çıktısı**, elle düzenleme yok
   (`tests/test_openbao_config.py::test_db_roles_file_matches_code`). Kaynağı (süreç giriş noktası, import grafiği,
   `scripts/db_roles.py`) değiştiren sahibin commit'ine girer; sahibi devops danışılandır; ileti satırı
   `Bağlı dosya: infra/openbao/db-roles.toml (sahip: devops, danışıldı)`. **Bir sürece modül rolü ekleyen (yetkiyi
   genişleten) satırda** `security` danışılır ve iletide ayrıca `Güvenlik danışması: <rol> (<süreç> += <modül>)`
   yazılır; daraltan satır için security danışması plana bağlıdır.
4. [**ADR-105 madde 7 ile değişti:** TL kararı işin kayıt dosyasında bölümdür; `TL istisnası:` satırı kalır.]
   **`TL istisnası:` ileti satırı.** Kapalı listede olmayan başka sahipli bir dosyaya TL'nin tek seferlik yazılı
   kararıyla dokunulan commit'te `Bağlı dosya:` yerine
   `TL istisnası: <YYYY-AA-GG> — "<TL'nin sözü>" — <yol> (sahip: <rol>, danışıldı; kayıt docs/denetim/<kayıt>.md)`
   yazılır; karar önce `docs/denetim/<tarih>-tl-karar-<plan>-<konu>.md` kaydına yazılır. `Bağlı dosya:` etiketi yalnızca
   kapalı listedeki yollar içindir. Emsal oluşturmaz; aynı tür istisna ikinci kez gerekirse kapalı listeye ADR ekiyle
   girer. ANAYASA §11 madde 1 ve `auditor.md` teslim kapısı madde 10 bu satırı ikinci sahiplik istisnası olarak sayar.
5. **`.claude` yolları (BK K19 kalıcı).** Kodu taşıyan, bölen ya da yeniden adlandıran her commit
   `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md` içindeki ilgili yol, `dosya::Sembol` çapası ve örnek çiti
   atfını aynı commit'te günceller; yalnızca yol değişir, metin değişmez; ileti satırı
   `Anayasa metni: ADR-098 ek 5 madde 5 <dosya>:<satır> <eski yol> → <yeni yol>`. Metin değişikliği ayrı anayasa
   değişikliğidir. (`docs/planlar/BK-anayasa-A1-ek1.md` § 0'daki "BK'de" sınırı kalkar.) ANAYASA §10 › Kapsam bu
   maddeye atıf verir.
Gerekçe: (1) TL'nin süre kararı; kapanış işlerinde TL'ye gelen soruların bir kısmı davranışı değiştirmeyen uygulama
seçimleriydi. Sınırlar §10'un korumak istediğini (kapı, plan, TL'nin dış yüzey, veri, hazır çözüm ve kabul kararı)
yerinde bırakır; kayıt ve ileti atfı teslim kapısının kararları kendisi bulmasını sağlar. (2) Commit başı inceleme aynı
hatta aynı dosyayı tekrar okutuyor; zincir noktasında erken inceleme, bulgunun başka sahibin işine taşınmasını önler.
(3) BK'de iki commit db-roles satırını kapalı liste dışında "Bağlı dosya" diye yazdı (86d1a5f2, 76891fa7); dosya
üretilen tiplerle aynı türdendir; rol genişlemesi güvenlik sınırıdır (§7.2), bu yüzden security danışması. (4) Tek
seferlik kararlar yanlış etikete sığdırıldı.
Reddedilenler: yönetici kararını sınırsız bırakmak (§10'un ilkesini boşaltır); her kapanış kararını TL'ye sormaya devam
(TL kararıyla çelişir); sahipler arası zincirde de yalnızca hat sonu inceleme (bulgu bağımlı işe taşınır); db-roles için
her planda ayrı TL istisnası (emsal birikir); `TL istisnası:` yerine "Bağlı dosya" etiketini genişletmek (kapalı liste
açık uçlu olur).
Geri dönüş: teslim kapısında yönetici kararının madde 1 sınırlarını aştığı ya da kayıt / ileti atfı olmadan uygulandığı
bir bulgu çıkarsa madde 1 askıya alınır ve TL karar verir; reviewer bulgusunun başka sahibin commit'ine taşındığı bir
teslim olursa madde 2 commit başına döner; `db-roles.toml` commit dışı (kurulumda türetilen) olursa madde 3 düşer.

**ADR-098 ek 6 (2026-12-28, AHD, TL onayı ve denetmen görüşü: `docs/denetim/2026-12-28-ahd.md` §15, §16, §25).**
Kaynağa bağlı dosyalar kapalı listesindeki "`infra/limits.toml`'da yeni kısıt anahtarı satırı" kalemi
"`infra/limits.toml`'da yeni ya da kaldırılan kısıt anahtarının satırı" olur. Kaldırmada anahtarı kullanan kod
kalmamış olmalı; satır, katalogdan silen commit'te silinir. Var olan anahtarın değerini değiştirmek kapsam dışıdır,
sahibi devops'tur.

---

## ADR-099 — Dış HTTP API değişiklik kuralı: duyuru, istekte bir sürüm eşanlamlı, yanıtta hemen (SON, 2026-11-25)

Bağlam: §17 satır 12 dış HTTP API'de hata kodu, durum ve değer değişikliğinin duyurusunu ve sürümlenmesini açık
bırakmıştı; ADR-095 madde 5 geçici olarak docs/03 `### Hata kodu değişiklikleri` bölümünü sürüm notu saydı. DZ6 (SON
hattı) dış değerleri değiştiriyor: ses kimliği, duygu, kontrol sonucu, tını, ses etiketi. TL kararları (2026-11-25): K1
"Tek paket geçiş (Önerilen)", K7 "Özetleri de yenile (Önerilen)".
Karar:
1. **Kapsam ("dış"):** API anahtarıyla ya da gömme belirteciyle çağrılan bütün uçlar — genel ses / RAG API'si, `/v1/*`
   (sohbet, koşular, görev tetiği), Agent Protocol, gömülü sohbet (`/embed/v1`, `apps/portal_api/api/views/embed.py`) —
   ve onların hata gövdesi. Portal ve ops-api iç yüzeydir (ön yüz aynı sürümle dağıtılır).
2. **Duyuru:** dış hata kodu, HTTP durumu, değer kümesi ya da alan adı değişikliği docs/03 `### Dış sözleşme
   değişiklikleri` tablosuna satırla yazılır (tarih, eski, yeni, uçlar, geçiş biçimi). Bölüm bugünkü `### Hata kodu
   değişiklikleri` bölümünün yeni adıdır; eski satırlar korunur. Yazan `public-api-engineer`, değişikliğin planında adım
   olarak.
3. **Yanıt tarafı:** yeni değer hemen döner; eski değer için eşanlamlı dönüş tutulmaz (ADR-095 ilkesi).
4. **İstek tarafı:** kaldırılan ya da yeniden adlandırılan istek değeri **bir sürüm** eşanlamlı kabul edilir (tek
   eşleme, sahip modülün domain'inde). Bu geçiş kodudur: ANAYASA §15'e madde olarak, kaldırma koşuluyla ("sunucu bu
   sürümle güncellendikten sonraki ilk plan") kod yazılmadan önce girer. §15'te yazılı olmayan eşanlamlı yamadır (§1.1).
5. **Saklanan veri:** değer değişikliği veriyi göçle yeniden yazar (bakım penceresi, ADR-096; genişlet + dönüştür →
   daralt). Okumada kalıcı eski → yeni eşleme yoktur. **Değişmez kayıt** (ör. `assistant_versions`) yalnızca değerin adı
   değişiyorsa ve **her planda ayrı TL kararıyla** göç içinde tetikleyici kapatılarak yeniden yazılabilir (emsal göç
   0081). O kayda bağlı **bütün** saklı özetler (kaydın kendi parmak izi sütunu, değerlendirme özeti ve taslak kopyası,
   bekleyen dört göz isteklerinin özeti ve donmuş yükü) aynı göçte, yalnızca saklı değer eski veriden hesaplanana tam
   eşitse yeniden hesaplanır; plan bu özetleri plan zamanında ölçüp listeler. **`audit_log` ve öteki iş kanıtı kayıtları
   (denetim kaydı, biten koşunun girdisi / çıktısı) yeniden yazılmaz.**
6. **Biçim değişikliği** (gövde yapısı, zorunlu alan ekleme, uç kaldırma) yol sürümü (`/v2`) ister ve ayrı ADR'dir;
   değer ve ad değişikliği yol sürümü istemez.
7. **Model çıktısı:** modele istenen JSON değerleri İngilizce, talimat metni Türkçe (§4.2.1); değer değişikliği
   `ai-quality` danışmasıyla, kalite ölçümü sunucuda güçlü modelle.
8. **Anayasadaki yeri:** kural §13 › Uç nokta'da; §17 satır 12 kapandı; ADR-095 madde 5 bu ADR ile değişti.
Gerekçe: dış istemcinin kodu bizim dağıtımımızla aynı anda değişmez; istekte bir sürüm tolerans istemciye geçiş süresi
verir, yanıtı hemen değiştirmek iki değer kümesinin birlikte yaşamasını önler. Okumada kalıcı eşleme süresiz geçiş kodu
olurdu. Bağlı özetleri yeniden hesaplamamak kullanıcıya görünen davranışı değiştirirdi ("yayınlanmamış değişiklik",
bayat dört göz isteği; SON tasarım kaydı bulgu 1).
Reddedilenler: istek ve yanıtta eşanlamsız kırıcı değişiklik (istemci aynı gün güncellemek zorunda); okumada süresiz
eşleme; değişmez kayda genel yeniden yazma izni (TL kararı olmadan); her değer değişikliğinde `/v2` (yük orantısız);
sürüm başlığı (`Api-Version`) (bugün tek sürüm yaşıyor, istemci sayısı küçük).
Geri dönüş: dış istemci sözleşmesi (SLA) birden fazla sürümün eşzamanlı yaşamasını isterse sürüm başlığı ya da yol
sürümü için yeni ADR; eşanlamlı sürenin "bir sürüm" yetmediği bir müşteri kaydı olursa madde 4 süresi ADR ekiyle uzar.

**Ek 1 (MY, 2026-12-05): model kataloğu adları.** Plan `docs/planlar/MY.md` (sürüm 2, TL: "Onaylıyorum (Önerilen)";
denetmen UYGUN `docs/denetim/2026-12-06-my-tasarim-2.md`); yaşam döngüsü ADR-026 ekinde (MY).
- Madde 4'ün istekte bir sürüm eşanlamlı kuralı model adlarına uygulanmaz: eski ad başka modeli gösteremez (§7.5).
- Modelden çıkış emeklilikle olur: docs/03 `### Dış sözleşme değişiklikleri` duyurusu, tarihte `model_retired`
  410 ve yerine geçen ad `details[0].issue`'da. Beklemedeki müşteri modeli `model_disabled` 503 döner (ADR-095
  madde 1: kurulumda kapalı). Müşteri modeli olmayan (`customer = false`) model kapalı ya da emekli olsa da
  geçidin bugünkü yanıtını alır.
- Geçidin doğrudan uçları geçidin kendi yanıtını verir.
- Bu ek Q4 planındaki ADR-099 eki taslağının yerine geçer. Q4 sürüm 3 kendi taslağını düşürür ve bu eke başvurur.

Gerekçe: model adı bir yeteneği ve fiyatı adlandırır; eski adın bir sürüm boyunca başka modeli göstermesi
müşteriye haber vermeden farklı kalite ve fiyat vermek olur, adın tek kaynağı da `models.toml`'dur (§7.5). Eski adın
eski modeli göstermeye devam etmesi ise GPU'da çalışmayan model için mümkün değildir (pay sınırı). Açık hata ve
duyuru, müşterinin geçişi kendi zamanında yapmasını sağlar.

Reddedilenler:
- LiteLLM `model_group_alias` ile eski adı yeni modele yönlendirmek (Q4'te TL reddi; ad `models.toml` dışına
  yazılır);
- bir sürüm boyunca eski modeli çalışır tutmak (tek kartta pay sınırı);
- bugünkü `chat_model_not_allowed` 403 (yanıltıcı: anahtarın izni var, model yok);
- emekli ad için 404 (yerine geçen ad verilemez, ad hiç yokmuş gibi görünür);
- beklemedeki model için `model_unavailable` 503 (ADR-095: `_unavailable` = 502, istemci yeniden dener).

Geri dönüş koşulu: geçidin kendisi emekli ya da kapalı ada takım izni denetiminden önce açık hata üretebilir hâle
gelirse (ör. kimlik doğrulamadan önce çalışan kanca ya da dağıtım tarihine göre ret) agent-service denetimi
kaldırılır ve geçidin yanıtına geçilir; TL eski adla yönlendirmeyi isterse ek düşer ve ADR-099 madde 4 model
adlarına da uygulanır (ikisi de anayasa değişikliği).

## ADR-100 — Görüşme sonucu şeması: seçimli, yayın sürümünde tanım, voice'ta JSONB, içeriksiz webhook ve okuma API'si (GS, 2026-11-27)

Bağlam: Sesli asistanlar (memnuniyet anketi, tahsilat hatırlatma) görüşmede kurumun kaydetmek ve kendi sistemine
aktarmak istediği veriyi topluyor. TL (2026-11-27): "sanal asistanların kaydettiği veriyi webhook ile ayrı bir yere store
etmek lazım … Yarın başka bir senaryo geldiğinde memnuniyet gibi bunu da kaydedebilmek lazım"; tasarım sayfası için
"görüşme şeması uygundur. Postgre Jsonb ile planla yapalım. Yalnız burada bu sonucu kaydetmek istediğimizde kullanalım,
her yazışmayı buraya yazmasını istemiyorum. Bunu seçebilmemiz lazım." Plan `docs/planlar/GS.md` sürüm 3 (tasarım kapısı
UYGUN, `docs/denetim/2026-11-27-gs-tasarim-3.md`); TL kararları K2 "Anahtar + koşul", K4 "Kurumun anahtarı yeter",
K7 "Ölçüm sonda", K8 "Ayrı kısıt, 365 gün".
Karar:
1. **Tanım asistanda, kanaldan bağımsız:** sonuç şeması (`outcome`: ad, en çok 20 alan, isteğe bağlı kayıt koşulu)
   asistan tanımının kökündedir ve asistan sürümüyle sürümlenir; ayrı şema tablosu yoktur. Alan türleri platform
   kodudur (tam sayı, seçim, evet/hayır, metin, tarih, tarih-saat, tutar); alanları kurum tanımlar. Yeni senaryo yeni
   şema demektir, göç ya da kod değildir.
2. **Seçimli:** varsayılan kapalı (`enabled = false`); kapalı asistanda analiz istemi ve şeması değişmez, sonuç yazılmaz.
   Kayıt koşulu (`record_when: {field, equals}`) tutmazsa sonuç yazılmaz. Şema bilete **yayın sürümünden** girer.
3. **Çıkarma görüşmeden sonra:** görüşme analiziyle aynı model çağrısında, katı JSON şemasıyla. Konuşma sırasında veri
   yazılmaz. **Kural kodda:** her değer türüne ve kuralına göre platformda denetlenir; durum `ok` · `unanswered` ·
   `invalid` (+ neden); uydurma kayda geçmez. Metin değerleri kurumun koruma kurallarıyla maskelenir.
4. **Saklama Postgres JSONB'de** (`voice_call_outcomes`, voice modülü): görüşme başına bir belge (değerler, durumlar,
   dayanak turlar), RLS + FORCE. Döküm kurumun saklama süresinde silinir, sonuç kalır; sonuç kendi süresinde silinir
   (`voice_call_outcome_retention_days`).
5. **Teslim:** voice, sonuç yazıldığı transaction'da `voice.call_outcome_recorded` olayını yayımlar (B4, yalnızca
   kimlikler); harness kurumun webhook'larına `voice.call.outcome_recorded` teslim eder. **Gövde içeriksizdir** (§7.7):
   yalnızca olay kimliği ve görüşme kimliği. Değerler kurumun API anahtarıyla `/v1/audio/calls/{id}/outcome` ve sayfalı
   `/v1/audio/calls/outcomes` uçlarından okunur (ADR-099 kapsamında dış sözleşme). Portalda görüşme detayı ve CSV.
6. **ADR-048 eki:** harness webhook'u yalnızca çalıştırma olaylarını değil, modül olaylarını (ilki ses) da taşır. Olay
   kaynaklı teslim **tekildir:** teslim kaydı `(kurum, webhook, olay, kaynak anahtarı)` ile bir kez açılır, gövde kimliği
   kaynak anahtarından türetilir; tüketici yeniden denese de ikinci teslim kaydı açılmaz. Teslimin kendisi en az bir
   kezdir (ağ hatasında yeniden denenir): alıcı aynı olayı gövdedeki `id` ile tekilleştirir (docs/03 › Webhook).
7. **Ek (2026-11-27, TL K10 "Yalnız kurum anahtarı (Önerilen)"; security şart 1):** dış okuma uçları yalnızca kurum
   API anahtarını (müşterinin API anahtarları sayfasında oluşturduğu, amaç taşımayan) kabul eder; portalın iç
   anahtarları (sohbet, iş, gömme, görev — amaçlı her anahtar) `forbidden` (403) alır, kurum belirteci ve girdi
   denetiminden önce. Traefik'te önek değil yalnızca iki yol açılır (`docs/denetim/2026-11-27-gs-security-veto*.md`).
   Gerekçe: iç anahtar kişinin oturumuna ya da bir işe bağlıdır ve her üyeye basılır; kurumun bütün görüşme sonuçlarını
   toplu okumak kurumun bilinçli verdiği anahtarla olmalı (en az yetki, §7) — portalda aynı veri yalnızca
   `voice.calls.view` iznindedir. Reddedilen: izinli portal / sohbet anahtarıyla okuma (kişinin belirtecinde
   `voice.calls.view` varsa kabul) — anahtar türüne göre izin dallanması ve kurum belirtecini dış uca taşımak gerekir.
   Geri dönüş: K4 (a) anahtar kapsamı mekanizması gelince yeniden değerlendirilir.
Gerekçe: şemanın asistan sürümünde durması "hangi görüşme hangi alanlarla kaydedildi" sorusunu sürümle yanıtlar; JSONB
belge veritabanının esnekliğini verirken kiracı yalıtımını, işlem bütünlüğünü ve yedeği tek yerde tutar; doğrulamanın
kodda olması modelin yanlış değerini kayda sokmaz; içeriksiz webhook müşteri verisini çıkış hattına koymaz.
Reddedilenler: konuşma sırasında MCP ile yazma (sesli kanalda yazma araçları kapalı, yazma onaylı §7, her tura gecikme,
yarım veri) · ayrı belge veritabanı (§8'de yok; kiracı yalıtımı ve yedek iki yerde) · webhook gövdesinde değer (§7.7) ·
alan başına sütun (her senaryoda göç) · anahtar başına okuma izni (bugün mekanizma yok; İleride, ayrı ADR ve security).
Geri dönüş: sonuç kapatılırsa (`enabled = false`) yeni kayıt oluşmaz; tablo, olay ve uçlar göçle ve kodla kaldırılır;
asistan tanımındaki alan yok sayılır.

---

## ADR-101 — Etki haritası, önce kendi kodumuz, davranışsız taşıma (ET, 2026-11-30)

**Durum:** kabul (TL 2026-11-30: "4 kuralın hepsini işleyelim"). Plan `docs/planlar/ET.md` sürüm 2 @ `2345fa88`; anayasa incelemesi
`docs/denetim/2026-11-30-et-anayasa-2.md` (UYGUN). TL şartı (2026-11-30): "anayasamıza ekleyelim , ancak ana yasada başka bir kural
setimiz ile çelişmesin. ana yasa da daha önemli bir maddeyi ezmesin."

**Bağlam.** Ponytail (github.com/DietrichGebert/ponytail, MIT, `skills/ponytail/SKILL.md` @ `ebd8654c`) karşılaştırması üç
boşluk gösterdi. (1) Değişen, taşınan ya da silinen adın tüketici listesini yalnızca sözleşme (B8) ve üretilen şema
(ADR-098 ek 2 / 3) için istiyorduk. SA2 tasarım kapısı bulgu 3'te (`docs/denetim/2026-11-28-sa2-tasarim.md`)
`run_eval.py` bölmesinin dış tüketicileri planda yoktu. SA adım 4'te (`27e25a63`) iki test toplamada kırıldı ve kırık
ancak hat sonunda görüldü (`04666339`). (2) §6 sırası, zaten yazılmış kendi kodumuza bakmıyordu; ilke yalnızca skill
düzeyindeydi. (3) Davranışsız taşıma yalnızca §15'te, geçiş bağlamında yazılıydı; geçici ve kalıcı yeniden dışa aktarımı
ayıran kural yoktu.

**Karar.**
1. [**ADR-102 madde 4 ile daraldı:** davranış değişikliğinde planda yalnızca sözleşme, dış yüzey, üretilen şema,
   saklanan veri, başka modül ya da süreç ve başka sahipli tüketiciler; çağıran / içe aktaran, test, eval ve belge
   tüketicileri uygulamada zorunlu aranır. Bu maddedeki "Yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a)"
   cümlesi yalnızca planda yazılması zorunlu türler için geçerlidir; öteki tüketiciler ADR-102 madde 2 (A)'dır.]
   [**ADR-105 madde 5 ile değişti:** listede olmayan tüketici keşiftir; riskli alana değiyorsa tetiktir.]
   **Etki haritası (§10).** Var olan bir adın yerini, adını, imzasını ya da davranışını değiştiren ya da onu silen plan,
   her ad için tüketicileri ölçümle listeler (arama komutu ve sonucu). Her tüketicinin güncelleyeni ve adımı, B8 / §7.9
   sırası ya da "değişmez, çünkü …" yazılır. Uygulayan ajan yazmadan önce haritayı güncel HEAD'de yeniden ölçer.
   Listede olmayan tüketici plan dışıdır: durulur. Yönetici kapanış kararına girmez (ADR-098 ek 5 madde 1 a).
   Tüketicinin testleri adımın hedefli testine girer (§9 tablosuna satır). **Hafif yol (TL K2, hız):** yalnızca
   tanımlandığı dosyada kullanılan ad için haritada tek `git grep` satırı yeter (komut ve "yalnızca bu dosya" sonucu).
   Dosya ya da modül taşımada arama kümesine dosya adı ve kaynak / hedef üst dizin öneki de girer (dizin tarayıcıları,
   önek listeleri). Dinamik kurulan ad ve saklanan veri `git grep` ile ölçülemez; bunlar §4.2.12'nin kalıcı ad
   cümlesine ve §7.9 / ADR-096'ya göre planda yazılır. Başka sahipli tüketici ayrı adımdır; kapalı listedeki kaynağa
   bağlı dosya, ADR-098 ek 5 madde 5 `.claude` yolu ve TL istisnası hariç (§11).
2. **§6 madde 0.** Kod yazmadan önce kendi kodumuzda karşılık aranır: sözleşmeler, `hisar_core`, `apps/shared`, ön yüzde
   `lib/` ve `components/shared/`. Yalnızca izinli yoldan bakılır (B2, §4.1 madde 1, B6). Madde 0 yığını ve çerçeveyi
   geçmez: yığının yeteneğini yeniden yazan kod ya da taban listesindeki ihlalli öğe örnek alınmaz (§1.1 madde 1, §6.1
   Ç2). Hazır çözüm notu kendi kodumuzdaki aramayı da yazar. §6 madde 3 "ancak hiçbiri yoksa yeni kendi kodumuz" diye
   eşitlenir.
3. **§4.2 madde 12.** Taşıma davranışsızdır. Hata yönetimi, doğrulama ve davranış korunur. Aynı commit'te yalnızca
   zorunlu sonuçlar ve planın adıyla yazdığı davranışsız temizlik bulunur. Geçici yeniden dışa aktarım yalnızca B8 ara
   adımıdır; kalıcı olanı §1.1 madde 3 sayılır (paketin kendi yüzü ve TL kararı hariç). Kalıcı saklanan ya da süreçler
   arası çözümlenen ad değişiyorsa taşıma davranışsız sayılmaz. §15 son paragrafı bu maddeye atıf verir.
4. **§1 hedef 4 öncelik cümlesi.** "En küçük doğru değişiklik"te ölçüt önce doğruluktur, uç durumlar dahil. Az kod şunları
   hiçbir zaman azaltmaz: modül sınırı, sözleşme, sözleşme testi, §7, §9 ve tüketiciye ulaşma.
5. `.claude/agents/{planner,auditor,reviewer}.md`, `.claude/skills/{team-workflow,review-format,backend-gates,frontend-gates}`
   ve `CLAUDE.md` bu kararlarla aynı commit'te güncellenir. Mühendis rol dosyaları değişmez: `team-workflow` ve gate'ler
   hepsine önyüklü.

**Gerekçe.** Tüketiciyi plan zamanında ölçmek, sahipler arası iş bölümünü ve adım sırasını tasarım kapısında görünür
kılar; kırık hat sonunda değil, adımda yakalanır. Madde 0 ikinci kopyayı önler ve var olan "üçlü kuralı"nı tamamlar.
Davranışsız taşıma, incelemenin taşınan bloğu değişmemiş olarak görmesini (`git diff --color-moved`) ve davranış
değişikliğinin ayrı commit'te tek başına incelenmesini sağlar. Kalıcı ad uyarısının birincil kaynağı:
langgraph-checkpoint 4.3.0 `langgraph/checkpoint/serde/jsonplus.py` sınıfın modül yolunu saklar
(`_msgpack_default`) ve geri okurken izin listesi denetiminden (`_check_allowed`) sonra içe aktarır (`ext_hook`,
`importlib.import_module(tup[0])`). DBOS adı için ADR-096.

**Yürürlük.** A1 commit'iyle. Kural A1'den sonra TL onayı alan plan sürümlerine uygulanır; A1'den önce UYGUN almış
planların tasarım ve teslim kapısında etki haritası ve taşıma maddeleri aranmaz (TL K7).

**Reddedilenler.**
- Ponytail'i eklenti ya da skill olarak kurmak: ikinci kural kaynağı olur; "shortest working diff wins" ve seviyeler
  §1 / §1.1 ile çelişir; ADR-098'deki ECC emsali.
- `shortcut:` yorumuyla kısa yol borcu: §1.1 kısa yolu yalnızca TL izni ve `YAMA(TL izni: <kayıt>)` ile kabul eder.
- Seviyeler (lite / full / ultra): anayasa seviyeli değil.
- "Eşit büyüklükte uç durumda doğru olanı seç" (Ponytail biçimi): boyutu birinci ölçüt yapar. Yerine madde 4.
- "Değer platformun verdiği biçimde": sınırdaki tip daraltmayı ve doğrulamayı zayıflatacak biçimde okunabilir; kalan
  anlamı §4.2.7 karşılıyor (TL K4).
- "Trivial değişiklik teste gerek duymaz": §9'dan zayıf.
- Plan metnini ya da `Taşıma:` ileti satırını makineyle denetlemek: haritanın doğruluğunu ölçmez, kapanmış planlar
  değişmez. Kaçan tüketiciyi CI tam takımı, pyright, `tsc -b` ve `test_evals_import` zaten yakalıyor.
- Tüketici listesi için yeni betik: tek kullanımlık, `git grep` yeterli.

**Geri dönüş.**
- Yürürlükten sonraki üç plan içinde, haritası olan bir planda yine listede olmayan bir tüketici yüzünden hat sonu ya da
  teslim kırığı çıkarsa yeniden değerlendirilir: tüketiciyi AST ile listeleyen bir araç (`tools/`, devops) ya da plan
  denetimi, TL kararıyla.
- Yük: harita üç kez ölçülür (planner, uygulayan ajan, denetmen) ve listede olmayan tüketici 2. adıma döndürür. TL,
  yürürlükten sonraki ilk üç planda yükü açıkça değerlendirir; orantısız bulursa eşik madde 1'de daraltılır, yalnızca
  taşıma / silme / yeniden adlandırma kalır (TL K2 alternatifi).
- Madde 0 bir planda yığın yerine kendi kodumuzun seçilmesine gerekçe olarak kullanılırsa (denetmen bulgusu), madde 0'ın
  metni yeniden yazılır. Her değişiklik bu ADR'nin eki olur.

## ADR-102 — Süreç sadeleştirme: tek sayfa plan, uygulama kararı, teslim notlu UYGUN, etki haritası eşiği (SS, 2026-12-04)

**Durum:** kabul (TL 2026-12-04: "Evet, gönder (Önerilen)"; K1–K3 önerileriyle). Plan `docs/planlar/SS.md` sürüm 2 @ `559b3a53`; taslak
`docs/planlar/SS-anayasa.md`; anayasa incelemesi `docs/denetim/2026-12-04-ss-anayasa-2.md`. TL isteği (2026-12-03): "Döngüler çok
uzun, yapı büyüdüğü için kod kontrolünü kaybetmeyelim ama, denetim olsun yine ama."

**Bağlam.** BG'de 10 plan sürümü ve 10 tasarım turu oldu. 33 commit'in 27'si yalnızca plan ya da kayıttı. Sürümlerin
üçü TL kararıydı. Kalanların çoğu uygulamada çıkan test ya da belge tüketicisiydi ya da yöneticinin genişlettiği
kapsamdı. TL'ye 10 plan onayı ve en az 14 karar sorusu gitti. Sürümü açtıran mekanizma şudur: plana yazılan her satır
planı değiştirir, kararı düşürür (§10). Yönetici kapanış yetkisi (ADR-098 ek 5) plan başınaydı; test planını ve
listede olmayan tüketiciyi dışarıda bırakıyordu. ADR-101 geri dönüş maddesi, ilk üç planda harita yükünün
değerlendirilmesini istiyordu; BG bu değerlendirmedir.

**Karar.**
1. [**ADR-105 madde 2 ile değişti:** plan tek sayfa, uygulama ayrıntısız.]
   **Plan biçimi.** Plan iki bölümdür.
   - Sayfa 1 TL içindir: ne, neden, kapsam dışı, en çok 3 karar sorusu (önerili), kabul ölçütü, adım → sahip, risk.
   - Teknik ek denetmen içindir.
   - Üçten çok karar sorusu planın bölünmesi demektir.
2. [**ADR-105 madde 5 ile kaldırıldı:** (A) / (B) / (C) yerine keşif ve üç tetik; son alt madde (yasaklar) aynen
   kalır.]
   **Uygulamada çıkan değişiklik (§10).** Uygulayan ajan durur, yönetici türü belirler:
   - (A) **Yönetici uygulama kararı.** Kalıcı yetkidir; ADR-098 ek 5 madde 1'in plan başına TL kaydı şartı kalkar.
     Kapsamı:
     - ek 5'in üç türü (iç ad, hat içi sıra, planın listelediği eşdeğer seçenek);
     - planlanan değişikliğin uygulamada bulunan içe aktarma, çağıran, test beklentisi (planlanan davranıştan türeyen),
       belge cümlesi ya da eval betiği tüketicisi;
     - plan metniyle gerçekleşen arasındaki davranışsız fark.

     Kayıt kuralı:
     - Aynı sahibin kendi yolundaki tüketici, commit iletisinde `Tüketici: <yol> — <neden>` satırıyla girer.
     - Başka sahipli tüketici ya da plan metni farkı `docs/denetim/<tarih>-yonetici-karar-<plan>-<konu>.md` kaydıyla
       ve `Yönetici kararı:` satırıyla girer. Bu iş o sahibin adımıdır; sahiplik değişmez.
     - Veto alanı (`security`, `ai-quality`) ve dış yüzey onayı (`public-api-engineer`) commit başına kalır.
     - Bütün kararlar iş sonunda TL'ye tek tabloyla raporlanır; (B) kayıtları aynı tabloda ayrı sütundadır. TL bir
       kararı yeni commit'le geri alabilir.
   - (B) **TL tek soru, plan sürümü yok.** Amaç, iş listesi ve kabul ölçütü aynı kalırken (A)'ya girmeyen konular:
     kullanıcıya görünen metin; kabul ölçütünü ve veto alanındaki eşiği / seti değiştirmeyen ölçüm ayrıntısı; teste
     ekleme. TL'nin sözü
     `<tarih>-tl-karar-<plan>-<konu>.md` kaydına yazılır. Plan değişmez, tasarım kapısı tekrarlanmaz; teslim kapısı
     kaydı denetler.
   - (C) **Yeni plan sürümü, TL onayı ve tasarım kapısı.** Bu türe girenler:
     - amaç ya da iş listesi, kabul ölçütü;
     - kullanıcıya görünen davranış (yalnızca metni (B));
     - dış yüzey (HTTP uç, şema, hata kodu, dış değer);
     - veri, göç ve saklanan ad;
     - güvenlik, kiracı sınırı ve yetki;
     - veto alanında (`security`, `ai-quality`) eşik, set ya da ölçüm tabanı;
     - bağımlılık ve teknoloji (§6, §8), §6 hazır çözüm seçimi ve "kendi kodumuz" kararı;
     - yama izni;
     - sahiplik ve sahiplik istisnaları;
     - kural kapsamı;
     - anayasa ya da `.claude` metninde geçen ad ve yol; planın sabitlediği ad ve yol.
   - Hiçbir tür şunlara izin vermez: test silme ya da atlatma; test beklentisini zayıflatmak (assert kaldırma ya da
     gevşetme, skip / xfail, toleransı genişletme) ya da planlanan testi daraltmak (seviye, kapsam); kabul ölçütünü
     gevşetme; kapı atlatma; denetmen kararını yorumlama. Tür belirsizse (C) geçerlidir.
3. [**ADR-105 madde 4 ile değişti:** ADR-105 madde 5 tetiklerine girmeyen her bulgu not; "tek yol" ölçütü yok.]
   **Teslim notlu UYGUN (§10, §12).**
   - Denetmen, yalnızca madde 2 (A) / (B) türünde kalan bulgularda `KARAR: UYGUN` ve `TESLİM NOTLARI` listesi yazar.
     Ölçüt: notun karşılanması tek yol bırakır; planın davranış, kabul ölçütü, test seviyesi ya da etki haritasının
     zorunlu tür cümlesini değiştirmez. Değiştiriyorsa bulgu (C) türüdür ve karar ŞARTLI UYGUN olur. Örnek notlar:
     eksik test, belge ya da tablo satırı, gerekçe cümlesi.
   - Notları sahip ajan uygulamada karşılar; teslim kapısı her notu tek tek doğrular.
   - (C) türü bulgu ŞARTLI UYGUN ya da UYGUN DEĞİL olur; ŞARTLI UYGUN kod izni değildir (değişmedi).
4. **Etki haritası eşiği (ADR-101 madde 1'i değiştirir).**
   - Taşınan, silinen, adı ya da imzası değişen adın bütün tüketicileri planda yazılır (bugünkü gibi).
   - Davranışı değişen adda planda yalnızca şu tüketiciler yazılır: sözleşme (`contract`), dış yüzey, üretilen şema,
     saklanan veri, başka modül ya da süreç (`apps/`) ve başka sahipli tüketici.
   - Aynı değişikliğin çağıran / içe aktaran, test, eval ve belge tüketicileri uygulamada sahip ajanca `git grep` ile
     zorunlu olarak aranır; testleri adımın hedefli testine girer. Bunlar madde 2 (A)'dır.
   - "Listede olmayan tüketici plan dışıdır" kuralı yalnızca planda yazılması zorunlu olan türler için geçerlidir.
5. [**ADR-105 ile kaldırıldı:** iki tur hedefi ve üçüncü tur sorusu; tasarım kapısı tek tur. Son alt madde (TL
   isteğini aşan öneri) kalır.]
   **Tur, soru ve kapsam.**
   - Hedef plan başına en çok 2 sürüm ve en çok 2 tasarım turudur.
   - Üçüncü tur gerekirse yönetici, turdan önce TL'ye tek soru sorar: böl, daralt ya da devam.
   - Uygulama boyunca TL'ye yalnızca madde 2 (B) / (C) soruları gider. İş sonunda tek özet verilir: yapılan, uygulama
     kararları, açık riskler, ölçüm.
   - Yönetici ve planner, TL isteğini aşan öneriyi plana koymaz; öneri önce TL'ye ayrı soru olarak, maliyetiyle gider.

**Gerekçe.** Kapılar BG'de ve YI'da gerçek hataları yakaladı (BG Ş3, Ş4, Ş9; YI tasarım bulgu 1; BG teslim bulgu 1–2).
Bu yüzden kapı sayısı değişmez; sürüm açtıran küçük konular kayıt yoluna geçer. Kayıt ve ileti satırı sayesinde
teslim kapısı bu kararları kendisi bulur. Etki haritasında kaçan test kırığını CI tam takımı, pyright ve `tsc -b`
yakalar (ADR-101 › Reddedilenler); kıran tür ise planda kalır. TL'nin önündeki soru sayısı azalır, kalan sorular
gerçek karardır.

**Reddedilenler.**
- ŞARTLI UYGUN'u kod izni yapmak: `tl_approval.py` ve anayasa değişir, büyük şart da kodu başlatır.
- Etki haritasını tümüyle kaldırmak: sözleşme ve kalıcı ad kırığı geç görülür (SA dersi).
- Tasarım kapısını küçük işlerde atlamak: §10 "bir satır dahil" ilkesini boşaltır.
- Tur sayısına sert tavan: denetmenin bulgusunu bastırır. Bunun yerine üçüncü turda TL sorusu.
- Bugünkü kural: TL'nin "kayboluyorum" tespitini karşılamaz.

**Geri dönüş.**
- Teslim kapısı, bir uygulama kararının (C) türünde olduğunu bulursa o karar türü (A) listesinden çıkar ve TL'ye
  döner (ek ile).
- Teslim kapısında bir `TESLİM NOTLARI` kalemi karşılanmamış ya da (C) türünde çıkarsa o not türü teslim notundan
  çıkar, ŞARTLI UYGUN'a döner (ek ile).
- Sonraki üç planda hat sonu, teslim ya da CI'da madde 4 yüzünden plan dışında kalan bir sözleşme ya da kalıcı ad
  kırığı çıkarsa madde 4 geri alınır.
- Üç planın sonunda TL ölçümleri değerlendirir: sürüm, tur, soru ve uygulama kararı sayısı.

## ADR-103 — CI kapsamı: parçalı tam takım, belge PR'ında belge testleri (CIH, 2026-12-04)

**Durum:** kabul (TL 2026-12-04: "Evet, atlansın (Önerilen)" / "Actions'ın kendi iş koşulu (Önerilen)" / "Evet, iki
parça (Önerilen)"; sürüm 3: "Devam, sürüm 3 (Önerilen)"). Plan `docs/planlar/CIH.md` sürüm 3 @ `09dd385a`; tasarım ve
anayasa incelemesi `docs/denetim/2026-12-04-cih-tasarim-3.md`.

**Bağlam.** CI 7 dk 20 sn sürüyordu (koşu 47291474255); backend testleri tek süreçte 7 dk 1 sn, ön yüz 3 dk 57 sn.
Yalnızca plan ya da kayıt değişen PR da aynı süreyi bekliyordu.

**Karar.**
1. Backend takımı GitHub Actions matrix ile üç parçada koşar; parçalar `.github/scripts/ci_parts.py` › `PARTS`'ta
   dizin listesiyle, son parça "geri kalan her şey"dir (`--ignore=`). `backend-check` işi her koşuda parçaların
   `--collect-only` kimliklerinin birleşiminin aynı commit'in tam listesine eşit, kesişimin boş olduğunu denetler.
2. Ön yüz testleri vitest'in kendi `--shard` seçeneğiyle iki parçada; tür denetimi, lint, biçim ve üretilen tip
   denetimi ayrı işte.
3. Yalnızca belge değişen PR'da ağır işler (backend parçaları, `backend-check`, ön yüz, servisler, altyapı) atlanır;
   kapı kaydı, güvenlik taraması ve belge testleri koşar. Fark `git diff --name-only BASE...HEAD` (birleşme tabanı);
   boş fark ya da hata tam koşudur. `main`'e her push tam takımdır.
   - Belge: `docs/**`, `.claude/**`, `CLAUDE.md`, `README.md`.
   - Belge sayılmayan: `docs/03-api-sozlesmesi.md`, `docs/demo/**` (testlerce okunur).
   - Belge testleri: `backend/tests/test_agent_docs.py`, `backend/tests/test_modules.py`,
     `backend/tests/test_update_plan.py`, `backend/tests/test_tl_approval_check.py`, `backend/tests/test_ci_parts.py`
     (ADR-103 metnini okuyan eşitlik testi; bu listeyi değiştiren belge PR'ında da koşar),
     `backend/tests/test_english_code.py` (.claude altındaki dosya adlarını denetler; ek 1),
     `backend/tests/test_agent_hooks.py` (.claude/settings.json dosyasını okur; ek 2).

   Bu listeler `ci_parts.py`'de harfiyen aynıdır (`backend/tests/test_ci_parts.py` eşitlik testi); değiştirmek
   anayasa değişikliğidir (`PARTS` hariç).
4. Atlama Actions'ın iş koşuluyla (`needs` + `if`); atlanan iş "Success" raporlar. Her zaman koşan "CI sonucu" işi
   bütün işlerin sonucunu toplar; zorunlu kontrol açılırsa yalnızca ona bağlanır.

**ADR-101 / ADR-102 ile ilişki.** "Kaçan tüketiciyi CI tam takımı yakalar" gerekçesi (ADR-101 › Reddedilenler,
ADR-102 › Gerekçe) kod değişen her PR'da ve `main` push'unda geçerli kalır: kod değişen PR hiçbir testi atlamaz.

**Reddedilenler.**
- İş akışı düzeyi `paths-ignore`: kapı kaydını da atlatır; zorunlu kontrol açılırsa belge PR'ı beklemede kalır.
- `dorny/paths-filter`: yığında yok (§8), yerleşik iş koşulu aynı işi görür.
- pytest-xdist: yığında yok; oturum fikstürlerini (Postgres, DBOS) işçi başına ayırmak ister.
- pytest-split: yığında yok; dizin listesi ve `--collect-only` denetimi yeterli.
- Yalnızca bölme (atlama yok): belge PR'ı ≈ 3 dk beklerdi; TL atlamayı seçti.

**Geri dönüş koşulu.** Belge listesi dışında bir belgeyi okuyan test `main` push'unda kırılırsa belge tanımı ya da
belge testi listesi anayasa değişikliğiyle güncellenir; aynı durum tekrarlarsa belge atlaması kaldırılır (madde 3).

**Ek 1 (2026-12-04, CIH sürüm 4; TL: "Evet, listeye ekle (Önerilen)").** Madde 3 belge testleri listesine
`backend/tests/test_english_code.py` eklendi. Test `.claude` altındaki izlenen dosya adlarını denetler
(`test_file_names_are_english`); plan onu "belge okumuyor" diye listeden çıkarmıştı ve belge PR'ında `.claude`'a
eklenen Türkçe adlı dosya ancak `main` push'unda kırmızı verirdi (hat sonu incelemesi, ORTA). `ci_parts.py` ›
`DOCS_TESTS` aynı değişiklikle güncellendi; eşitlik testi değişmedi. Aynı incelemeyle `test_ci_parts.py`, `ci.yml`
backend matrix `part:` listesinin `sorted(PARTS)`'a eşit olduğunu da denetler (yeniden dengelemede parça sessizce
düşmez).

**Ek 2 (2026-12-14, HG; ADR-105 madde 8).** Madde 3 belge testleri listesine `backend/tests/test_agent_hooks.py`
eklendi: test .claude/settings.json dosyasını okur, belge PR'ında da koşmalıdır. `ci_parts.py` › `DOCS_TESTS` aynı işte
güncellenir; eşitlik testi değişmez.

---

## ADR-104 — Koruma Servisi: guard modülü, Generic Guardrail API, profil + taban, LLM yargıç (KS, 2026-12-09)

**Durum:** kabul (TL 2026-12-09: plan sürüm 2 "Onaylı, denetmene gönder (Önerilen)"; K1 "Müşteri bunu açıp
kapatabilsin asistan özelinde , her kurumun kendi hesabına yazılmalı . Bu şekilde planla"; K2 "Kayıtlı modeli adıyla
seçer (Önerilen)"; K3 "Model düşerse çalışma devam edebilir . Sadece guard modelinin düştüğü uyarı olarak
verilmeli"; sürüm 3 "Onaylı, denetmene gönder (Önerilen)"). Plan `docs/planlar/KS.md` sürüm 3; kararlar
`docs/denetim/2026-12-09-tl-karar-KS-kapsam.md`; tasarım kapısı `docs/denetim/2026-12-09-ks-tasarim.md`,
`docs/denetim/2026-12-09-ks-tasarim-2.md`.

**Bağlam.** Koruma iki parçaydı: kurum başına iki LiteLLM koruyucusu (ADR-019, KR; `LITELLM_MAX_CALLBACKS`
sınırı, uzlaştırıcı, `GuardrailsNotLoaded`) ve boştaki tek ortak anlamsal koruyucu (ADR-025 b', Q4). Asistan başına
koruma, dış koruma API'si ve "metni dene"de anlamsal sonuç yoktu; "metni dene" LiteLLM içerik filtresinin Python
taklidiydi (iki kopya kural motoru). TL: "Guardrails ayrı bir servis olmalı api olarakta", profiller, asistan
özelinde profil, arayüzden seçilen değiştirilebilir model.

**Karar.**
1. Yeni modül **guard** (§2) ve süreç **guard-service** (`apps/guard_service`). Tablolar `guard_profiles`,
   `guard_floors`, `guard_activity`, `guard_model_changes`. Sahip platform-engineer.
2. Geçit: LiteLLM'in Generic Guardrail API'si (çekirdek, MIT), iki genel koruyucu (`default_on: true`):
   `hisar-koruma` (`pre_call` + `post_call`, akışta `incremental_diff` + `stream_holdback_chars`: cümle cümle) ve
   `hisar-koruma-anlam` (`during_call`, girdi anlamı). Kurum başına koruyucu, uzlaştırıcı ve `hisar-anlamsal` kalkar.
3. Tek kural motoru (kendi kodumuz, §6 istisnası; §16 "Ortak koruyucu" satırının öngördüğü): belirlenimci kurallar
   önce, uygulanan engelde yargıca gidilmez; sonra `Judge` portu arkasında LLM yargıç
   (`inference.ChatGateway.complete_json`). Aynı motor geçitte, dış API'de (`/v1/guard/check`, OpenAI uyumlu
   `/v1/moderations`) ve portaldaki Dene'de.
4. Profil (girdi / çıktı kategori eylemleri, KVKK varlıkları, kelime / kalıp, yasak konular, ret cümlesi, izle /
   uygula kipi; yeni profil izle ile başlar), kurum varsayılanı ve kapatılamaz taban (kural başına
   `max(taban, profil)`; taban her kipte uygulanır). Asistan tanımında profil ve "Anlamsal denetim" anahtarı; taban
   anlamsal kategori zorluyorsa anahtar kapatılamaz.
5. Koruma modeli operatör konsolundan, platform geneli, kayıtlı açık müşteri sohbet modelinden seçilir
   (`guard_model_changes`, yalnızca ekleme: operatörün değişiklik kaydı); §7.5'e tek istisna.
6. Maliyet (K1): yargıç çağrısı kurumun LiteLLM takımında üretilen kısa ömürlü, tek modelli `guard-judge`
   anahtarıyla; harcama, bütçe ve hız sınırı kurumun. Döngü, yöneticinin yazdığı anahtar üst verisi
   `opted_out_global_guardrails` ile kırılır. §7.6 değişmez.
7. Erişilemezlik (K3): servis ya da yargıç modeli erişilemezse iki katman da açık-hata (`unreachable_fallback:
   fail_open`, `fail_on_error: false`); uyarı: alarm (`GuardJudgeUnavailable`, `GuardServiceUnreachable`), Koruma
   sayfası ve operatör kartında görünür uyarı, "denetlenmedi" sayacı. Saklama maskesi (`TenantMasking`) süreç içinde
   çalışır, servis düşüşünden etkilenmez.
8. Yönetim geçidi kuralı (sürüm 3): litellm-admin'e guard-service çağıranı eklenir. Korumadan çıkış alanları
   (`opted_out_global_guardrails`, `disable_global_guardrails`) ve `models` yalnızca bu çağıranda, yalnızca
   `purpose = guard-judge`, tek katalog müşteri modeli ve kısa ömürle geçer; portal-api için reddedilir; guard-service
   belirteci başka işlem yapamaz. Portalın eski `/guardrails`, `/policies` serbest yazmaları kalkar.
9. Profil seçiminin güveni (sürüm 3): profil ve anlamsal anahtar yalnızca harness'ın kasada imzaladığı kısa ömürlü
   koruma belirtecinden (`x-hisar-guard-token`; iş belirteci mekanizması, `hisar_core.job_token`) okunur. Müşterinin
   gönderdiği başlık ya da geçersiz belirteç yok sayılır, kurum varsayılanı uygulanır. Takımsız / tanınmayan takımlı
   çağrı (sistem anahtarı) denetlenmeden geçer, sayılmaz (bugünkü davranış).
10. Dış `/v1/guard/check` yargıcı kurum takımındaki anahtarla çağırır: harcama kuruma yazılır, ancak müşterinin
    anahtar düzeyindeki bütçe ve tpm sınırları yargıç çağrısına uygulanmaz (ADR-020 gömme anahtarı emsali).
11. `/v1/completions` (S1, TL): uç açık kalır; girdi ve akışsız çıktı denetlenir, akışlı çıktı denetlenmez (LiteLLM bu
    yolda akış dönüşümü yapmıyor; belgelenmiş sınırlama, docs/03 ve docs/05).
12. Kullanılan profil silinemez (`guard_profile_in_use`, 409).

**Gerekçe.** TL isteği; ADR-019 KR sorunu (kurum başına koruyucu, profil sayısıyla katlanırdı); iki kopya kural
motoru teke iner; geçit tarafında LiteLLM'in kendi mekanizması kullanılır (kaynakta ve deneyle doğrulandı, plan ›
Bugün).

**Reddedilenler.**
- Kurum / profil başına LiteLLM koruyucusu: `MAX_CALLBACKS` sorununu büyütür.
- LiteLLM `llm_as_a_judge`: koruyucu başına sabit ölçüt ve 0–100 puan; kurum / profil başına kategori taşımaz.
- Harness / voice tarafında cümle tamponu: `/v1`'i açıkta bırakır, iki kopya.
- Platform modülünde kalmak: çekirdek büyür, servis bütün platform tablolarına yetkili rolle koşar.
- Yargıcın platform hesabına yazılması + §7.6 istisnası (K1 reddi); kural katmanında kapalı-hata (K3 reddi);
  operatörün rol seçmesi (K2 reddi).
- Profil seçiminde düz başlık (müşteri gönderebilir); `/v1/completions`'ı kapatmak (çalışmayı bozar) ya da akışı
  reddeden kendi süzgecimiz (yama riski).

**§7.13(d) notu.** Dış (frontier) model açıldığında zorunlu maskeleme bu açık-hata yoluna dayanamaz; dış model
kararında kural katmanı kapalı-hata olmalıdır.

**Geri dönüş koşulu.** Servis kaynaklı kesinti ya da gecikme kabul edilemezse, ya da servis düşüşünde maskesiz geçiş
TL'ce kabul edilemez bulunursa, kural katmanı geçide geri alınabilir (`custom_code` emsali). Anlam katmanı ölçümü
(sonraki iş) TL'nin kabul eşiğini sağlamazsa varsayılan profillerde anlamsal kategoriler izle kipinde tutulur.

**Ek 1 — kural kapsamı.** `backend/tests/test_modules.py` modül kümesine `guard`; `PROCESS_MODULES`'e
`apps/guard_service: {guard}`, `apps/portal_api` ve `apps/ops_api` kümelerine `guard` (KS adım 2).

**Ek 2 — araç argümanı ve yama izni (KS, 2026-12-09; kayıt `docs/denetim/2026-12-09-tl-karar-KS-kapsam.md` madde
13–17).**
- Madde 13 ("Engelle (Önerilen)"): akışsız cevaptaki araç argümanında maske eşleşmesinin engele dönmesi; madde 14 ile
  yerini aldı.
- Madde 14 (TL: "Bunu anlamadım, bu bilgiyi maskeleyip geçecek akış ve servis durmaması lazım"): model cevabındaki
  araç çağrısı argümanında maskelenecek veri maskelenir, akış ve görüşme sürer (akışlı ve akışsız). LiteLLM 1.103.4
  Generic Guardrail API cevaptaki araç argümanını dönüştürmediği için (akış: "v1 does not transform streamed tool
  calls"; akışsız: yanıtta `tool_calls` yok) maske agent-service'te guard kural motoruyla (`evaluate_rules`) yapılır:
  - istekteki geçmiş asistan mesajı argümanı geçitte `structured_messages` geri yazımıyla (canlıda doğrulandı; servis
    satır içeriklerini de maskeler);
  - asistan yolunda kendi `AgentMiddleware`'imizin `awrap_tool_call` kancası, araç çalışmadan hemen önce (§6.1 Ç1;
    LangChain `PIIMiddleware` 1.4.4'te araç argümanını araç çalışmadan önce maskelemediği için kullanılmaz). Kural
    alınamazsa (guard-service erişilemez) araç maskesiz çalışır, "denetlenmedi" ve uyarı (madde 7, K3);
  - düz model yolunda (`ChatService._passthrough`, `adapters/litellm.py` akış aktarımı) araç argümanı bekletilip
    maskelenir; metin parçaları beklemez.
- Madde 15 (K4, "İzin veriyorum (Önerilen)"): düz model yolu §1.1 madde 2 yamasıdır, TL yazılı izniyle girer. İzin
  kaydı `docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md`, ANAYASA §15.36, kod işareti `YAMA(TL izni:
  docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md)`; kapsam yalnızca bu yol, yeni kullanım yasak. Kaldırma
  koşulu: LiteLLM cevapta araç argümanı dönüştürmeyi desteklediğinde geçit yoluna taşınır; tarih en geç 2027-03-31
  (madde 17).
- Madde 16 (K5) ve 17 (teyit, "Onaylı, devam (Önerilen)"): araç argümanında ENGEL kuralı eşleşirse o cevabın yerine
  koruma iletisi gösterilir (`content_blocked`), araç çalışmaz; görüşme ve servis sürer, sonraki mesaj normal işlenir.
- `/v1/completions` akışı (madde 11 / S1): ölçüm sonucu **eşdeğer** — bugünkü içerik filtresi de bu yolda akışlı
  çıktıyı denetlemiyordu (adım 7 denemesi); docs/05'e adım 7 belgesiyle girer.

**Ek 3 — araç argümanı maskelenmez, yama kapandı (KS, 2026-12-09; kayıt `docs/denetim/2026-12-09-tl-karar-KS-functions.md`,
plan sürüm 7 @ 11824908, tasarım kaydı `docs/denetim/2026-12-09-ks-tasarim-7.md`).**
- F2 (TL, "Araç argümanı hiç maskelenmesin"): araç çağrısı argümanı hiçbir yolda maskelenmez (asistan yolu, düz model
  geçişi, geçit). Argümana yalnızca ENGEL kuralları geçitte uygulanır (çıktı taraması açık profilde; JSON anahtar ve
  değer yaprakları denetlenir); geçmiş mesajdaki argüman denetlenmez. Ek 2'deki madde 14 (araç argümanı maskesi) ve
  madde 15 (K4 yama izni) kalemleri bu ekle **geçersizdir**; asistan yolundaki `GuardArgs` katmanı ve `/internal/rules`
  zinciri de kalktı (geçitteki ENGEL'in kopyası olurdu).
- Yama kapandı: düz model geçişi tamponu ve `YAMA` işaretleri KS adım 24b'de silindi; ANAYASA §15.36 "Kapandı". İzin
  kaydı değiştirilmez.
- S2 (TL, "Onaylı, sınırlama kabul (Önerilen)"): düz model API'sinde akışlı + araçlı kullanımda ENGEL'e takılan araç
  argümanı müşterinin istemcisine ulaşır, akış sonra `Content blocked` çerçevesiyle kesilir (docs/03); asistan, ses ve
  portal yolunda araç çalışmaz.
- F1 (TL, ADR-099 istisnası): düz geçişte `functions` / `function_call` geçişsiz 422 (`validation_error`); geçidin araç
  argümanı engelini atlatırdı. docs/03 › Dış sözleşme değişiklikleri satırı.

**Ek 4 — girdi kipi iddiası (KSD, 2026-12-10; plan `docs/planlar/KSD.md` sürüm 2 @ d92679e9, tasarım kaydı
`docs/denetim/2026-12-10-ksd-tasarim-3.md`; TL kararı K2 "Bu planda kapat (Önerilen)").** Madde 9'daki imzalı
koruma belirteci, profil ve anlamsal anahtara ek olarak `input` iddiasını taşıyabilir: `judge` (son kullanıcı
metni, istek nasıl biterse bitsin, girdi anlamında yargılanır), `skip` (girdi anlamı koşmaz; kural katmanı her
zaman koşar). İddia yoksa istek kullanıcı iletisiyle bitiyorsa son ileti yargılanır (bugünkü kural). Harness
yalnızca yeni girdinin ilk model turunda `judge` yazar; yönlendirme, özet ve araç turları `skip`. Gerekçe: ön
aramalı asistanlarda kullanıcı mesajı girdi anlamına hiç gitmiyordu, özet isteminin talimat metni kullanıcı girdisi
gibi yargılanıyordu. Reddedilenler: (a) guard'ın her çağrıda son kullanıcı iletisini yargılayıp Redis'te metin
özetiyle tekilleştirmesi — yeni depo yöntemi ve sezgisel seçim (uzun araç döngüsünde son kullanıcı iletisi özet
iletisi olabilir); (c) ön aramayı kullanıcı iletisinin önüne almak — bu koşunun araç çıktıları, ön arama artefaktı ve
kaynak koruması (AKK) etkilenir, RAG davranışı değişir; ayrıca guard'ın işaret tanıyıp notu atlaması (kullanıcı
işareti yazıp yargıçtan kaçar). Geri dönüş koşulu: harness `judge`'ı güvenilir biçimde yazamazsa ya da bileşim
testi veya sunucu kontrolü yeni girdide girdi anlamının atlandığını gösterirse `input` iddiası kaldırılır ve
`ends_with_user` kuralına dönülür (notun son kullanıcı iletisinin önünde durması kalır).

**Ek 5 — koruma belirteci başlığının adı (KSD2, 2026-12-10; plan `docs/planlar/KSD2.md` sürüm 4 @ dd729a95, tasarım
kaydı `docs/denetim/2026-12-10-ksd2-tasarim-2.md`; TL kararı K3 "Başlık adını değiştir (Önerilen)").** Madde 9'daki
imzalı koruma belirtecinin başlık adı `x-hisar-guard-token` yerine `hisar-guard-token` olur. Gerekçe: LiteLLM 1.103.4
(`litellm_enterprise`) adı `x-` ile başlayan her istek başlığını `requester_custom_headers` olarak izleme üst verisine
kopyalıyor ve `langfuse_otel` bu üst veriyi iz özniteliğine yazıyor; belirteç Langfuse izinde görünüyordu. Generic
Guardrail API `extra_headers` adın biçimine bakmadan başlığı koruma servisine iletir; öneksiz ad ize kopyalanmaz (RFC
6648 de `X-` önekini önermiyor). Geçiş: geçit iki adı da iletir, koruma servisi önce yeni adı, yoksa eski adı okur;
eski adın kaldırılması dağıtımdan sonra ayrı iştir (ekle → dağıt → kaldır). Reddedilenler: (b)
`standard_logging_payload_excluded_fields: ["metadata"]` — bütün geri çağırmalara uygulanır, harcama kaydı aynı
`metadata`'yı okur (harcama kaydı riski); (e) araya OTel toplayıcı ve öznitelik süzgeci — yığında yok (§8), yeni
bileşen; (f) `litellm_enterprise`'ı görüntüden çıkarmak — yama. Geri dönüş koşulu: LiteLLM öneksiz başlığı da ize
yazarsa ya da `extra_headers` öneksiz adı iletmezse eski ada dönülmez (sızıntıya dönmek olur); TL'ye seçenek sunulur:
(b) harcama kaydı yerel denemeyle doğrulanarak ya da (e) OTel toplayıcı ve öznitelik süzgeci (yeni bileşen).

**Ek 6 — Yönlendir eylemi, kurumun ret metni ve korumayı kapatma (KYR, 2026-12-10; plan `docs/planlar/KYR.md`;
TL kararları K1 "Profil başına iki metin (Önerilen)", K2 "Engel kutusunda (Önerilen)", K3 "Koruma servisinde
(Önerilen)", kapatma "İkisi de (Önerilen)", K4 "Çalışmaya devam etsin (Önerilen)", K5 "Çalışmaya devam etsin
(Önerilen)").**
1. Yasak konu eylemi `redirect` alabilir (yalnızca girdi tarafı, yalnızca profil; kategori ve taban almaz). Konu
   yakalanınca istek engellenmez. O isteğin ilk sistem iletisinin sonuna kurumun talimatı eklenir (sistem iletisi
   yoksa başa tek sistem iletisi). Kullanıcının metni ve öteki satırlar değişmez, konuşma ortasına satır konmaz.
2. Ekleme geçitte, üçüncü genel koruyucuyla (`hisar-koruma-yonlendir`, `pre_call`, `stage: redirect`,
   `skip_system_message_in_guardrail: false`) ve LiteLLM Generic Guardrail API yanıtının `structured_messages`
   alanıyla (satır sayısı korunarak) yapılır. Profilde girdi yönlendirmesi varsa girdi anlamı bu aşamada, yoksa
   `hisar-koruma-anlam`'da (`during_call`) koşar. Tek yargı kuralı ve Ek 4 değişmez. Bu koruyucunun gördüğü sistem
   iletisi yargılanmaz, sayılmaz, loglanmaz. Koruyucu yargıç anahtarının korumadan çıkış listesindedir.
3. Verilen yönlendirme kararı, yargılanan isteğin ilk sistem iletisinin ve son kullanıcı metninin özetiyle Redis'te
   kısa ömürlü tutulur (metin yok, kullanıcı yok: karar metnin ve profilin işlevidir). Aynı sistem talimatını
   taşıyan araç turlarında talimat yeniden eklenir, yargı ve sayım yapılmaz; yardımcı çağrılar (yönlendirici, kaynak
   denetimi, özet, alt asistan) farklı sistem iletisiyle ıskalar. Ek 4 (a) ile ilişki: Ek 4 (a) "neyin
   yargılanacağını" metin özetiyle tekilleştirmeyi reddetti; burada yargı seçimi (`judge` / `skip`) değişmez, bellek
   yalnızca verilmiş kararı hatırlar, ıska güvenli yöndedir (talimat eklenmez) ve kapsam sistem iletisiyle
   yargılanan isteğe bağlıdır. Yargıç anahtarlı istek bu aşamada hiç işlenmez (anahtar özeti kaydı).
4. Profil iki ret metni taşır (`refusal`: mesaj, `refusal_output`: cevap; boşsa `refusal`). Engelde metin geçit
   engel iletisinin ekinde taşınır (`Content blocked: <ETİKET> (<taraf>): <metin>`). `content_blocked` hatasında
   `message` olur ve `{field: "message", issue: "tenant"}` ayrıntısıyla işaretlenir. LiteLLM uyarı logu ve hata
   izi bu kurum yapılandırma metnini içerir (kullanıcı içeriği değil, §4.3.6). Kurumun metni yalnızca geçidin
   kendi engel yanıtlarından okunur (HTTP 400, akış hata çerçevesi, akışsız `content_filter` bitişli yanıt);
   akıştaki içerik işaretinde (sağlama koruyucusunun sentetik cevabı) metin taşınmaz, çünkü bu yol modelin kendi
   yazdığı cevaptan ayırt edilemez (KYR sürüm 6, TL 2026-12-10 "Yalnız güvenilir yoldan (Önerilen)").
5. Korumayı kapatma. (a) Asistan tanımında "Koruma kapalı" (`guard_enabled: false`, imzalı belirteçte `enabled`
   iddiası): profil kuralları uygulanmaz, kurum tabanı uygulanır. (b) Kurum anahtarı (`guard_floors.protection_off`,
   izin `platform.guardrails.floor`, denetim kaydı `guard.protection_disabled` / `guard.protection_enabled`):
   açıkken geçitteki bütün aşamalar hiçbir şey uygulamaz ve saymaz; taban, kişisel veri maskesi ve yargıç dahil.
   Saklama maskesi, dış koruma API'si ve Dene anahtardan etkilenmez (TL K4, K5).
   (a) için yetki: asistanı düzenleyebilen herkes (`studio.assistants.manage`) o asistan için korumayı kapatabilir,
   ek koruma izni istenmez (TL 2026-12-10, "Asistan yetkisi yeter"). Gerekçe: asistanın sahibi zaten profil seçip
   anlamsal denetimi kapatabiliyor; taban kapalı asistanda da uygulanır; değişiklik `assistant.updated` denetim
   kaydına girer ve asistan listesinde "Koruma kapalı" rozeti görünür.
   ADR-104 madde 4'teki "kapatılamaz taban" yalnızca şu istisnayla daralır: kurum sahibinin
   (`platform.guardrails.floor`) kurum anahtarı (`guard_floors.protection_off`) açıkken taban dahil geçitteki hiçbir
   kural uygulanmaz (TL 2026-12-10, "korumayı istersem komple kapatabilmeliyim"). Profil ve asistan seçimi tabanı yine
   gevşetemez; madde 4'ün geri kalanı aynen geçerlidir.
   Kurum anahtarı §7.13 madde 13'teki zorunlu maskelemeyi kapsamaz; dış (frontier) model kararı bunu ayrıca kurar
   (ADR-104 §7.13(d) notu: dış modelde kural katmanı kapalı-hata, kurum anahtarından bağımsız).
   Takımsız çağrı kuralı ve yargıç anahtarının korumadan çıkışı değişmez.

Gerekçe: TL isteği "Asistan cevap versin ama talimatla biz cevabı yazalım". Sektör emsalleri: Bedrock Guardrails
engel iletisi, NeMo Guardrails konuşma kuralları. Geçitte LiteLLM'in kendi yeteneği kullanıldığı için bütün kanallar
tek yerden kapsanır. Talimatın yeri, sohbet şablonlarının konuşma ortasındaki sistem iletisini reddedebilmesi
yüzünden sistem iletisinin sonu (KSD2 K4 dersi).

Reddedilenler:
- kullanıcı metnini yeniden yazmak (`texts`): kullanıcı metnine dokunur;
- `during_call` aşamasında eklemek: LiteLLM bu aşamada isteği değiştiremez;
- harness ön kontrolü: yalnızca asistan yolu, girdi anlamı iki yolda (TL K3);
- yargılanan kullanıcı satırının önüne ayrı sistem satırı: Qwen ailesi şablonları konuşma ortasındaki sistem
  iletisini reddedebilir, yönlendirme konusu olan profilde istek hata alırdı;
- kullanıcı rolünde ön satır: model kullanıcının sözü sayar, cevaba sızar (KSD2 bulgusu);
- şablon denemesini ön koşul yapıp konuşma ortası satır: model değişince yeniden kırılır;
- araç turunda her çağrıda yeniden yargı (bellek yerine): her araç turunda yargıç maliyeti ve gecikmesi;
- belleği yalnızca metin özetiyle tutmak: yardımcı çağrılara (yönlendirici, kaynak denetimi) talimat sızar, "her
  zaman ara" kipinde kaynak koruması yönlendirilen cevabın yerine sabit cevap koyabilir;
- kurum anahtarını taban kurallarının içinde (`rules` jsonb) tutmak: kural biçimine karışır; platform kurum ayarında
  tutmak: guard kendi tablosunu okumaz olur;
- "Koruma kapalı"yı `guard_profile` özel değeriyle taşımak: profil kimliği alanı dallanır;
- kapatma için ayrı izin: tabanı düzenleyen zaten bütün kuralları boşaltabiliyor, aynı güven düzeyi;
- ret metnini agent-service'in koruma servisinden sorması: ek uç, düz model ve toplu analiz yolu ayrı iş;
- konu başına ret metni: emsalsiz, ekran ağırlaşır (TL K1).

Geri dönüş koşulu:
- talimata uyma sunucu ölçümünde yetersizse ya da yönlendirilen turdaki önbellek kaybı kabul edilemezse yönlendirme
  izle kipinde tutulur ve talimatın yeri ölçümle yeniden değerlendirilir (yeni plan);
- yönlendirme konusu olan profillerde gecikme kabul edilemezse yönlendirme izle kipinde tutulur;
- kurum metninin LiteLLM loguna düşmesi kabul edilemezse metin agent-service'te koruma servisinden okunur
  (reddedilen seçenek);
- kurum anahtarının kötüye kullanımı ya da unutulup açık kalması görülürse süreli kapatma ve operatör uyarısı ayrı
  planla eklenir (kapsam dışı bırakıldı).

**Ek 7 — `/v1/completions` dışarıya kapalı (LHR, 2026-12-20; plan `docs/planlar/LHR.md` sürüm 3 @ f2f5ee0c, kayıt
`docs/denetim/2026-12-20-lhr.md` §3, §8, §12, §13; TL istisnası 2026-12-20, "tamam kapat uygundur.").**
1. Madde 11'deki "uç açık kalır" yalnızca iç ağ için geçerli kalır. `api.*` girişinde `POST /v1/completions` ve
   LiteLLM'in eşdeğer yolları (`/completions`, `/engines/<x>/completions`, `/openai/deployments/<x>/completions`)
   kapalıdır: Traefik öteki kapalı yollarla aynı düz metin 403'ü döner (JSON gövdesi yok, yeni Hisar hata kodu yok).
   Madde 11'in iç ağdaki denetim cümlesi ve Reddedilenler'deki "`/v1/completions`'ı kapatmak (çalışmayı bozar)"
   satırı tarihçe olarak kalır; dış giriş için bu ek geçerlidir. Yerine `POST /v1/chat/completions` (düz model adı,
   `messages`) kullanılır.
2. Ölçüm (yalnız sayı, iki pencere ayrı):
   - harcama kaydı: 65,1 gün (en eski satır 2026-10-16, sistemin ilk günü; kaydın kapsamı sistemin tüm ömrü), kurum
     takımlarının `text_completion` / `atext_completion` toplamı 0;
   - Traefik erişim logu: 6,3 gün (Loki saklama 1 hafta), `api.*` `/v1/completions` isteği 0, 401 dışı istek 0.
3. 90 gün kuralından sapma (public-api şart 1; TL istisnası): kayıt 90 günü kapsamıyor, çünkü sistem 65 gündür
   çalışıyor; 90 gün beklemek kurum kullanımı 0 iken dışarıya açık bir koruma atlatmasını (karışık dizi istemde
   sözlük öğesi girdi denetimine girmeden modele gidebilir; kayıt §3 — bugünkü sağlayıcıda istek 400 ile reddedildi,
   kayıt §15, ama bu sağlayıcının davranışına bağlı) ve biçimsiz istemin hata iletisine düşmesini
   (`main.py:7457`, `prompt=`) o süre açık tutardı. Bu yüzden 30 gün ön duyuru yoktur; duyuru satırı docs/03 › Dış
   sözleşme değişiklikleri'nde "LHR sürümü" tarihiyle (sunucuda `update.sh` günü; gün kayıtta tarihle) yazılır.
   ADR-099 madde 6 istisnası (TL, 2026-12-20, "ADR-099 istisnası uygun."): uç `/v2` olmadan kaldırılır; gerekçe koruma
   atlatması ve kurum kullanımı 0. Ucun dışarıya açık
   kaldığı pencere kayıtta iki tarihle durur (adım 0 koşusu → sunucuda yürürlük günü).
4. İç ağ açık risk: iç ağdan gelen biçimsiz istem `main.py:7457`'de istemi hata iletisine yazar; `prompt=[…]` biçimi
   LiteLLM'in harcama kaydı süzgecinden geçer, harcama kaydında süresiz (saklama ayarı yok), Langfuse'ta kendi saklama
   süresince kalır. Müşteri denetimindeki bileşenlerin (sandbox, MCP ve webhook çıkış vekilleri) geçide erişemediği
   adım 0 kaydındadır (§14); geçmiş kayıtlarda müşteri içeriği taşıyan eşleşme yoktur (§15); öteki iç servislerin hangi biçimi ilettiği ölçülmedi. Kabul TL'de (kayıt §6, §13).

Gerekçe: TL isteği "litellm işi" (LHR); security bulgusu (kayıt §3): uçta dışarıya açık koruma atlatması; ölçüm
sistemin tüm ömründe kurum kullanımı ve dış trafik göstermiyor. Kapatma LiteLLM'e dokunmaz, Traefik yapılandırmasıdır
(yama yok).

Reddedilenler:
- ön çağrı kancası (B: yalnız `str` / `list[str]` istem, öteki biçimler 400) + 30 gün duyuru: kullanım 0 iken geçide
  kendi kodumuzu sokar ve açığı duyuru süresince açık tutar;
- 90 gün dolana kadar bekleyip kapatmak (C): kapsam şartı yalnızca takvimle dolar, ölçüm sonucunu değiştirmez; açık o
  süre boyunca sürer.

Geri dönüş koşulu: kapatma geri alınabilir yapılandırmadır (`infra/traefik/dynamic.yml` satırı), ama şikâyette uç
yeniden açılmaz, çünkü koruma atlatması sürer; kurum `/v1/chat/completions`'a yönlendirilir. Gerçek ihtiyaç
kanıtlanırsa B (kanca) yeni plan sürümü ve tasarım kapısıyla gelir (public-api §8 şart 6 o sürümde aynen geçerli).

**Ek 8 — koruma belirteci izde: LiteLLM günlük kancası (GTI, 2026-12-24; plan `docs/planlar/GTI.md` sürüm 2 @ 9b72e330,
kayıt `docs/denetim/2026-12-18-gti.md`; TL kararları K1 ve K3 2026-12-18 "Günaydın, öneri a uygundur. Diğer şeylerde
uygundur devam et", K2 2026-12-24 "Langfuse'a gitmesin (Önerilen)").** Ek 5'in "öneksiz başlık standart
üst veriye girmez" varsayımı yanlış çıktı. LiteLLM (1.103.4 ve 1.103.11) gelen başlıkları süzgeçten (yalnızca kimlik
başlıkları gizlenir) geçirip `metadata.headers`'a yazar; `requester_metadata` bu üst verinin kopyasıdır ve
`langfuse_otel` onu span'in `metadata` özniteliğine yazar. Belirteç bu yoldan Langfuse'a (ClickHouse, RustFS olay
dosyası) gidiyordu (IM kaydı §10). Ek 5'in geri dönüş koşulu tetiklendi; başlık adı değişmez.
1. Belirteç, geçidin günlük kancasıyla (`CustomLogger.async_logging_hook` / `logging_hook`, LiteLLM'in "loglanan
   kopyayı maskeleme" için belgelediği eklenti noktası) yalnızca loglanan kopyada gizlenir: `hisar-guard-token` ve
   geçiş adı `x-hisar-guard-token`. Gizleme sabit yol listesiyle değil, ada göre ve özyinelemeli yapılır: loglanan
   kopyada `litellm_params.{metadata,litellm_metadata,proxy_server_request}` ve hazır standart günlük yükünün tamamı
   (`requester_custom_headers` dahil); ad eşleşmesi büyük / küçük harf duyarsızdır, değiştirme yazma anında
   kopyalanarak yapılır, değişmeyen dal kopyalanmaz. Kanca kendi hatasında gizlenmemiş kayıt döndürmez: belirteç
   taşıyan ya da okunamayan alanlar atılır; bu da başarısız olursa istek üst verisi boştur ve hazır günlük yükü
   kaldırılır (iz ve harcama satırı kaybolur, bütçeli anahtar 429 alabilir). İki ad loglanan kopyanın bu dallarında
   hiçbir derinlikte kalmaz. Hata LiteLLM'in sır maskesinden geçen günlüğe yazılır. İstek, koruma servisine iletilen
   başlık ve geçidin yanıtı değişmez. Kanca `infra/litellm` altında, geçidin yapılandırma bağlamasıyla yüklenir;
   başlık adları `hisar_core.headers` ile testle eşittir.
2. Kanca yalnızca başarılı isteğin günlük yolunda çağrılır (LiteLLM `litellm_logging.py`, başarı gövdeleri).
3. Hatalı isteğin izi Langfuse'a gönderilmez (`failure_callback`'te `langfuse_otel` yok); hata geçidin JSON günlüğünde
   (Loki) ve LiteLLM harcama kaydında kalır. ADR-005 ekindeki (H16) `langfuse_otel` seçimi yalnızca başarılı istek için
   sürer.
4. Bu ek iki eski kararı daraltır:
   - LHR K5'in (`docs/planlar/LHR.md`) "`failure_callback: langfuse_otel` kalır" yarısı kalkar. Öteki yarısı sürer:
     `disable_error_logs` eklenmez. `redact_messages_in_exceptions` ve `store_prompts_in_spend_logs` kararları da
     değişmez.
   - Ek 7 madde 4'teki iç ağ açık riski Langfuse için kalkar: bu ekten sonra biçimsiz istemin hata iletisi Langfuse'a
     gitmez. Geçidin günlüğünde ve harcama kaydında kalması ve kabulü aynen sürer; ek öncesi
     hata iletili satırlar yerinde durur (Langfuse'ta süre kuralı yok), madde 6 yalnızca belirteç taşıyan izleri kapsar.
5. Geçit yükseltmesinde docs/05 › uyum denemesi `requester_metadata` yolunu, hazır yükü ve kancanın çağrı yerlerini de
   denetler; kanca bir sürümde çalışmazsa ya da çağrı yerleri değişirse yükseltme durur ve TL'ye seçenek sunulur.
6. Sunucuda ek öncesi birikmiş, belirteç taşıyan izler Langfuse'un kendi iz silme yoluyla silinir (K3); ClickHouse'ta
   elle silme yapılmaz. Bu yol RustFS'teki ham `otel/` nesnelerini silmez ve kovada süre kuralı yoktur. TL kararı
   (2026-12-25, "Bırakalım (Önerilen)"): yalnızca bu ekin dağıtımından önceki, süresi dolmuş belirteç taşıyan ham
   nesneler bırakılır; sayısı ve tarih aralığı kayda yazılır, bu nesneler yeniden oynatılmaz. Sonraki nesnelerde ve
   öteki depolarda ölçüt 0 kalır (kayıt §18 (3), §23).

Reddedilenler: LiteLLM ayarı (başlık süzgeci sabit liste; `standard_logging_payload_excluded_fields` üst veriyi
bütünüyle atar, harcama kaydı da okur, hata yolunda çağrılmaz); başlığı kaldırmak ya da üst veriye taşımak (profil,
anlamsal denetim, kip ve "Koruma kapalı" seçimi kalkar); Langfuse tarafında maskeleme (OTEL alımında yok, ham olay
RustFS'e önce düşer); OTel Collector (§8'de yok); hata geri çağırmasında yükü yerinde değiştirmek (geri çağırma
sırasına ve yan etkiye dayanır, belgelenmiş kullanım değil); hata izini Langfuse'ta tutmak (LHR K5; kanca hata yolunda
çağrılmaz, belirteç o izden sızar); belirteç ömrünü kısaltmak (değişmezi düzeltmez, yalnızca
tamamlayıcı). Yama değildir, çünkü kanca bileşenin bu iş için belgelediği mekanizmadır, kaynak değişmez ve istek
yolu etkilenmez; kök neden (genişletilemeyen başlık süzgeci) LiteLLM'e bildirilir (TL izniyle).

Geri dönüş koşulu: bir LiteLLM sürümünde uyum denemesi belirteci loglanan kopyada görürse ya da kanca çağrı yerleri
başarı yolundan çıkarsa o sürüm kullanılmaz; TL'ye koruma belirtecinin yeniden tasarımı (ADR eki) seçenek olarak sunulur.

---

## ADR-105 — Tek akış: tek plan, tek tasarım turu, tek kontrol; ajan hook'ları (HG, 2026-12-14)

**Durum:** kabul (TL 2026-12-14: "Bu ADR son geliştirmeden bağımsız tüm platfromu kapsamalı hook tarafı okey";
"Kritikleri engellesin"; iş başına tek kayıt: "Evet, tek dosya"). Plan `docs/planlar/HG.md` sürüm 5.

**Bağlam.** Platformdaki her iş (kod, test, altyapı, katalog, değerlendirme, alan belgesi) aynı sırayla ilerler: plan,
TL onayı, tasarım kapısı, kod, inceleme, teslim kapısı, push. Bu sıra doğrudur ve kalır. Zamanla sıranın içine,
küçük bir bulguyu yeni plan sürümüne, yeni tasarım turuna, ara incelemeye ya da yeni kayıt dosyasına çeviren kurallar
eklendi. Bu kurallar aynı işe birden çok kez baktırır; denetimin gücünü artırmaz.

**Karar.**
1. **Tek akış.** Hangi iş olursa olsun: plan → TL onayı → tasarım kapısı (tek tur) → kod → tek kontrol (sonda) →
   TL push onayı → CI → birleştirme. İş türüne göre ayrı yol (hafif / tam) yoktur.
2. **Plan tek sayfadır:** amaç, kabul ölçütleri, etki haritası (§10, eşik ADR-102 madde 4), riskli alanlar (güvenlik ve
   yetki, kiracı, veri, dış API, kalite veto alanı: şablon / arama / değerlendirme seti ve eşiği), modül (§2) ve modüller
   arası sözleşme, üretilen ya da dış şema değişikliğinin alan düzeyinde taslağı, adım → sahip ve test seviyesi (§9), en
   çok üç TL sorusu (önerili); varsa hazır çözüm notu (§6) ve yama şüphesi (§1.1). Uygulama ayrıntısı (iç ad, dosya içi yapı, kod ya da test metni) planda yer almaz. Harfiyen metin yalnızca
   işin konusu anayasa, ADR, `.claude` ya da kullanıcıya görünen metinse yazılır ve ayrı ek dosyada durur.
3. **Doğrulama erken yapılır.** Altyapı ya da dış bileşen (imaj, sürüm, model, tarayıcı, dış API, LiteLLM, küme)
   işinde kabul ölçütünü sınayan gerçek denetim ya da derleme plan onayından önce bir kez, oturumun geçici dizininde
   koşulur; çıktısı plana girer. Koşulamıyorsa nedeni ve koşulacağı adım planda yazılır.
4. **Tasarım kapısı tek turdur.** Denetmen bakar; değişiklik §11 veto konusuna dokunuyorsa `security`, dış API'de
   `public-api-engineer`, kalite veto alanında `ai-quality` aynı turda bakar. Kararlar:
   - `UYGUN`: bulgular `TESLİM NOTLARI` olarak kayda yazılır. Plan dosyası değişmez; plan ve notlar birlikte işin
     tanımıdır. Notları sahip ajan karşılar, tek kontrol her notu doğrular.
   - `YENİDEN`: bulgu madde 5'teki üç tetikten birine giriyorsa (tasarımda da aynı liste) ya da plan riskli alanı işaretlememiş ama içeriği §11 veto konusuna veya dış API'ye dokunuyorsa. Yeni plan sürümü, TL onayı, yine tek tur.
   - `UYGUN DEĞİL`: iş durur, TL karar verir.
   Kod yalnızca `UYGUN` kararla yazılır. Tasarım kapısında `ŞARTLI UYGUN` kararı yoktur.
5. **Keşif tur açmaz.** Kod sırasında çıkan her şey (yeni sürüm bulgusu, betik hatası, eksik tüketici, iç ad, sıra,
   kayıt yeri …) planı iptal etmez. Sahip ajan çözer, commit iletisine `Keşif: <ne> — <çözüm>` yazar; keşifler teslimde
   TL'ye tek tabloyla raporlanır. **Yeni tur yalnızca şu üç tetikle açılır:**
   - kabul ölçütü değişir (kullanıcıya görünen davranış; veto alanında eşik, set ya da ölçüm tabanı dahil);
   - kapsam genişler (yeni iş, yeni bağımlılık ya da teknoloji, §6 hazır çözüm seçiminin değişmesi, yama; sahiplik ya da istisnası; mimari / kod standardı kuralının, taban ya da izin listesinin kapsamı);
   - güvenlik ya da yetki, kiracı sınırı, veri (göç, saklanan ad), modüller arası sözleşme, üretilen şema ya da dış API'ye planda olmayan bir dokunuş.
   Tetikte iş durur, TL'ye tek soru gider; TL kabul ederse madde 4'teki `YENİDEN` yolu izlenir. Tür belirsizse
   tetiktir. Hiçbir keşif şunlara izin vermez: testi silmek, atlatmak ya da beklentisini zayıflatmak, planlanan testi
   daraltmak, kabul ölçütünü gevşetmek, kapı atlatmak, denetmen kararını yorumlamak.
6. **Tek kontrol, sonda.** Aşama sonunda, push'tan önce reviewer ve denetmen; değişiklik §11 veto konusuna dokunuyorsa `security` /
   `ai-quality`, dış API'de `public-api-engineer` birlikte bakar. Kod ya da teste ait bulgu aynı kapıda kapanır:
   düzeltme commit'leri atılır, bulguyu veren rol açık bulguları ve düzeltme commit'lerinin diff'inin tamamını okur; düzeltme diff'i açık bulguların dışına çıkıyorsa kapanış verilmez (o değişiklik keşif ya da tetik olarak değerlendirilir); kapı komutları düzeltmeden sonra yeniden koşar ve sonuç aynı bölüme yazılır; karar aynı kayıt
   bölümüne yazılır.
   Teslimdeki `ŞARTLI UYGUN` böylece kapının içinde `UYGUN`'a döner; yeni tur açılmaz. Bulgu bir tetikse madde 5.
   Veto ve dış sözleşme onayı bu iki noktada (tasarım, tek kontrol) verilir; commit başına ayrı onay ve iş ortasında
   ara inceleme yoktur. Push yalnızca `UYGUN` tek kontrolle yapılır.
7. **İş başına tek kayıt dosyası** (`docs/denetim/<tarih>-<iş>.md`). Her kapı kararı ve TL kararı sona numaralı bölüm
   olarak eklenir; önceki bölüm değişmez, değişirse karar düşer. CI (`tl_approval.py`) şunları denetler: kayıt yalnızca
   sona eklenmiştir (kaydın eklendiği commit'ten atıf yapan commit'e kadar her sürüm bir öncekini önek olarak içerir);
   karar kayıttaki son `Tasarım kapısı` bölümünden okunur ve o bölümün ilk iki satırı `PLAN SÜRÜMÜ` (ilk SHA = atıftaki
   SHA) ile `KARAR: UYGUN`'dur. Denetmenin kararı düşürmesi (§12) aynı `PLAN SÜRÜMÜ` ile yeni bir `Tasarım kapısı`
   bölümüdür. Bu kararın yürürlük commit'inin torunu olan commit'te eklenen kayıt bölümlüdür; bölümsüz dosya yalnızca
   öncekilerde tek tasarım bölümüdür.
8. **Ajan hook'ları** (`.claude/settings.json`, betik `.github/scripts/agent_hooks.py`). Engeller: `.env` okuma ya da
   tarama, `git push --force` ve türevleri (`--force-with-lease`, `+refspec`), `git commit --amend`, `git rebase`, `-F` dışı ya da `tl_approval.py --pending`'den geçmeyen
   `git commit`. Geri bildirim: düzenlenen dosyada ruff, prettier, eslint. Alt ajan bitişinde aralık denetimi. Hook
   erken uyarıdır, CI bağlayıcı kalır. `.claude/settings.json` değişikliği anayasa değişikliği gibi işlem görür.
9. **Değişmeyenler.** §7 değişmezleri, `security` ve `ai-quality` vetosu, `public-api-engineer` onayı, kiracı
   izolasyonu, §8 yığın tablosu, "bir satır dahil kapısız kod yok", `TL onayı:` ve `Denetim:` satırları, CI, etki
   haritası, adım başı commit, aynı anda tek aşama kodu, acil durum yolu, düzenli denetim, anayasa değişikliği
   incelemesi. Değişen yalnızca aynı işe kaç kez bakıldığıdır.
   **İstisna (TL 2026-12-14):** `infra/openbao/db-roles.toml`'da rol yetkisini genişleten satır commit başına `security`
   danışması ve `Güvenlik danışması:` satırı ister (ADR-098 ek 5 madde 3); madde 6'daki "commit başına onay yok" buna uygulanmaz.
   **Yürürlük.** Bu karar yürürlük commit'inden sonra TL onayı alan plan sürümlerine uygulanır (ADR-101 emsali).
   İstisna: GGI, TL kararıyla (2026-12-14, "GGI'yi ADR-105 kabul edilene kadar beklet") bu kurallarla kapanır. HG'nin
   kendisi baştan sona önceki kurallarla tamamlanır.
10. **Yürürlükten kaldırılanlar.** Bu karar şunları kaldırır ya da değiştirir (metinler anayasa ve rol dosyalarından
    aynı commit'te silinir): tasarım kapısında `ŞARTLI UYGUN` ve şart sonrası yeniden denetim; `TESLİM NOTLARI`'nın
    "tek yol" ölçütü; ADR-102 madde 2'nin (A) / (B) / (C) ayrımı ve kayıt dosyaları (`yonetici-karar`, `tl-karar`),
    `Yönetici kararı:` ve `Tüketici:` satırları; "planın sabitlediği ad ve yol"un yeni sürüm açması; listede olmayan
    tüketicinin işi durdurması; iki tur hedefi ve üçüncü tur sorusu; teslimde şart sonrası yeni kayıt dosyasıyla
    yeniden teslim; sahipler arası zincirde ara inceleme; veto ve dış sözleşme onayının commit başına verilmesi; her
    kararın ayrı dosyası; kullanıcıya görünen metnin (bugünkü (B) türü) TL'ye önceden sorulması: kullanıcıya görünen
    metin keşif olur, TL onu teslimde görür.
11. **ADR durum dizini.** `docs/adr/README.md`'nin başındaki dizin her ADR'nin durumunu (`geçerli`, `değişti → ADR-x`,
    `atıl`, `süreç → ADR-105`) gösterir; çelişkide ADR metni ve işaret notunun gösterdiği yerine geçen ADR'nin metni
    geçerlidir. Bir ADR'yi değiştiren yeni ADR, eskisinin başlığının altına tek
    satır işaret notu ekler ve dizini aynı commit'te günceller. Eski ADR metinlerinde geçen eski adlar (EN planı) ve
    ölü yollar dizindeki notla karşılanır; karar metinleri değişmez.
12. **Eski kayıtlar.** `docs/denetim/` altındaki eski kayıtlar, açık dal (`claude/ggi`) kapandıktan sonra silinir;
    kod, belge ya da anayasa atfı alan dosyalar kalır. İçerik git geçmişinde durur.

**Gerekçe.** Bir işe ne kadar sık bakıldığı ile ne kadar iyi bakıldığı ayrı şeylerdir; güvence, doğru noktada bir kez
ve eksiksiz bakmaktan gelir. Tasarımda kabul ölçütü, kapsam ve riskli alanlar; sonda ise kodun kendisi denetlenir, bu
iki nokta arasında çıkan küçük konular kaydedilip sonda doğrulanır. Gerçek risk taşıyan değişiklikler (madde 5'teki
üç tetik) yine yeni tura gider. Bilinçli tek gevşeme madde 10'daki kullanıcıya görünen metindir: TL onu önceden değil
teslimde görür. Kayıt tek dosyada
toplanınca hem karar izi korunur hem de kaydın kendisi yeni iş doğurmaz.

**Reddedilenler.**
- Tasarım kapısını küçük işlerde atlamak: "bir satır dahil" ilkesini boşaltır.
- `ŞARTLI UYGUN`'u kod izni yapmak: kabul ölçütünü değiştiren bulgu da kodu başlatırdı; yerine `YENİDEN` ayrımı.
- İşe göre hafif / tam yol: ikinci bir akış ve sınıflama tartışması doğurur; riskli alan işareti aynı işi görür.
- Yalnızca CI'a güvenip tek kontrolü kaldırmak: CI mimari uygunluğu ve kapsamı ölçmez.
- Git `commit-msg` kancası: yerelde atlanabilir (ADR-093); Claude Code hook'u ajan araç çağrısına bağlıdır.

**Geri dönüş koşulu.**
- Kaldırılan bir ara kontrolün yakalayacağı bir hata push'tan sonra (CI ya da sunucuda) çıkarsa o kontrol bu ADR'ye
  ekle geri gelir.
- Bir keşfin sonradan tetik türünde olduğu anlaşılırsa o tür madde 5 tetik listesine ekle girer.
- Tek kayıt dosyası bir karar düşmesini kaçırırsa madde 7 geri alınır, dosya başına karara dönülür.
- Hook kuralı yanlış pozitifle işi engellerse kural TL onaylı `settings.json` commit'iyle kapatılır; CI kalır.
- Sonraki üç işte yönetici tasarım ve teslim turu, kayıt dosyası ve TL sorusu sayısını TL'ye tek tabloyla raporlar.

## ADR-106 — Telefon: Asterisk santrali, chan_websocket ile voice-agent (TEL, 2026-12-15)

**Durum:** kabul (TL: "Yeni 'voice-phone' amacı + onay (Önerilen)").

**Bağlam.** SES planının ADR taslağı (`docs/planlar/SES.md`, "ADR-088 taslağı") santral olarak Asterisk'i öneriyordu,
FreeSWITCH'i reddediyordu. Ancak yürürlükteki ADR-088 metni santrali kapsamıyor. ADR-089, Asterisk'i "S7'de
değerlendirilir" notuyla reddedilenler arasında bıraktı. §8'de santral satırı yok. SES S7'nin ilk dilimi, sesli
asistanı telefondan (önce operatörün deneme dahilisinden) aranabilir yapar. Görüşmenin beyni, STT / TTS'si ve kaydı
tarayıcıdaki görüşmeyle aynı kalır (ADR-089).

**Karar.**
- **Asterisk 22.12.0 (LTS, GPLv2):**
  - Ayrı süreç ve imaj (`infra/asterisk`); resmî kaynaktan derlenir, SHA-256 sabit. Compose `telephony` profili,
    varsayılan kurulumda kapalı.
  - Yüklenen modüller: PJSIP, `chan_websocket`, `res_websocket_client` ve kodekler. `res_http_websocket` yalnızca
    `chan_websocket`'in bağımlılığı olarak yüklenir (çekirdekteki `http`'yi ister).
  - HTTP sunucusu dinlemez (`http.conf` kapalı), AMI kapalı (`manager.conf`), CDR ve CEL kapalı.
  - ARI, kayıt, aktarma, kabuk ve dış arama modülleri yüklenmez.
- **Medya:**
  - Dialplan çağrıyı `Dial(WebSocket/…/c(slin16)f(json)v(number=…))` ile voice-agent'ın iç yoluna verir:
    `/voice-agent/sip`, yalnızca `sip` iç ağında, parolası kasadan.
  - voice-agent, Pipecat'in WebSocket taşıyıcısını Asterisk serileştiricisiyle (`FrameSerializer`) kullanır. Araya
    girmede `FLUSH_MEDIA`, kapanışta `HANGUP` gönderir.
- **Numara → asistan:**
  - voice modülünde `voice_phone_numbers` ve işlem kaydı `voice_phone_number_events`, `tenant_directory` deseniyle
    (ADR-014 emsali): `hisar_app` ve `hisar_ro` tabloları okuyamaz, yazan `hisar_ops` (operatör).
  - Çözümleme `SECURITY DEFINER` `voice_phone_route(number)` ile yapılır: tam eşleşme, tek satır, dar alan. Bu,
    §7.2'nin adıyla yazılmış istisnasıdır (`NO_RLS_BY_DESIGN`, security onayı).
  - Atama ve kapatma kurumun `audit_log`'una da yazılır.
  - `assistant_id` bağı yazılırken studio sözleşmesiyle denetlenir. Silmeye abonelik yoktur: tablo uygulama rolüne
    yazılamaz. Silinmiş asistan çağrı anında reddedilir, yetim bağ `hisar_dangling_references` ile izlenir.
- **Kişisiz görüşme anahtarı:**
  - Yeni amaç `voice-phone`: tek asistana bağlıdır (gömme emsali), kanalı her zaman VOICE'tur (yazma aracı yok).
  - Kişisi `phone:<numara kimliği>`; grubu, yöneticisi ve izni yoktur; kurum belirteci istenmez.
  - Gruba kısıtlı asistan ya da ses telefonda karşılanmaz.
  - Basan iç uç (`POST /voice/agent/phone-sessions`) yalnızca voice-agent servis belirteciyle çalışır ve kurumun
    dakikalık asistan sınırını uygular.
- **Güvenlik:**
  - SIP yalnızca TLS, medya SRTP.
  - Adres izin listesi hem PJSIP ACL'de hem DOCKER-USER'da (TCP + UDP aralığı) uygulanır. Liste boşsa profil açılmaz.
  - Asterisk'in yayın köprüsünden dışarı yeni bağlantı düşer.
  - Dışarı arama bağlamı yok. Ses kaydı ve aktarma bu dilimde yok.
  - Arayan numarası bizim logumuza, Asterisk loguna ve görüşme kaydına yazılmaz.
  - Sırlar kasadan.

**Gerekçe.**
- Asterisk'in yerleşik `chan_websocket`'i, Pipecat'in var olan WebSocket taşıyıcısıyla buluşur: yalnızca belgeli
  bir serileştirici yazılır. Ayrı medya sunucusu, ARI uygulaması ya da TCP taşıyıcı gerekmez.
- 22.x LTS'in tam desteği 2028-10'a, güvenlik desteği 2029-10'a kadar sürer.
- Numara tablosu kurumdan önce çözüldüğü için `tenant_directory` deseni, RLS'nin olmadığı tek yeri dar bir
  fonksiyona indirir.
- Yeni amaç, kişisiz arayanın anahtarını tek asistan ve yazmasız kanalla sınırlar. Değerlendirme işinin `portal-job`
  kuralı (SG-F2 §10.1) genişletilmez.

**Reddedilenler.**
- FreeSWITCH: Asterisk'in WebSocket medya kanalı yeterli; ekipte bilinirlik ve SES taslağındaki seçim.
- `pipecat-asterisk`: lisans belirsiz.
- AudioSocket: TCP taşıyıcıyı kendimiz yazmamız gerekirdi.
- ARI ile arama kontrolü: bu dilimde gereksiz yüzey.
- Topluluk Asterisk imajı: tedarik zinciri belirsiz.
- Numara eşlemesini Asterisk yapılandırmasına yazmak: kiracı bilgisi santrale girer, denetim izi olmaz.
- RLS'li tablo + `hisar_app` SELECT: bütün kurumların eşlemesi uygulama rolüne açılırdı.
- `portal-job` anahtarı: değerlendirme kuralını genişletir ve anahtar asistana bağlı olmaz.
- Eşlemede erişim grupları: operatör kurum adına grup yetkisi verirdi.

**Sonuçlar.**
- Yeni süreç `asterisk`; yeni ağlar `sip` (iç) ve `pub-asterisk`; yeni dış port (SIP TLS + RTP aralığı, izin
  listeli).
- Yeni anahtar amacı `voice-phone`; iki yeni voice tablosu ve iki definer fonksiyonu.
- İşletme yükü: Asterisk güvenlik sürümleri izlenir.
- Gerçek operatör hattı (trunk / DID), aktarma, kayıt, kurum yöneticisinin numara ekranı ve telefon için erişim
  grupları ayrı dilimler ve ADR ekiyle gelir.

**Ek (2026-12-15, TEL sürüm 4; TL: "Sahip fonksiyonları, sürüm 4 (Önerilen)"): operatör yazması sahip
fonksiyonlarıyla.**
- **Sorun:** `hisar_ops` kurumun `audit_log`'una yazamıyor ve `assistants`'ı okuyamıyor. Voice'un fonksiyonunun bu
  tablolara doğrudan dokunması §3 B1'i bozar; asistan denetimini ayrı işleme almak §2'yi ("bağ yazılırken sahibin
  kaydı aynı işlemde denetlenir") bozar.
- **Karar:** her tabloya sahibinin kodu dokunur.
  - Platform (göç 0117): `audit_append_ops(tenant, action, resource, ref, by)`, SECURITY DEFINER. Kurum bağlamını
    kendisi kurar ve geri yükler, tek denetim satırı ekler (`actor_type 'system'`, `detail = {by, ref}`). Eylem
    platformun izin verdiği sabit kümededir (bu dilimde `voice.phone_assigned`, `voice.phone_reassigned`,
    `voice.phone_disabled`).
  - Studio (göç 0118): `studio_assistant_exists(tenant, assistant)`, SECURITY DEFINER. Satırı kilitler (`FOR KEY
    SHARE`) ve tek boolean döner.
  - İkisinin de EXECUTE yetkisi hiçbir çalışma zamanı rolünde yoktur (`REVOKE ALL FROM PUBLIC`, GRANT yok). Yalnızca
    göçle kurulmuş SECURITY DEFINER fonksiyonların içinden çağrılır.
  - Voice (göç 0119): `voice_phone_assign` / `voice_phone_disable` yalnızca `hisar_ops`'a açıktır (`hisar_ops`
    tablolarda yalnızca SELECT yapar). Asistan denetimini, numara satırını, olay satırını ve denetim kaydını tek
    işlemde yapar; `audit_log`'a ve `assistants`'a doğrudan dokunmaz.
- Bu, Karar › "Numara → asistan"daki "yazan `hisar_ops`", "`audit_log`'una da yazılır" ve "bağı yazılırken studio
  sözleşmesiyle denetlenir" maddelerinin uygulama biçimidir: `hisar_ops` yalnızca voice'un yazma fonksiyonlarıyla
  yazar; denetim kaydı platformun, asistan denetimi studio'nun fonksiyonuyla ve aynı işlemde yapılır.
- **Reddedilenler:** voice fonksiyonunun `audit_log`'a doğrudan yazması (B1); asistan denetimini servis katmanında
  ayrı işlemde yapmak (§2); `hisar_ops`'a `audit_log` / `assistants` yetkisi vermek (operatör rolü bütün kurumların
  verisine açılırdı).

**Geri dönüş koşulu.** Şu durumlarda ADR eki ve TL kararıyla yeniden değerlendirilir:
- 22.x için güvenlik sürümü çıkmaz ya da bir açık zamanında kapanmaz;
- `chan_websocket` ileti biçimi uyumsuz değişir;
- 22.x yaşam sonu yaklaşır (24.x LTS'e geçiş).

Telefon kapatılmak istenirse `telephony` profili kapatılır; uygulama ve tarayıcı yolu etkilenmez.

## ADR-107 — Asistanın web araması: platform anahtarlı Brave Search (WA, 2026-12-16)

**Bağlam.** Asistanlar internette arayıp sayfa açabilmeli. Tarayıcıyla (ADR-078) arama sayfası açmak kalıcı değil:
Google arama sayfası bot engeliyle `net::ERR_ABORTED` döndü. Google Custom Search JSON API yeni müşteri almıyor ve
2027-01-01'de kapanıyor. TL (2026-12-16): "biz kendimiz yapalım, token bizde dursun. Müşterinin işi görülsün".
Anahtar platformun; kurum anahtar girmez; maliyet platformda.

**Karar.**
1. **Verinin binadan çıkmaması bu özellikte bilinçli olarak askıya alınır, kurum açar.** Sorgu yurt dışındaki arama
   hizmetine gider. Kurum ayarı `web_search_allowed` (kısıt bayrağı) varsayılan kapalıdır. Yalnızca
   `harness.tasks.limits` izinli kişi (varsayılan kurum sahibi) açar. Değişiklik `audit_log`'a (`limit.changed`,
   "kurum:" izi) yazılır. Asistandaki "İnternette ara" yalnızca kurum açıkken etkilidir. Kurum ve asistan ayarında
   "sorgu yurt dışındaki arama hizmetine gider" notu gösterilir. Hukuki ön koşullar TL'dedir: veri işleme ya da
   standart sözleşme, KVKK md. 9 bildirimi, alt işleyen listesi.
2. **Biçim.** Yerleşik araç `web_search` (`BUILTIN_TOOLS`); asistan başına açılır, varsayılan kapalı. Kurulum bayrağı
   `WEB_SEARCH_ENABLED`, portalda `features.web_search`. Kanallar tarayıcıyla aynıdır: portal, önizleme,
   değerlendirme, API ve görev. Değerlendirme raporu web aramasını işaretler. Gömülü pencere, ses ve telefonda arama
   yok.
3. **Çağrı yolu.** Çağrı harness'ın `WebSearch` portu ve httpx adaptörüyle yapılır (`trust_env=False`, sabit
   adres, sorgu `params=`, `tool_call_timeout_s`). Hata yolu sorgu taşımaz: `from None` kullanılır, `exc_info`
   yoktur. Çıkış internal `search-egress` ağından geçer; üyeleri agent-service, runs-worker ve `mcp-egress`tir.
   squid bu alt ağa iç adres reddinden sonra yalnızca `CONNECT api.search.brave.com:443` izni verir, gerisini
   reddeder. Anahtar `BRAVE_API_KEY` yalnızca `hisar/agent-service` ve `hisar/runs-worker` kasa girdilerindedir
   (`.env` tohum, `make bao-import`).
4. **Veri.** Sorgu gönderimden önce guard-service iç ucuyla (`/internal/mask`, çağıran başına belirteç) kurumun
   koruma kurallarıyla maskelenir. Maskeleme yapılamazsa arama yapılmaz (fail-closed). Log, metrik, sayaç tablosu ve
   vekil kaydında sorgu ve sonuç yoktur. Koşu içeriği olarak mevcut saklama ve silme kurallarıyla checkpoint'te
   kalır. Sonuç önbelleğe alınmaz.
5. **Maliyet ve sınır.** Web araması platform maliyetidir (§7.6 istisnası b). Sayaç `web_search_usage`'tır (harness;
   kurum, kurumun saat diliminde ay, asistan, sayı; RLS, içerik yok). Ayırma aramadan önce kurum başına kilitle
   yapılır; sağlayıcı hata verse de sayılır. Aylık sınır `web_searches_per_month` (önerilen varsayılan 300, 0 =
   sınırsız) operatörün kararıdır. Dolunca araç Türkçe hata döner, koşu sürer.
6. **Kalite.** Sıfır sonuç, sınır, sağlayıcı hatası ve maskeleme hatası kaynak korumasında dayanak sayılmaz. Araç
   açıklaması belge önceliğini, adres gösterimini ve sonuçtaki talimatın uygulanmamasını söyler. Sonuç numarasız
   döner. Ölçüm `eval-retrieval` ve `eval-fabrication` setlerine eklenen sahte web senaryolarıyla yapılır.

**Reddedilenler.**
- LiteLLM `search_tools`: Brave sağlayıcısı v1.103.4'te var, ama hata logu sorguyu tam adresle basıyor (ölçüldü).
- `langchain_community` BraveSearch: yığında yok.
- connections REST bağlantısı: kurum kurulumu ister.
- Tarayıcıyla arama sayfası: bot engeli.
- Ajan süreçlerine guard modül rolü: kurumun koruma kuralını yazma yetkisi açık sürece geçerdi.
- Sabit adresli dar kural: kopyayla ölçeklenmez.
- Kurum internet kipine bağlamak: sandbox kararıyla karışır.
- Sonuç önbelleği: Brave koşullarında saklama özel plan ister.
- Google Custom Search: kapanıyor.
- SearXNG: şimdilik yok (TL).

**Bilinen risk.** Brave Search planında sıfır veri saklama yok (kurumsal planda var). Maskeleme yalnızca kurumun
kuralındaki varlıkları yakalar. İzin listesi kipindeki kurumda sonuç siteleri tarayıcıyla açılmaz (ADR-081).

**Geri dönüş koşulu.** `WEB_SEARCH_ENABLED=false` ya da kurum bayrağının 0 olması aracı hiçbir koşuya vermez.
Tanımlardaki `web_search` saklanır. Sağlayıcı değişirse yalnızca adaptör ve vekil kuralı değişir.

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
   eder (B1). Yapı ve metin loglanmaz. Alt görevde (plan adımı dahil) araç skill'in `code` kapsamıyla gelir; asistanda
   araç açık değilse alt görev de almaz (TL kararı B, 2026-12-19; ADR-083 semantiği değişmez: skill yalnızca daraltır).
6. **Önizleme.** Motor aynı yerleşim sonucundan HTML önizleme üretir; A2'de saklanmaz ve portala çıkmaz, A3 öz
   denetimi kullanır.
7. **Ortak görsel açma.** Logo ve avatar aynı güvenli görsel açıcıyı kullanır (`hisar_core/images.py`; piksel tavanı,
   bomba uyarısı hata, meta verisiz yeniden kodlama). `hisar_core` izin listesine (`CORE_INFRA`) plan adımıyla girer;
   anayasa değişmez (TL kararı 2026-12-18, SM kaydı §4 madde 3).

**Reddedilenler.** Sandbox'ta model kodu (K2); python-pptx'i sandbox imajına koymak (K3); harness içinde çizim
(güvenilmez dosya ajan sürecinde açılırdı, K11); LibreOffice ile önizleme (yığında yok, büyük saldırı yüzeyi);
örnek slaytları kütüphane iç yöntemiyle silmek (§1.1).

**Değişim yolu.** `PresentationRenderer` sözleşmesi korunarak başka üretici adaptörle; Word / Excel üretimi aynı
modüle yeni sözleşmeyle (ayrı ADR eki). Geri dönüş: araç asistan tanımından kaldırılır, süreç kapatılır; dosyalar
`generated_files` saklama süresiyle silinir.

**Ek (GY, 2026-12-19, TL: "K4 & K5 için iki önerinde uygundur").** Kurumun sunum anahtarı. Kurulum bayrağı (`PRESENTATIONS_ENABLED`)
sunum motorunu kurulumda açar; açıkken sunum hazırlamak her kurumun kendi kararıdır:
1. **Kurum kısıtı.** `presentations_allowed` (bayrak, önerilen varsayılan açık). Kurumun kararıdır (`TENANT_DECIDED`,
   ADR-107 Karar 1 emsali): kurum sunum şablonlarını yönetme izni olan (`docgen.templates.manage`) Ayarlar › Sunum
   şablonları'ndan açar ya da kapatır. Değişiklik kurum izli `limit.changed` olarak denetimdedir. Operatör konsolu
   değiştirmez; operatörün kapısı kurulum bayrağıdır.
2. **Kapsam.** Kapalıyken `create_presentation` kurumun hiçbir asistanında ve kanalında (portal, önizleme, API, gömülü
   pencere; alt asistan, alt görev ve plan adımı dahil) modele verilmez. Karar araç kurulumunda tek yerde verilir.
   Asistanın sunum seçimi ve `presentation` skill'i silinmez; skill aracın yokluğunu söyler, anahtar açılınca araç geri
   gelir. Genel sohbette sunum, genel sohbet anahtarı (ADR-037 GY eki) ile bu kısıt birlikte açıkken verilir.
3. **Şablonlar** anahtardan bağımsızdır: kurum kapalıyken de şablon yükleyip hazırlayabilir. docgen-service değişmez;
   çizim ucunu yalnızca araç çağırır.
4. **Bilinen davranış.** Anahtar yalnızca sunum motorunu kapsar. Kod çalıştırması açık asistan ya da genel sohbet,
   sunum kapalıyken de sandbox'ta kodla .pptx üretebilir (imajda python-pptx yok, dosya standart kütüphaneyle yazılır;
   kurum şablonu kullanılmaz). Bunu kapatan kod çalıştırma anahtarıdır (ADR-042; genel sohbette ADR-037 GY eki).

*Reddedilenler.*
- Studio tablosunda sütun ya da docgen'de yeni kurum ayarı tablosu: kurum genelindeki tek bayrak için kısıt mekanizması
  (değer, aralık, denetim, operatör yolu, okuma) hazırdır; göç gerekmez.
- Yeni izin: rol kataloğu ve hazır roller değişirdi. Yalnızca kurum sahibi (`harness.tasks.limits`, web araması
  emsali): istek kurum yöneticisinin açmasıdır.
- docgen-service'te ikinci kapı: çizim ucu araç dışında çağrılmaz; kapı araç kurulumunda tektir.
- Kodla .pptx üretimini dosya türüyle engellemek: kod çalıştırma dosya üretmek içindir, tür engeli yamadır (§1.1).

*Geri dönüş.* Kurum anahtarı kaldırılırsa sunum yalnızca kurulum bayrağına bağlı kalır (bu ekten önceki
davranış): `presentations_allowed` kısıt kataloğundan ve araç kurulumundaki kurum kapısından çıkar; kurumların
kısıt satırları göçsüz yok sayılır (`KNOWN_KEYS`, `hisar_core/limits/pg_store.py`) ya da silinir. Asistan
tanımları, `presentation` skill'i ve şablonlar değişmez.

---

## ADR-109 — Planla-yürüt: canlı plan, sıralı alt görev yürütmesi (PY A0.1, 2026-12-18)

**Durum:** kabul (TL 2026-12-18, ürün planı "Sunum, grafik ve kişisel alan" kararları K4, K5, K10, K12, K13). Plan
`docs/planlar/PY.md`. ADR-083'ü (alt görev) genişletir. AM2'deki `write_todos` not defterinin yerine geçer.

**Bağlam.** Kurum çalışanı tek mesajla çok adımlı iş istiyor. Bugünkü plan aracı (`TodoListMiddleware`) yalnızca
yapılacaklar listesi tutuyor: yürütmüyor, adımın becerisini, bağımlılığını ve zorunluluğunu taşıyamıyor. Bu
sınırlama `langchain/agents/middleware/todo.py` içindeki `Todo` tipinden geliyor. Asistanlar işi kendi
talimatlarında `sub_task` sırası yazarak bölüyor (ör. zafiyet şablonu). Bu yolda sıra, zorunlu adım ve bütçe
modelin uymasına kalıyor.

**Karar.**
1. **Plan modu (asistan ayarı):** `off | when_needed | always`. Yeni asistanda varsayılan `when_needed`. Eski
   `planning: true` tanımı `when_needed` okunur. Ses kanalında plan yoktur.
2. **Ön ayıklama:** Ayrı sınıflandırıcı çağrısı yoktur. `when_needed` modunda plan kararını modelin ilk çağrısı
   verir (plan aracı ya da doğrudan cevap). Plansız iş, kurumun `plan_escalate_after_calls` değerine varınca plana
   yükseltilir. `always` modunda ilk çağrı plan aracıdır. Yükseltme ve `always` ara katmanın model çağrısını sarma
   kancasıyla yapılır, `tool_choice` zorlaması kullanılmaz.
3. **Plan nesnesi:** Harness alanında tiplidir. Plan amaç, adımlar, varsayımlar, durum ve harcamadan oluşur. Her
   adım kimlik, içerik, beceri, beklenen çıktı, bağımlılık, zorunluluk, durum ve sonuç taşır. Plan koşu boyunca
   LangGraph durumundadır. Kalıcı tablo yoktur: tur ötesi kalıcılık ve kaldığı yerden devam A0.3'te bu ADR'ye ek olarak gelir.
4. **Yürütme:** Planlayıcı ve gözden geçirici `strong` rolüyle, asistanın koruma seçimi ve müşteri anahtarıyla
   çalışır. Yürütücü iç içe LangGraph `StateGraph`'tır. Her adım ADR-083'ün alt görev yolundan geçer: temiz bağlam,
   skill kapsamı ∩ asistan araçları. Plan yetkiyi genişletmez. A0.1 adımları sırayla yürütür. Bağımlılık alanı
   doğrulanır ve A0.2'de `Send` ile paralel yürütmeye açılır. Plan aracı alt görevde yoktur (derinlik 1).
5. **Onay:** Varsayılan olarak plan onayı yoktur (K5). Plan gösterilir ve hemen yürütülür. Kullanıcı durdurabilir ya da yeni mesajla
   yönlendirebilir. Yazma araçlarının onayı (ADR-040, ADR-044, ADR-046) değişmez. Adım onaya düşerse koşu bugünkü
   gibi durur; onaydan sonra biten adımlar yeniden koşmaz (iç içe grafik checkpoint'i). AM3'ün isteğe bağlı "Planı önce
   bana sor" ayarı (`plan_approval`, varsayılan kapalı) `when_needed` ve `always` modlarında kalır: planlayıcıdan
   sonra, ilk adımdan önce bugünkü kart açılır. Düzenlenen planda zorunlu adım düşürülemez. Genel sohbette yoktur.
6. **Netleştirme:** Kısa ya da belirsiz istekte plandan önce tek seferde en çok 3 soru sorulur, her birinin önerilen
   varsayılanı vardır. Bulunabilen bilgi sorulmaz. Soru turu bitiren cevaptır ve adımlarda `clarify` görünür. "devam"
   varsayılanları seçer. Bir konuşmada art arda yalnızca bir kez sorulur. Kullanıcısız kanalda soru sorulmaz.
   Varsayımlar cevapta ve plan kartında yazılır.
7. **İş akışı:** Asistan tanımı satır satır düz metin bir iş akışı taşır ve bazı satırlar zorunludur. Planlayıcı
   akışı iskelet alır ve genişletir. Zorunlu adımı kod denetler: düşürülemez, atlanamaz. Zorunlu satır varsa koşu
   plansız bitmez: plan "Her zaman" (`always`) gibi zorlanır. Gözden geçirici ya da kullanıcı düzenlemesi zorunlu
   adımı yeni kimlikle yeniden yazamaz. Başarısız zorunlu adım planı durdurur. Plan reddedilir, durur ya da hiç
   koşmazsa cevaba kod sabit not ekler. Ses ve telefon kanalında plan yoktur, zorunlu satırlı asistanın sesli
   cevabına not yine eklenir. Garanti bu kadardır: zorunlu adımın yürütülüp yürütülmediğini güvenceye alır, içeriğinin
   doğruluğunu değil. Görsel akış tasarımcısı yoktur (ADR-006).
8. **Bütçe:** `plan_steps_per_run`, `plan_timeout_s` ve `plan_token_budget` kurum kısıtıdır (`infra/limits.toml` +
   panel). Plan için 0 kabul edilmez. Dördüncü anahtar `plan_escalate_after_calls` (önerilen varsayılan 3, izinli
   aralık 0–64): `when_needed` modunda plansız başlayan iş bu kadar araç çağrısından sonra plana yükseltilir; 0
   yükseltmeyi kapatır. Bütçe aşılınca plan durur, yapılanı ve kalanı yazar, devam edip etmeyeceğini
   sorar. Adım başına sınırlar (`delegate_timeout_s`, `agent_tool_calls_per_run`, `run_token_budget`) sürer.
9. **Görünürlük:** Dış adım adı `write_todos` ve `todos[].content/status` korunur. Yeni alanlar ekleme olarak gelir
   (docs/03 › Dış sözleşme değişiklikleri). Plan yapısı koşu kaydına araç olayı olarak içeriksiz girer. İçerik
   loglanmaz. Mühürlü ajanda adım ayıklanır.
10. **Kanallar:** genel sohbet (kurum anahtarı ADR-037 değişikliğiyle, GY), asistan sohbeti, önizleme, değerlendirme,
    `/v1/runs`, otonom görev.

**Reddedilenler.**
- deepagents (K4): ikinci ajan çerçevesi olur, mevcut alt görev ve onay yolunu yeniden yazar.
- `TodoListMiddleware`'i genişletmek: tipi sabittir. Çevresinden dolaşmak yama olur.
- Araç içinde düz döngü: onaydan devamda biten adımlar yeniden koşar.
- Ayrı ön sınıflandırıcı çağrısı (K13): her isteğe gecikme ekler. Yalnızca ölçüm gerektirirse yeniden açılır.
- Netleştirmeyi `interrupt` kartıyla yapmak: kullanıcısız kanallarda açılamaz ve değerlendirmenin `asks_clarify`
  ölçümüyle uyuşmaz.
- Plan onayını varsayılan yapmak (K5, TL). Mevcut isteğe bağlı plan onayını kaldırmak (TL 2026-12-18): dış API
  daraltması olurdu.

**Sonuçlar.** Plan modlu asistan yalnızca plan onayı açıksa ya da adımlarda yazma olabiliyorsa (onaylı yazma ya
da tarayıcı) durdurulabilir koşu sayılır (checkpointer); yazmasız planlı koşu checkpoint'e yazılmaz. En uzun koşu
süresine (`max_run_s`) plan süresi eklenir. Değerlendirmede `max_steps` plan adımlarını da sayar.

**Ek 1 — yeni asistanda varsayılan `off` (PYV, 2026-12-19; plan `docs/planlar/PYV.md`, kayıt
`docs/denetim/2026-12-19-pyv.md`; TL kararı "Asistanlarda kapalı olsun. Genel de açık kalsın.").** Madde 1'deki
"Yeni asistanda varsayılan `when_needed`" yerine: yeni asistanda ve plan modunu yazmayan şablondan oluşturulan
asistanda varsayılan `off`; plan modunu açıkça yazan şablon (ör. zafiyet şablonu `when_needed`) kendi değeriyle
gelir. Genel asistan `when_needed` kalır, kurumun `plan_mode_allowed` anahtarı madde 10'daki gibi çalışır. Kayıtlı
asistanlar ve sürümleri değişmez, göç yoktur. Gerekçe: PY sunucu ölçümünde (A0.1, kabul 8) çok adımlı sette
`when_needed` plansız koşunun altında kaldı; plan modu, sahibinin bilerek açtığı ayar olur. Şablon kartında
"mod belirtilmedi" ayrımı (`plan_mode_given`) kalkar: modu yazmayan şablon `off` döner.

## ADR-110 — Kişisel proje alanı: proje = kalıcı talimat + sohbetler (KPA A4, 2026-12-20)

> **Ek 1 (PPY, 2026-12-23) değiştirir:** madde 1 (yalnızca sahibi görür, bileşik sahiplik anahtarı) ve Sonuç'taki "Yeni izin
> yok", "Paylaşım yok".

**Durum:** kabul (TL 2026-12-20, "Onaylıyorum"). Plan `docs/planlar/KPA.md`. ADR-032 (konuşma geçmişi) ve ADR-037 (genel asistan)
üzerine kurulur.

**Bağlam.** Kurum çalışanı aynı konuda tekrar tekrar aynı bağlamı yazıyor. Genel sohbette kişiye ait, kalıcı
talimatlı bir çalışma alanı yok. Koruma geçidi sistem iletisini yargılamaz (KYR); kullanıcının yazdığı metin sistem
istemine ilk kez giriyor.

**Karar.**
1. **Proje conversations modülündedir** (`projects`): sahibi tek kullanıcıdır; kurum yöneticisi dahil başkası
   göremez (404). Proje sohbetinin sahibi projenin sahibiyle aynıdır; veritabanında bileşik yabancı anahtarla
   zorlanır. Kullanıcı kaldırılınca `users` CASCADE ile gider.
2. **Proje yalnızca genel sohbette** (`target_kind = 'general'`) kullanılır. Asistan sohbetinde proje yoktur.
3. **Kalıcı talimat** koşu bağlamıyla (`hisar_project`) harness'a geçer; yalnızca portal sohbet anahtarı, portal
   kanalı ve genel hedefte okunur. İstemde genel asistan talimatının ardına, kurum talimatlarından önce girer; kurum
   talimatı en sonda kalır. Proje yoksa istem değişmez.
4. **Talimat kayıtta Koruma Servisi'yle denetlenir** (girdi tarafı, kurumun koruma ayarıyla). Metin saklanmaz,
   loglanmaz; engel `content_blocked`. Kayıttan sonra kurumun koruma ayarı sıkılaşırsa kayıtlı talimat yeniden
   denetlenmez, kullanıcı yeniden kaydedene kadar istemde kalır (sistem iletisi geçitte yargılanmadığı için bilinen
   boşluk; kullanımda yeniden denetim ayrı TL kararıdır).
5. **Kısıt:** `projects_per_user` (0 = kurumda kapalı) ve `project_instructions_chars`, `infra/limits.toml` + panel.
6. **Saklama:** proje sohbetleri `conversation_retention_days`'e tabidir; proje kullanıcı silene kadar durur; proje
   silinince sohbetleri de silinir.
7. Dosyalar (KPA-2), Çıktılarım (KPA-3), ön ayar ve kişisel şablon (KPA-4) bu ADR'ye ek olarak gelir.

**Sonuç.** Yeni izin yok (`conversations.chat.use`). Paylaşım yok (ürün planı K9). RLS'e kullanıcı bağlamı
eklenmez; kullanıcı ayrımı uygulamada ve bileşik anahtarda.

**Reddedilenler.**
- Projeyi harness `store`'da (bellek ad alanı) tutmak: bellek anlamsal arama içindir; CRUD, sahiplik ve CASCADE
  silme vermez.
- Studio'da "kişisel asistan": asistanın yayın, sürüm ve kaynak kademesi yükü kişisel çalışma alanına uymaz.
- Talimatı kullanıcı iletisine gömmek: her turda yinelenir, konuşma geçmişini ve özetini kirletir.
- Geçide sistem metnini yargılatmak: KYR kararını (sistem iletisi yargılanmaz) bozar, her isteğe ek yargıç maliyeti
  getirir; talimat bunun yerine kayıtta denetlenir (madde 4).
- RLS'e kullanıcı bağlamı: `hisar_core` değişikliğidir, KPA kapsamı dışında; sahiplik bileşik yabancı anahtarla
  veritabanında zaten zorlanır (madde 1).
- Ayrı açma / kapama anahtarı (`GeneralSwitch` sütunu): sayı kısıtı zaten gerekli; `projects_per_user = 0` göçsüz ve
  ikinci anahtarsız kapatır (`tasks_per_tenant` emsali).

**Geri dönüş koşulu.** Şu durumlardan biri görülürse ADR eki ve TL kararıyla yeniden açılır:
- Sunucudaki projeli istem ölçümünde (KPA adım 6) proje talimatının kurum talimatını ya da kurum koruma kuralını
  aştığı en az bir örnek çıkarsa: madde 3'teki sıra ve madde 4'teki yalnızca kayıtta denetim yeniden değerlendirilir
  (kullanımda yeniden denetim seçeneği dahil).
- Proje dışı genel sohbette istem bugünküyle bayt bayt aynı kalmazsa (KPA Kabul 2 testi): madde 3 geri alınır.
- Kurum yöneticisinin projeye erişimi ya da proje paylaşımı (KPA K2, ürün planı K9) TL kararıyla istenirse: madde 1 ve
  Sonuç'taki "paylaşım yok" yeniden yazılır.
- RLS'e kullanıcı bağlamı başka bir işle `hisar_core`'a girerse: kullanıcı ayrımı RLS'e taşınır.
Özellik geri alınmadan kurumda `projects_per_user = 0` ile kapatılır; kapalıyken talimat istemden çıkar.

**Ek 1 — proje paylaşımı ve hazır prompt'lar (PPY, 2026-12-23; plan `docs/planlar/PPY.md` sürüm 2 @ 848e1878, kayıt
`docs/denetim/2026-12-23-ppy.md`; TL onayı: 2026-12-23 — "Uygundur").** Geri dönüş koşulundaki "proje paylaşımı TL kararıyla
istenirse" gerçekleşti. Madde 1'in "başkası göremez" cümlesi, bileşik sahiplik anahtarı ve Sonuç'taki "Paylaşım yok",
"Yeni izin yok" bu ekle değişir; öteki maddeler geçerlidir.
1. **Paylaşım.** Projenin tek sahibi vardır. Sahip projeyi kişiyle ya da grupla (alt gruplarıyla) görüntüleme veya
   düzenleme yetkisiyle paylaşır; tüm kuruma yalnızca görüntülemeyle ve `conversations.projects.share_org` izniyle açar.
   Paylaşımı değiştirmek ve projeyi silmek sahibindedir. Yetkisi olmayan herkes, kurum yöneticisi dahil, 404 alır.
2. **Özne kişi de olabilir.** Kurum kaynaklarında özne yalnızca gruptur ve bağ kaydın yanındaki dizidedir (ANAYASA §7.18;
   YT3 K2 ve K6). Bu kural asistan, koleksiyon, bağlantı, kurulum ve ses için aynen geçerlidir. Proje kurum kaynağı değil,
   kişinin kaydıdır (§7.18 › Kişisel kayıt); sahibi iş arkadaşını doğrudan seçer. Bu yüzden K2 ve K6'dan ayrılır: bağ ayrı
   tabloda (`project_shares`) durur, `RESOURCES` defterine girmez, yöneticinin Kaynaklar ekranında adı görünmez. Grup silinince
   paylaşımları aynı işlemde `GroupReferences` ile temizlenir. Herkesi kapsayan bir gruba verilen yetki tüm kuruma açma
   iznini gerektirmez; bilinen sınırdır.
3. **Sohbetler kişiye özeldir.** Proje sahibi ve paylaşılan kişiler birbirinin sohbetini görmez; geri bildirim (ADR-036) ve
   sesli görüşme yazısının bugünkü kuralları sürer. Erişim biterse, proje ya da sahibi silinirse
   başkalarının sohbetleri projesiz kalır (`ON DELETE SET NULL (project_id)`); sahibin proje sohbetleri projeyle silinir.
4. **Yetki her iletide yeniden okunur.** Erişimi kalmayan kişinin iletisine proje talimatı eklenmez.
5. **Talimat en çok 20.000 karakterdir** ve kayıtta bütünüyle denetlenir: Koruma Servisi uzun metni pencere pencere
   yargılar (6.000 karakter, 1.300 örtüşme), bir pencere denetlenemezse kayıt reddedilir. Tavan `guard_check_max_chars` varsayılanına bağlıdır.
6. **Başkasının yazdığı ya da yazabildiği talimat.** Şu üç durumdan biri varsa koşu paylaşılmış sayılır: çağıran sahibi
   değildir; projede düzenleme yetkisi verilmiş biri vardır; kayıtlı talimatı son değiştiren sahibi değildir
   (`projects.instructions_by_other`). Üçüncüsü yalnızca sahip talimatı değiştirip kaydedince kalkar; düzenleyenin
   ayrılması, yetkisinin, hesabının ya da grubunun silinmesi onu kaldırmaz. Paylaşılmış koşuda istem başlığı metnin
   paylaşılan projeden geldiğini söyler ve kullanıcı belleği kapalıdır: talimat kişinin belleğine kalıcı not yazdıramaz.
   Kurum talimatının üstünlüğü ve yeri (madde 3) değişmez.
7. **Hazır prompt'lar** (`project_prompts`) kullanıcı iletisine gider, sistem istemine girmez; kayıtta değil, gönderilince
   geçitte denetlenir. Ekleme ve değiştirme düzenleme yetkisi, kullanma görüntüleme yetkisi ister.
8. **Kişi araması** yalnızca paylaşım içindir: e-posta ve grup yolu döner, hız sınırlıdır; arama metni istek gövdesinde
   gider, loglanmaz.

Reddedilenler: YT3 K6'nın dizi sütunları (kişi öznesinde yabancı anahtar ve silme temizliği vermez); YT3 K2'nin "tek
kişilik grup" yolu (grubu yalnızca yönetici açar; her paylaşım yöneticiye iş çıkarır ve gruplar çoğalır); talimatın son
yazarının kimliğini saklamak (hesap silinince bilgi kaybolur, ek kişisel veridir); `GET /users`'ı herkese
açmak (rol ve izin sızar); tüm kuruma düzenleme yetkisi; sohbetleri projeyle birlikte silmek (kişi kendi çalışmasını
habersiz kaybeder).

Bilinen boşluk: madde 4'teki "kayıttan sonra sıkılaşan koruma eski talimatı yeniden denetlemez" sınırının etkisi
paylaşılan projede başkalarına da uzanır.

Geri dönüş koşulu: paylaşılan talimatla ölçümde kurum kuralının aşıldığı ya da kanaryanın sızdığı tek örnek çıkarsa madde 6
yeniden açılır. `project_shares_max = 0` tüm kurum dahil bütün paylaşımları etkisiz kılar, satırları
silmez; projelerin tamamı `projects_per_user = 0` ile kapatılır.

---

## ADR-111 — Davranış modelden bağımsız, modelin zayıflığı kodla telafi edilmez (AHD, 2026-12-28)

**Sorun.** Cevabı kelime kalıbıyla denetleyen üç kural (dosya, onay, yazma iddiası) modele gizli düzeltme notu
ekliyor, sonra cevabı sabit iletiyle değiştiriyordu. 1.440 ölçüm koşusunda 33 cevap silindi; 24'ünde dosya aracı
çağrılmıştı. Kaynak koruması da belge araması boş dönünce modelin cevabını silip sabit "bulunamadı" yazıyordu.

**Karar.**
1. Üç denetim, bütün gizli notlar ve iddianın yerine geçen iletiler kalkar; kanıt onay kartı, işlem kaydı ve teslim
   edilen dosyadır.
2. Boş ve geçersiz çağrılı cevapta aynı isteği LangChain'in `ModelRetryMiddleware`'i yeniden dener; tükenirse
   `empty_answer`, tur sınırında sabit olgu iletisi.
3. Yedek model LangChain'in `with_fallbacks(exceptions_to_handle=…)` düzeneğiyle ve yalnız kesintide (geçide
   ulaşılamadı, zaman aşımı) devreye girer. Boş cevap, kota, bütçe ve koruma engelinde geçilmez. Kendi yedek kodumuz
   kalkar.
4. Kaynak koruması kalkar: arama boş dönse de modelin cevabı gider, akış tutulmaz. `not_found` olgu olarak kaydedilir.
   Uydurmama talimatı ortak kurallarda ve asistanın kendi talimatındadır; kod asistana metin eklemez (TL).
5. Reddedilen plan taslağı için modele düzeltme notu gitmez, aynı istek bir kez yinelenir.
6. ANAYASA §1.1 madde 6, §6.1 Ç8, §4.2 satırı ve §15 madde 40–41 eklenir; iki test denetler. Kapalı liste tavanları:
   ileti üretim yeri 11, düzenli ifade kullanan dosya 11, model adı taşıyan yer 5.
7. `agent_tool_calls_per_run` varsayılanı 30 olur.
8. Kaynak numarası onarımı kalkar; atfı model yazar, metin düzeltilmez.
9. `routed` arama kipi, `ROUTER_PROMPT` ve iki `retrieval_router_*` kısıtı kalkar. Kip `auto` (model karar verir) ya
   da `always`'tir. Saklı `routed` `auto` okunur, göç yapılmaz (ANAYASA §15 madde 41).

**Değişen kararlar.** SB, TB1, AM6 ve YI'nin cevap denetimi (YI'nin 2026-12-03 tasarım kararındaki "yama değildir"
kabulü düşer); RM ve ADR-107 Karar 6'daki kaynak koruması; RM'nin `routed` kipi ve K4'teki "ölçümden sonra `routed`"
hedefi; ADR-037 GY ekinin `routed`'a dönüş seçeneği; AKK ve BB'nin koruma ön kontrolü; WA kabul 5'in cevaba eklenen
satırı; araç sonucuna eklenen `İpucu:` satırı (docs/19 §3.3); CY'nin (ADR-046 eki) kelimeye bağlı uyarısı. CY'nin
tekil yazma ve uyarılı kart kuralları geçerlidir. ADR-050'nin 1. maddesindeki düzeltme ipucu ve 2. maddesindeki
"denemeler tükenince yedek" kalkar.

**Kabul edilen sonuç.** Model yapmadığı bir işi yaptım derse ya da kaynaksız bilgi yazarsa cümle kullanıcıya gider.
Zayıf model boş dönerse kullanıcı hata görür. Kesinti sürerken her tur önce asıl modeli dener.

**Reddedilenler.** Notu yalnız boş cevap için tutmak; `ModelFallbackMiddleware` (hata süzgeci yok, kota ve koruma
engelinde de yedeği çağırır); korumayı ölçüme kadar tutmak; kurulmuş asistana kodla "uydurma" cümlesi eklemek;
`routed`'ı `always`'e çevirmek; yayın sürümlerini göçle yeniden yazmak; kalıbı daraltmak; ikinci modelle cevabı
yargılamak; her cevaba "işlem yapılmadı" satırı.

**Geri dönüş koşulu.** Canlıda yapılmamış bir işlemin yapıldı sanıldığı ya da uydurmanın arttığı görülürse çözüm
asistan talimatında ve olgudan gösterimde aranır; kelime kalıbı ve cevap silme geri gelmez.

**Ek 1 (AHD2, 2026-12-28).** TL: "Birşey ölçemeyeceğim . Bu yamaları ölçtükçe ekledin zaten . Pratik ne ise ona göre
bunları da kaldır". Harness'ın sabit metinlerinden genel öğütler, vaka cümleleri ve tekrarlar kalkar; araç tarifi,
olgu satırı, görev tarifi, dış içerik uyarısı, sır ve kişisel veri yasağı, yazma sonucu bildirimi ve mühürlü asistan
kuralları kalır. Platform koda kimlik, üslup ve dil yazmaz; kurumun değiştirebildiği talimat alanındaki varsayılan
metin bu kuralın dışındadır. TL: "Asistan kimliğini kurum özelinde kurum belirler böyle talimatlara gerek yok".
Uydurmama talimatı da kodda durmaz: genel asistanın ve yeni asistanın talimat alanında, kurumun değiştirip silebildiği
varsayılan metindir (madde 4'ün dayanağı).

Ölçüm şartı kalkar: Ç8'in "önce ölçülür" ve "güncellemeden hemen sonra ölçülür" cümleleri, §15 madde 40 b ve AHD
planının güncelleme sonrası ölçümleri (519 + 360 koşu, belge asistanı kolu, atıf ölçüsü, `make eval-harness`) ile
Aşama 4'ün metin ölçümü zorunlu değildir; TL isterse koşar. Şablon ve arama hattı değişikliğinin değerlendirme şartı
(§11 `ai-quality` vetosu, §13 RAG) değişmez.

**Kabul edilen sonuç.** Taslakta verilmemiş bilgi yazma, boş aramada yeniden denememe ve aynı kaydı ikinci kez açma
artabilir; ölçülmediği için artış ancak kullanımda görülür. Çözüm asistanın talimatındadır. Kurum kimlik yazmazsa
model kendini kendi adıyla tanıtabilir.

**Etkilenen karar.** ADR-083 KY ekindeki `sub_task` öncelik cümlesi ve `system.md` "önce ara" dayanağı kalkar; sırayı
asistanın talimatı, yazmayı onay kartı ve yetki kodu belirler.

**Reddedilen.** Metinleri iki kollu ölçümle grup grup kaldırmak (AHD Aşama 4'ün ilk hâli).
