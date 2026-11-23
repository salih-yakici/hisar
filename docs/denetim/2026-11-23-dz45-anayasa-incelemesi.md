# Anayasa değişikliği incelemesi — ANAYASA §4 + ADR-094 ek 7 (DZ4 + DZ5 teslim bulgu 1–2)

Tarih: 2026-11-23 · Denetmen · Commit `e527af23` (taban `f8dee4dd`)

```
PLAN SÜRÜMÜ: e527af23 — docs/ANAYASA.md §4 katman tablosu (satır 184–194), docs/adr/README.md ADR-094 ek 7,
             docs/denetim/2026-11-23-tl-karar-dz45-teslim.md. TL onay satırı commit iletisinde var.
KARAR: ŞARTLI UYGUN
ÖZET: Metin TL kararını ("Anayasaya yaz", "Domain'e izin ver") ve teslim kaydı bulgu 1 (a) ile bulgu 2'yi karşılıyor.
Üç çekirdek öğe ölçümle IO'suz. arch_rules.py makine kopyası metinle hizalanabilir. İki küçük eksik var: ADR eki
§12'nin istediği "reddedilenler" ve "geri dönüş koşulu"nu yazmıyor, §4'ün değişiklik listesinde DOMAIN_CORE_NAMES yok.
```

## Ölçümler

| denetim | sonuç |
|---|---|
| `hisar_core/digest.py` | yalnızca `hashlib`, `json`, `collections.abc`, `typing`; iki saf işlev; IO yok |
| `hisar_core/json_values.py` | yalnızca `typing.TypeGuard`; iki `isinstance` daraltıcısı; IO yok |
| `hisar_core/ratelimit.py` `RateBucket`, `PER_*` | dondurulmuş dataclass ve tam sayı sabitleri, saf. `redis.asyncio` yalnızca `TYPE_CHECKING` altında |
| `uv run python -I -c "import hisar_core.ratelimit, hisar_core.digest, hisar_core.json_values"` | `redis` / `redis.asyncio` yüklenmedi (`False False`); yüklenen yalnızca bu üç modül ve `hisar_core` |
| `tests/arch_rules.py` `services_allows` | `from hisar_core.ratelimit import RateBucket, RedisRateLimiter` ve `import hisar_core.ratelimit` hâlâ ihlal: ad kümesi `SERVICES_CORE_NAMES`'in alt kümesi değil ya da boş. Metindeki "sayaç işlevleri ve Redis erişimi yasak kalır" makinede doğru |
| `uv run pytest -q tests/test_architecture.py tests/test_modules.py` (HEAD) | 95 passed, 10 skipped |
| hizalama | `DOMAIN_CORE`'da `hisar_core.digest` var, `hisar_core.json_values` yok (beklenen, kod adımı). `DOMAIN_CORE_NAMES` ve `SERVICES_CORE_NAMES` metinle birebir |

## TL kararı ve teslim kaydıyla karşılaştırma

- **Bulgu 1 → "Anayasaya yaz":** teslim kaydındaki seçenek (a). `digest` DOMAIN_CORE'a, `RateBucket` / `PER_*`
  adla services'e girdi. Seçenek (b) seçilmedi; bunun kaydı ADR'de yok (şart 1).
- **Bulgu 2 → "Domain'e izin ver":** `json_values` DOMAIN_CORE'a girdi. ADR kopyaların silineceğini ve tek kaynağı
  yazıyor. Voice `as_object` / `as_array` ve `gateway_errors.py` `cast`'leri kod işi; metin değişikliği gerektirmiyor.
  `json_values` modül düzeyinde izinli, bu yüzden aynı dosyaya eklenen her şey domain'e açılır (öneri 2).
- **Bulgu 6 → "Standart kipte kalsın":** yalnızca TL karar kaydında. Anayasa metni değişmiyor, ADR gerekmiyor
  (§8 değişmiyor, yeni bağımlılık yok). Doğru.

## Çelişki taraması

- **§1.1:** Adla istisna, yasaklı bir modülün saf adlarını açıyor. Kuralı daraltmıyor, IO adı yasak kalıyor.
  `DOMAIN_CORE_NAMES` ile aynı mekanizma, yeni bir özel durum dalı yok. TL kararı ve anayasa metni olduğu için yama
  sayılmaz.
- **§4.2 (satır 311):** "hız sınırı `RateBucket` ile (S2–S12)" kuralı servislerin `RateBucket`'ı görmesini zaten
  gerektiriyordu. Yeni metin bu kuralla tutarlı, eski metinle §4.2 çelişkiliydi; bu çelişki kapandı.
- **§15.32:** domain ve services tabanları boş, kural tam yasak. Yeni izinler tabana satır eklemiyor, listeyi
  açıkça genişletiyor (§1.1 madde 5 değil). Çelişki yok.
- **§4 "Domain:" ve "Services:" paragrafları:** IO listesinde `ratelimit` duruyor, `digest` ve `json_values` yok.
  "Services: `SERVICES_DENIED_CORE` = …" cümlesi adla istisnayı anmıyor. Bağlayıcı olan tablo olduğu için çelişki
  yok (öneri 1).
- **CLAUDE.md, rol dosyaları, skill'ler:** DOMAIN_CORE / SERVICES_CORE_NAMES / ratelimit / digest / json_values
  anılmıyor (grep). Çelişki yok.

## BULGULAR (önem sırasıyla)

1. **[ANAYASA §12 "ADR gerekenler", satır 723–726] `docs/adr/README.md` ADR-094 ek 7: reddedilenler ve geri dönüş
   koşulu yok.** Kanıt: §12 "bu anayasanın değişmesi … Biçim: karar, gerekçe, reddedilenler, **geri dönüş
   koşulu**". Ek 7'de karar, gerekçe ve sonuç var, öteki ikisi yok. Teslim kaydı bulgu 1 (b) gerçek bir alternatifti:
   `RateBucket` / `PER_*`'ı yasaklı olmayan saf bir çekirdek dosyaya taşımak, kanonik özet çağrısını servise taşımak.
   Bulgu 2'de kopyaları domain'de tutmak da reddedilen seçenek. Düzeltme: eke bir "Reddedilenler" cümlesi girer
   ((b) ve neden seçilmediği; kopyaları tutmak §1.1 madde 3 / 5). Bir de "Geri dönüş koşulu" girer, örneğin:
   "`hisar_core.ratelimit`'in modül düzeyinde çalışma anı IO bağımlılığı olursa ya da `RateBucket` / `PER_*` IO
   taşırsa adla istisna kalkar, tip saf bir dosyaya taşınır. `digest` / `json_values` stdlib dışı ya da IO taşıyan
   bir içe aktarma alırsa DOMAIN_CORE'dan çıkar."

2. **[ANAYASA §4 satır 192–194; inceleme madde 1, yoruma açık ifade] Değişiklik listesinde `DOMAIN_CORE_NAMES`
   yok.** Kanıt: commit kopya listesine `DOMAIN_CORE_NAMES`'i ekledi. Değişiklik parantezi ise hâlâ "(`DOMAIN_CORE`'a
   ekleme, `SERVICES_DENIED_CORE`'dan çıkarma, `SERVICES_CORE_NAMES`, `SERVICES_EXTRA`, `APPS_LAYERS`)". Kardeş
   liste `SERVICES_CORE_NAMES` sayılıyor, `DOMAIN_CORE_NAMES` sayılmıyor. Bu asimetri, adla domain izni eklemenin
   anayasa değişikliği sayılmadığı biçiminde okunabilir. Bu tam bulgu 1'in kök nedenine benzer bir yol. Düzeltme:
   parantezin `DOMAIN_CORE_NAMES` dahil altı listenin hepsini saymalı.

## Kod adımı için koşullar (bu kararın parçası değil; teslim kapısında bakılır)

- `arch_rules.py`: `DOMAIN_CORE`'a `"hisar_core.json_values"` girer. Modül belge dizesindeki değişiklik listesi
  §4 metniyle aynı olur (bugün `SERVICES_CORE_NAMES` ve `DOMAIN_CORE_NAMES` yok, satır 4–5). `DOMAIN_CORE`'daki
  `# DZ4 adım 8` yorumu ADR-094 ek 7'ye işaret eder.
- Kopyaların hepsi silinir. Bunlara domain dışındaki `modules/conversations/contract/threads.py` da dahil; ADR
  "domain dosyasına" diyor ama teslim kaydı bulgu 2 bu dosyayı da sayıyor.

## ÖNERİLER (karar etkilemez)

1. §4 "Services:" cümlesine "(`SERVICES_CORE_NAMES` adları hariç)" eklenebilir. Tablo bağlayıcı, ama aynı paragrafta
   iki farklı okuma kalmamalı.
2. `SERVICES_CORE_NAMES`'in IO'suzluğu `ratelimit.py`'deki `TYPE_CHECKING` korumasına dayanıyor. Bir mimari testi
   bunu ölçebilir: `hisar_core.ratelimit` içe aktarılınca `redis` yüklenmiyor olmalı. Bu, geri dönüş koşulunu
   makineye bağlar. Aynı biçimde DOMAIN_CORE modüllerinin yalnızca stdlib ve DOMAIN_CORE içe aktardığını ölçen bir
   test, `json_values` / `digest`'in ileride IO almasını yakalar.
3. Teslim kaydı bulgu 1 (b) yapısal olarak daha temizdi (yasaklı modülde istisna yerine saf dosya). TL (a)'yı seçti;
   ileride `ratelimit.py` bölünürse adla istisna kaldırılabilir.

## Yeniden inceleme koşulu

Şart 1 ve 2 TL onay satırlı bir commit'le metne girer, ardından denetmen yeniden çağrılır. Şartlar karşılanmışsa
UYGUN verilir. ŞARTLI UYGUN kod izni değildir (§10). `arch_rules.py` hizalaması ve kopyaların silinmesi UYGUN'dan
sonra yapılır.
