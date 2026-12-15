# OJ — orjson açıklarından çıkış (LangChain zincirini yükselt)

Sürüm 1 · 2026-12-15 · ADR-105 tek sayfa plan

## Amaç

`backend/uv.lock`'taki orjson 3.12.0'da dört açık var: PYSEC-2026-4403, 4404, 4405 ve 4406. Bunlar JSON
yazma (dumps) ve okuma (loads) sırasında bellek taşması ve serbest bırakılmış belleğin kullanılması hataları.
Düzeltilmiş orjson sürümü yok; en son sürüm 3.13.0 da etkileniyor. Bu yüzden `main`'deki CI'ın güvenlik
taraması 2026-12-14'ten beri kırmızı.

orjson'u kendi kodumuz kullanmıyor; onu getiren üç paket var: langgraph-checkpoint-postgres, langgraph-sdk ve
langsmith. Bu paketlerin son sürümleri orjson yerine **meteorjson** kullanıyor. meteorjson, Trail of Bits'in
orjson çatalı; lisansı orjson ile aynı. Üç paketi yükseltince orjson bağımlılıklardan tamamen çıkıyor. Süreli
istisnaya gerek kalmıyor.

## Kabul ölçütleri

1. `backend/uv.lock`'ta orjson yok. `infra/security/pip-audit.sh` üç kilitte de "No known vulnerabilities"
   veriyor (çıkış 0).
2. Sürümler: langgraph-checkpoint-postgres 3.3.0 (`pyproject.toml`'da sabit), langgraph-sdk 0.4.17 ve langsmith
   0.16.12 (kilitte). Başka paket değişmiyor.
3. Tam backend takımı yeşil (pyright dahil). PR'da CI'ın bütün işleri yeşil.
4. Davranış değişmiyor: checkpoint ve store şeması aynı, göç yok.

## Ön doğrulama (plan onayından önce bir kez koşuldu; depo dışında, commit yok)

`scratchpad/oj` geçici kopyasında `main` @ 655422f3 üzerinde:

- `uv lock --upgrade-package` komutunun sonucu yalnızca şu değişiklikler oldu: 3 paket güncellendi, meteorjson
  eklendi, orjson çıkarıldı. Diff 2 dosya: `pyproject.toml` 1 satır, `uv.lock` 64 satır.
- `pip-audit.sh`: üç kilitte de açık yok.
- Checkpoint `MIGRATIONS` (10), store `MIGRATIONS` (4) ve `VECTOR_MIGRATIONS` (3) SQL metinleri 3.1.3 ile
  karakter karakter aynı (yalnızca lambda adresleri farklı). Bizim göçlerimiz (0051, 0068, 0080) geçerli kalıyor.
- meteorjson 3.13.0 tekerleği yalnızca şunları içeriyor: `__init__.py`, `.pyi` ve tek bir `.so`. Ayrıca üç
  lisans dosyası ve bir CycloneDX SBOM var. `.so` içinde URL ya da ağ dizgisi yok. Kaynak
  github.com/trailofbits/meteorjson.
- Tam backend takımı yeni sürümlerle: 4795 geçti, 12 atlandı, 0 hata (pyright dahil; main'deki sayıyla aynı).

## Etki haritası

- `git grep -n "3\.1\.3"` (tarihçe hariç). İlgili sonuçlar:
  - `backend/pyproject.toml:27`: güncellenir.
  - `docs/ANAYASA.md:587` (§8 checkpointer satırındaki sürüm): güncellenir.
  - `backend/migrations/versions/0080_store_vectors.py:6`: değişmez, çünkü o göçün yazıldığı sürümü kaydeden
    tarihçe cümlesi.
  - Diğer eşleşmeler (OIDC 3.1.3.7, `docs/guvenlik` raporu) ilgisiz ya da tarihçe.
- `git grep -n -iE "orjson|langsmith"`: kodda orjson yok. langsmith yalnızca şu yerlerde geçiyor:
  `gateway_model.py` (`LangSmithParams` tipi, langchain-core'dan geliyor, değişmez) ve
  `test_compose_hardening.py` (izleme kapalı ortam değişkeni, değişmez).
- Sözleşme, dış API, üretilen şema ve saklanan veri değişmiyor. Checkpoint satırlarının biçimi paketin serde
  katmanında; `MIGRATIONS` aynı. Okuma ve yazma tam takımdaki checkpoint testleriyle sınanıyor.

## Riskli alanlar

- **Güvenlik:** tedarik zinciri. meteorjson yeni (tek sürüm, 2026-12-09). Ön doğrulamada paket içi incelendi;
  security'nin tasarım kapısında görüşü alınacak (§11: yeni dış bağımlılık).
- **Veri:** checkpoint ve store şeması değişmiyor (ölçüldü). Sunucuda göç yok. `update.sh` kilit değişikliğiyle
  backend imajını yeniden kurar.
- **Kiracı, dış API, kalite:** dokunuş yok.

## Modül ve sözleşme

harness (checkpointer adaptörü) yalnızca bağımlılık sürümü üzerinden etkileniyor; kod değişmiyor. Sözleşme ya da
şema taslağı yok.

## Adımlar

| # | İş | Sahip | Test |
|---|---|---|---|
| 1 | `pyproject.toml` checkpoint sürümü 3.3.0; `uv lock --upgrade-package` (3 paket); §8 satırı 3.3.0 | platform-engineer (anayasa satırı aynı commit'te) | `pip-audit.sh`, tam backend takımı (bir kez, teslimden önce) |

## Hazır çözüm notu (§6)

Hazır çözüm bu: zincirin kendi yükseltmesi. Kendi kodumuz yok, istisna yok. Yama değildir, çünkü yalnızca
bağımlılık sürümü değişiyor ve paketler kendi mekanizmalarıyla kullanılıyor.

**Geri dönüş:** sorun çıkarsa iki commit geri alınır. Ardından orjson için `infra/security/pip-audit-ignore.txt`
dosyasına süreli istisna yazılır (ayrı plan).

## TL soruları

1. §8 tablosunda checkpointer sürümünü 3.1.3'ten 3.3.0'a çıkarmak için ADR yazılmasın; satır plan onayıyla
   güncellensin. Bileşen ve karar (ADR-064) aynı kalıyor. **Öneri: evet, ADR yok.**
2. meteorjson §8'e girmesin. orjson da girmiyordu; ikisi de dolaylı bağımlılık. **Öneri: evet, girmesin.**
