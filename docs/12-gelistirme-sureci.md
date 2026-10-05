# Geliştirme süreci

Kodun büyük kısmı AI asistanlarıyla yazılacak. Bu doküman kimin ne yaptığını,
hangi sırayla çalışıldığını ve bir işin ne zaman "bitti" sayıldığını tanımlar.

Rol dosyaları `.claude/agents/`, tekrar eden işler `.claude/skills/` altında.

## Roller

Rol tanımları, sorumluluk sınırları ve onay matrisi: **`docs/13-roller.md`**

Kısa özet — sekiz ajan rolü, iki insan rolü:

| Ajan | Excel | Ne yazar |
|---|---|---|
| `backend` | URN | Portal API, ortak altyapı, göçler |
| `frontend` | URN | Portal arayüzü |
| `ai-engineer` | AIE | Ajan döngüsü, araçlar, şablonlar |
| `rag-engineer` | AIE | Alma hattı, arama |
| `ai-quality` | AIQ | Değerlendirme, yayın kapısı |
| `devops` | PLT+SRE | Altyapı, CI, dağıtım |
| `security` | SEC | Yetki, RLS, denetim — veto yetkili |
| `reviewer` | — | PR kapısı |

İnsan rolleri: **TL** (karar ve onay), **SME** (değerlendirme setlerinde doğru cevap).

Her rol önce `CLAUDE.md` okur. Oradaki değişmez kurallar rol dosyasıyla geçersiz
kılınmaz.

## Akış

```
1. Görev tanımı     → hangi rol, hangi doküman, kabul kriteri
2. Sözleşme         → API/şema değişikliği varsa ÖNCE dokümana yazılır
3. Uygulama         → ilgili rol, kendi skill'ini izleyerek
4. Öz-kontrol       → rolün "yapma" listesi + definition of done
5. İnceleme         → reviewer rolü, ret sebepleri önce
6. Birleştirme      → doküman güncel mi son kontrol
```

İkinci adım atlanmaz. Kod yazılıp sonra doküman güncellenirse ikisi ayrışır ve
bir sonraki asistan yanlış sözleşmeyi okur.

## Rol devirleri

| Devir | Ne teslim edilir |
|---|---|
| backend → frontend | OpenAPI şeması + örnek yanıt + hata kodları |
| ai-engineer → ai-quality | Yeni şablon, test edilmesi için |
| rag-engineer → ai-quality | Parçalama/arama değişikliği, gerileme için |
| herhangi → security | Yeni tablo, yazma aracı, dış erişim, loglama |
| frontend → backend | Eksik alan veya uç nokta talebi, gerekçesiyle |
| rag-engineer → backend | Arama imzası ve dönüş şeması |
| devops → hepsi | Ortam değişkenleri, `.env.example` güncel |
| hepsi → reviewer | Değişiklik özeti + hangi ADR'leri etkiliyor |

Devirde sözlü anlaşma yok; teslim edilen şey dosyada olmalı.

## Bitti tanımı

### Her değişiklik
- [ ] `docs/14-kod-mimarisi.md` katman kuralı; `tests/test_architecture.py` yeşil
- [ ] `make lint` (ruff: backend + evals) ve `make test` yeşil; push sonrası GitHub Actions CI yeşil
- [ ] Yeni kalıp (repository, strategy, idempotency...) yalnızca katalogdaki ihtiyaç noktasında

### Endpoint
- [ ] Sözleşme `03-api-sozlesmesi.md`'de
- [ ] Kiracı filtresi + yetki kontrolü
- [ ] Dört test: mutlu yol, yetkisiz, geçersiz girdi, **çapraz kiracı**
- [ ] Hata kodu tanımlı ve frontend eşlemesi yapılmış
- [ ] Uzun işse kuyrukta
- [ ] Kısıt uygulanıyor (`11-kisitlar.md`)

### Ekran
- [ ] Dört durum: yükleniyor, boş, hata, dolu
- [ ] Tarayıcıda görüldü (Playwright, 1440×900 ve 390×844)
- [ ] Klavyeyle gezilebiliyor, odak halkası görünür
- [ ] Vercel kontrol listesi koşuldu
- [ ] `design-dna.md` tokenları kullanıldı, yeni renk uydurulmadı

### Göç
- [ ] Alembic dosyası var, elle DDL yok
- [ ] Geriye uyumlu (önce ekle, sonra dağıt, sonra kaldır)
- [ ] Yeni tabloda RLS + `FORCE` + politika
- [ ] `02-veri-modeli.md` güncel
- [ ] Geri alma (downgrade) yazıldı veya neden yazılamadığı not edildi

### RAG değişikliği
- [ ] Değerlendirme seti koşuldu
- [ ] Recall@8 önceki çalıştırmaya göre %3'ten fazla düşmedi
- [ ] Türkçe normalizasyon adımı korundu

### Altyapı
- [ ] Compose dosyasında, elle `docker run` yok
- [ ] Opsiyonelse profil altında
- [ ] Port `127.0.0.1`'e bağlı
- [ ] `healthcheck` var
- [ ] `.env.example` güncel, gerçek sır yok

## ADR ne zaman yazılır

Şunlar PR'da geçiştirilmez:

- Yeni altyapı bileşeni ekleme
- Vektör deposu, çalışma zamanı veya gateway değiştirme
- Yetki modelinde değişiklik
- Yazma yetkili araç ekleme
- Gömme modeli veya boyutu değiştirme
- Kısıt gevşetme (metrik kanıtıyla)

Format: karar, gerekçe, reddedilen alternatifler, **geri dönüş koşulu**.
Son madde en çok atlanan ve en değerli olan.

## AI asistanlarına özel kurallar

1. **Dokümanı kaynak kabul et, koddan tahmin etme.** Çelişki varsa dokümanı
   düzelt veya sor; sessizce koda uyma.
2. **Yeni bağımlılık ekleme.** shadcn/ui'de veya mevcut yığında karşılığı var mı
   önce bak. Ekleme gerekiyorsa gerekçesiyle sor.
3. **Kısıtları koda gömme.** `11-kisitlar.md` değerleri yapılandırmadan okunur.
4. **Çapraz kiracı testi olmadan "bitti" deme.** Bu tek test, en ciddi hata
   sınıfını yakalar.
5. **Tarayıcıda görmeden ekran teslim etme.** Kodun doğru görünüp ekranın bozuk
   olduğu durum yaygındır.
6. **Bulduğun boşluğu sessizce doldurma.** Doküman eksikse söyle; varsayım
   üretip devam etme.

## Dizin haritası

```
CLAUDE.md                      Kök bağlam, on değişmez kural
docs/
  00-vizyon-ve-kapsam.md       Ne inşa ediyoruz, kapsam
  01-mimari.md                 Bileşenler, akışlar, çok kiracılık
  02-veri-modeli.md            Şema, RLS, rol ayrımı
  03-api-sozlesmesi.md         Uç noktalar, anahtar devri
  04-yerel-gelistirme.md       Kurulum, doğrulama, sık sorunlar
  05-litellm-gateway.md        Yerel/sunucu yapılandırması
  06-rag-hatti.md              Alma, parçalama, arama, değerlendirme
  07-ajan-katmani.md           Araçlar, yetki, otonomi kademeleri
  08-dagitim.md                GPU sunucusu, yığın, yedekleme
  09-yol-haritasi.md           Aşamalar, kısıt gevşetme, tetikleyiciler
  10-portal-tasarim.md         Ekran ekran portal
  11-kisitlar.md               Başlangıç kısıtları ve gevşetme
  12-gelistirme-sureci.md      Bu dosya
  13-roller.md                 Roller, sınırlar, onay matrisi
  14-kod-mimarisi.md           Katmanlar, SOLID, kalıp kataloğu, dosya düzeni
  design-dna.md                Renk, tipografi, boşluk, hareket
  adr/README.md                On iki mimari karar
  vendor/                      shadcn, assistant-ui, Vercel kuralları
.claude/
  agents/                      Sekiz ajan rolü
  skills/                      Altı tekrar eden iş
infra/                         Compose, LiteLLM, Makefile
```
