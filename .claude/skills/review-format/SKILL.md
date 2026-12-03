---
name: review-format
description: İnceleme bulgu biçimi ([ÖNEM] başlık / Dosya / Sorun / Çözüm; sonda Koşulan testler ve Doğrulanamayan risk) ve dar inceleme listeleri — sessiz hata, tip tasarımı, FastAPI, React, dış API sözleşmesi, göç. Kod inceleyen ve kapı tutan ajanlara önyüklenir.
---

# İnceleme biçimi ve dar listeler

Ölçüt `docs/ANAYASA.md`'dir; her bulgu bir maddeye (§, ADR) bağlanır. Kişisel zevk bulgu değildir; anayasada karşılığı
olmayan ama ciddi gördüğün risk "Doğrulanamayan risk" ya da öneri olarak ayrı yazılır. Her bulguyu dosyada kendin
doğrula; yazanın özeti kanıt değildir. Övgü yazma. Mimari şüphe (sınır, desen, boyut, çerçeve kullanımı) denetmenin
kapısıdır (§11): not et, `auditor`'a yönlendir.

## Bulgu biçimi

```text
[ÖNEM] <tek satır başlık>
Dosya: <yol>:<satır>
Sorun: <ne yanlış, hangi kural (§ / ADR), somut etki — "kiracı B'nin kaydı dönebilir" gibi>
Çözüm: <somut düzeltme; varsa depodaki doğru örnek ya da ortak yardımcı>
```

Bulgular önem sırasıyla. Rapor şu iki bölümle biter:

```text
Koşulan testler: <komut> → çıkış kodu, özet satırı (koşulmadıysa "koşulmadı" ve neden)
Doğrulanamayan risk: <kanıtlayamadığın ama olası sorun; yoksa "yok">
```

| Önem | Ne zaman | Sonuç |
|---|---|---|
| KRİTİK | Kiracı sızıntısı, yetki atlatma, sır ya da içerik sızıntısı, veri kaybı, geri alınamaz göç | Ret; düzeltilmeden geçmez |
| YÜKSEK | Yanlış davranış, sessiz hata, eksik zorunlu test (§13), dış sözleşme kırılması | Düzeltilmeden geçmez |
| ORTA | Kod standardı (§4.2, ADR-094), bakım yükü, eksik belge | Düzeltilir ya da gerekçeyle ertelenir (TL) |
| DÜŞÜK | Okunabilirlik, ad | Yazana bırakılır |

Denetmen kapı kararını kendi biçimiyle verir (`PLAN SÜRÜMÜ` / `KARAR` satırları `.github/scripts/tl_approval.py`
tarafından okunur); bulgularını bu biçimde yazar.

## Sessiz hata (§4.2.6, §4.3)

- [ ] Geniş yakalama (`except Exception`) ya yeniden yükseltiyor (gerekirse `AppError`) ya da `exc_info` ile loglayıp
      sonucu çağırana açıkça bildiriyor; sessiz `pass` / `continue` / `return` yok.
- [ ] Varsayılan değerle hata örtülmüyor (`or []`, `.get(k, 0)` eksik veriyi "boş" gösteriyorsa bulgu).
- [ ] Hata bir kez, sınırda (adaptör) loglanıyor; olay adı sabit `alan.olay`, değişken `extra=`'da; `extra=` anahtarı
      içerik adı değil (§4.3.6).
- [ ] Dış çağrıda zaman aşımı var; zaman aşımı ve ulaşılamama doğru koda eşleniyor (502 / 503 / 504, ADR-095).
- [ ] Arka plan işinde başarısızlık durum alanına ya da iş kaydına yazılıyor; sayaç / alarm görüyor.
- [ ] Ön yüzde boş `catch`, `onError`'suz `mutate`, hata durumunu göstermeyen ekran yok (`ErrorState`, `InlineError`).

## Tip tasarımı (§4.2.5, §4.2.10, ADR-094)

- [ ] Değer kümesi alanı çıplak `str` değil: sözleşmede `StrEnum`, ön yüzde üretilmiş tipten birleşim.
- [ ] `Any` yalnızca dış sınırda; sözleşmede `Any` alan yok (`backend/tests/test_modules.py`); gereksiz
      `type: ignore` yok; yeni dosya pyright `strict` listesinde.
- [ ] Değişmez veri (`frozen` dataclass, tuple); değişen durum tek sahipte; istek durumu nesne alanında tutulmuyor.
- [ ] Bayrak parametresiyle davranış değiştirme yok; ayrı fonksiyon.
- [ ] `None` dönebilen değer çağıranda açıkça işleniyor; `assert` iş kuralı yerine kullanılmıyor.
- [ ] Ön yüzde elle API tipi yok; tipler `npm run gen:api` üretimi.

## FastAPI (§4, §13 Uç nokta)

- [ ] Router ince: girdi → servis → çıkış şeması (`OutModel.of`); oturum, SQL, iş kararı router'da değil.
- [ ] İzin serviste `actor.require(Perm.X)`; uç `backend/apps/portal_api/api/platform/access_map.py`'de bir izne bağlı;
      rol adıyla karar yok (§7.18).
- [ ] Başka kiracının ya da görülemeyen kaynak 404, kendi kiracısında izin yetersiz 403 (§7.3).
- [ ] Dört test: mutlu yol, yetkisiz, geçersiz girdi, çapraz kiracı.
- [ ] Hata kodu tek HTTP durumlu, docs/03 hata tablosunda, `frontend/src/lib/errors.ts`'te Türkçe karşılığı var.
- [ ] Dış sistemde kaynak yaratıyor ya da tekrarı zararlıysa `Idempotency-Key`; uzun iş kuyrukta, `job_id` döner.
- [ ] Liste ucu sayfalı (`Page`); kısıt uygulanıyor ve değeri yapılandırmadan (§7.10).
- [ ] Sözleşme docs/03'te; ön yüz tipleri yeniden üretilmiş (`backend/tests/test_openapi_contract.py`).

## React (§4.1, §13 Ekran)

- [ ] Dört durum (yükleniyor, boş, hata, dolu) paylaşılan bileşenlerle; boş durum ne yapılacağını söylüyor.
- [ ] Bileşen veri çekmiyor, hook çağırıyor; sorgu anahtarı `api.ts`'te; `mutate` sonrası ilgili sorgu yenileniyor.
- [ ] Görünen metin `t("…")`; kısıt sayısı `useTenantLimits()`'ten, mesajda gömülü sayı yok.
- [ ] İzin `can()` ile; rol adı değişmeziyle karşılaştırma yalnızca `frontend/src/features/users/roles.ts`'te, etiket `frontend/src/lib/roles.ts`'ten.
- [ ] Form react-hook-form + zod; sunucu hatası `applyServerError`; her alanın `label`'ı var.
- [ ] Klavyeyle gezilebilir, odak görünür; tek tuş kısayolu yok; `transition-all` yok.
- [ ] `useEffect` bağımlılıkları doğru; `exhaustive-deps` bastırması gerekçeli.
- [ ] Özellikler birbirini import etmiyor; dosya 400 satırı aşmıyor; sıralanan tablo TanStack Table.

## Dış API sözleşmesi (§6.1 Ç6, §11 Yetki, ADR-095)

- [ ] Dış router, dış şema, hata kodu ya da HTTP durumu değiştiyse `public-api-engineer` onayı var.
- [ ] Alan **eklemek** serbest; alan kaldırmak, yeniden adlandırmak, tipini ya da anlamını daraltmak, durum kodunu
      değiştirmek duyuru ister: docs/03 › Hata biçimi › Dış sözleşme değişiklikleri satırı (ADR-099) (tarih, eski, yeni, uç).
- [ ] Sohbet ucu OpenAI uyumlu gövde ve hata biçimini koruyor; koşu API'si Agent Protocol biçimini izliyor.
- [ ] Dış API sözleşme testi değişikliği kapsıyor (dış alan, kod, durum).
- [ ] Dış istemciye iç ayrıntı (iç servis adı, yığın izi, içerik) sızmıyor; müşteri anahtarı aşağıya geçiyor (§7.6).
- [ ] docs/03 dış bölümü ve örnek istemci güncel.

## Taşıma ve etki (§4.2.12, §10 › Etki haritası)

- [ ] Taşıma / bölme commit'i davranışsız: `git diff --color=always --color-moved=dimmed-zebra` çıktısında taşınan
      bloklar değişmemiş; hata yönetimi, doğrulama, varsayılan değer ve log satırı aynen.
- [ ] Testler yalnızca içe aktarma yolu için değişmiş; beklenti değişmemiş.
- [ ] Dokunulan her tüketici planın etki haritasında ya da commit iletisinde `Tüketici:` / `Yönetici kararı:` satırında
      (ADR-102 madde 2 A); haritada olup dokunulmayan tüketici gerekçeli; davranış değişikliğinin `git grep` ile
      bulunan çağıran / içe aktaran, test, eval ve belge tüketicisi atlanmamış; test beklentisi zayıflatılmamış.
- [ ] Eski yerde yeniden dışa aktarım yok ya da B8 ara adımı olarak işaretli ve kaldırma adımı planda.
- [ ] Sözleşmede ya da ortak yardımcıda karşılığı olan iş yeniden yazılmamış (§6 madde 0).

## Göç (§7.9, §13 Göç)

- [ ] Alembic göçü; geriye uyumlu (ekle → dağıt → kaldır); değer değişikliği iki adım (geniş, sonra dar).
- [ ] Yeni tabloda `multi-tenancy` kontrol listesi tam; tablo §2'de bir modüle atanmış; `docs/02-veri-modeli.md` güncel.
- [ ] `downgrade` yazılmış ya da neden yazılamadığı not edilmiş; test koşusu upgrade → downgrade → upgrade turunu geçiyor.
- [ ] Tek göç başı (`uv run alembic heads`); `down_revision` güncel başa bağlı.
- [ ] Tablo adı f-string ile kurulmamış; SQL anahtar sözcükleri büyük harf.
- [ ] Büyük tabloda uzun kilit ya da tam yeniden yazım riski değerlendirilmiş.
- [ ] DBOS kuyruk satırının çözümlenmesini değiştiriyorsa boşaltarak dağıtım planlı (ADR-096).

## Gizlilik ve model kullanımı (§7)

- [ ] Prompt, araç çıktısı, belge metni log ya da metriğe girmiyor (§7.7); hata mesajı müşteri verisi taşımıyor.
- [ ] Sır kodda, testte, örnek dosyada yok (§7.4); `infra/.env` taranmamış.
- [ ] Denetim kaydı (`audit_log`) iş kanıtı olarak yazılıyor, sistem logunun yerine geçmiyor.
- [ ] Model rol adıyla (§7.5); araç çağrısı tavanı `agent_tool_calls_per_run` gibi kısıttan; yazma aracı varsayılan
      kapalı ve onaylı (§7.8).

ADR gerektiren değişiklikler §10'daki listededir; incelemede geçiştirilmez.
