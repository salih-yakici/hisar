# Anayasa değişikliği incelemesi, 2. tur — ANAYASA §4 + ADR-094 ek 7 (DZ4 + DZ5 teslim bulgu 1–2)

Tarih: 2026-11-23 · Denetmen · Commit `d46f5698` (önceki tur `e527af23`, ŞARTLI UYGUN:
`docs/denetim/2026-11-23-dz45-anayasa-incelemesi.md`)

```
PLAN SÜRÜMÜ: d46f5698 — docs/ANAYASA.md §4 satır 192–194, docs/adr/README.md ADR-094 ek 7 (Reddedilenler, Geri dönüş
             koşulu). TL onay satırı commit iletisinde var. `git diff d46f5698 HEAD -- docs/ANAYASA.md docs/adr` boş.
KARAR: UYGUN
ÖZET: 1. turun iki şartı metne girdi. Değişiklik yalnızca bu iki şartı kapsıyor; yeni muafiyet, kapı daraltması ya da
çelişki yok.
```

## Şartların karşılanması

1. **Şart 1 (§12, ADR biçimi): karşılandı.** ADR-094 ek 7'de artık reddedilenler ve geri dönüş koşulu var.
   - Reddedilenler: (b) yapı değişikliği ve kopyaları domain'de tutmak, gerekçeleriyle.
   - Geri dönüş koşulu iki dala ayrılıyor. `ratelimit` modül düzeyinde IO ya da IO taşıyan bir içe aktarma alırsa
     `SERVICES_CORE_NAMES` kalkar. `digest` / `json_values` stdlib dışı ya da IO taşıyan bir içe aktarma alırsa
     `DOMAIN_CORE`'dan çıkar.
   - Geri dönüşün kendisinin de anayasa değişikliği olduğu yazılı; bu, kapıyı daraltmıyor.
2. **Şart 2 (§4, yoruma açık ifade): karşılandı.** Değişiklik parantezi artık altı listenin hepsini sayıyor:
   `DOMAIN_CORE`'a ekleme, `DOMAIN_CORE_NAMES`, `SERVICES_DENIED_CORE`'dan çıkarma, `SERVICES_CORE_NAMES`,
   `SERVICES_EXTRA`, `APPS_LAYERS`. Kopya listesiyle simetrik.

## Yeniden tarama

- 1. turdaki IO ölçümleri hâlâ geçerli: `d46f5698` kodu değiştirmiyor, yalnızca 3 belge dosyası değişti.
- §1.1, §4.2 (satır 311) ve §15.32 ile çelişki yok.
- CLAUDE.md, rol dosyaları ve skill'lerde ilgili ad yok.

## BULGULAR

Yok.

## Kod adımı için koşullar (teslim kapısında bakılır; 1. turdan devreder)

- `tests/arch_rules.py`: `DOMAIN_CORE`'a `"hisar_core.json_values"` girer. Belge dizesindeki değişiklik listesi
  (satır 4–5) §4'teki altı listeyle aynı olur.
- Bütün daraltıcı kopyaları silinir, `modules/conversations/contract/threads.py` dahil. Çağıranlar
  `hisar_core.json_values`'u kullanır.

## ÖNERİLER (karar etkilemez)

1. Geri dönüş koşulu makineyle ölçülebilir: `hisar_core.ratelimit` içe aktarılınca `redis` yüklenmiyor olmalı,
   DOMAIN_CORE modülleri yalnızca stdlib ve DOMAIN_CORE içe aktarmalı.
2. §4 "Services:" cümlesi adla istisnayı da anabilir (1. tur öneri 1).
