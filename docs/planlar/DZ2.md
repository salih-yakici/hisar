# DZ2 — Düzenli denetim düzeltmeleri, 2. dalga: koruma testleri ve kod standardı kuralları

**Durum: TL onaylı (2026-11-22 — "Hepsini yap sonra denetmene kontrol ettir . Bitene kadar tüm planı uygula ."), denetmen tasarım kapısı bekliyor.** Kaynak: `docs/denetim/2026-11-22-duzenli-{backend,onyuz,yigin-altyapi}.md` ve
`docs/denetim/2026-11-22-duzenli-kod-standardi-{backend,onyuz}.md`. TL (2026-11-22): "Tüm hepsini düzelt".
Sıra: DZ1 → **DZ2** → DZ3 (güvenlik / sağlamlık) → DZ4 (backend düzeni) → DZ5 (ön yüz düzeni).

**Amaç:** önce kural, sonra temizlik. Bu dalga kodu düzeltmez; standardı makineyle denetlenir hâle getirir. Her
kural bugünkü ihlalleri **taban listesine** yazar (dosya → sayı ya da dosya → öğe); liste yalnızca küçülebilir,
yeni ihlal kırmızıdır (§15 cırcır). DZ4 / DZ5 temizledikçe taban listesi kısalır, sonunda kural tam yasağa döner.

Yeni teknoloji yok: ruff (kurulu) kural genişletmesi, pytest + `ast`, Vitest `architecture.test.ts`, eslint
(kurulu) kuralları. Taramalar kendi kısa testlerimiz; `knip` / `jscpd` kullanılmaz (aşağıda TL kararı).

## A. Backend mimari korumaları (adım 1)

1. `SERVICES` ve `TABLE_PROCESSES` `apps/*/main.py`'den türetilir (bugün 10 süreçten 6'sı dışarıda). `worker`
   ve `backends.py` → `dependencies.py` adlandırması; ölü `api_bridge` girişi düzelir.
2. Domain kuralı **açık liste**: yalnızca stdlib + `hisar_core` + `modules.*.contract` (TL kararı, aşağıda).
   Bugünkü ihlaller taban listesinde; DZ4'te ayrıştırıcılar `knowledge/adapters/parsers/`'a taşınır.
3. `services → adapters / repositories` yasağı (bugün yakalanmıyor; `api_connections_service.py:22`).
4. ops-api / taban listeleri `(dosya, import)` düzeyine iner (yeni import'u engeller).
5. B2 testi `apps/`'in bağlama dışı dosyalarına ve `*/ports/*.py`'ye de uygulanır; `test_modules.py:277` K3.
6. §4 katman tablosuna harness `services/` → LangChain / LangGraph istisnası yazılır (§6.1 ile uyum, anayasa metni).

## B. Backend kod standardı kuralları (adım 2–3)

Kod standardı denetimindeki S1–S12, `tests/test_code_standard.py` ve ruff:

- **S1 ruff:** `PLR2004` (0/1/-1/"" serbest), `FBT001/002`, `PLW0603`, `N`, `RUF100`, `BLE`, `C901`/`PLR0915`
  (eşikli). Ruff'ın taban listesi olmadığından test ruff JSON çıktısını dosya → sayı tabanıyla karşılaştırır.
  106 kullanılmayan `noqa` bu adımda silinir (RUF100 temiz başlar).
- **S2** DBOS uygulama / kuyruk / iş akışı adları `ast.Constant` olamaz, depoda tek atama. **S3** `x-hisar-*`
  başlıkları yalnızca `hisar_core`'da, birer kez. **S4** hata kataloğu: her kod tek HTTP durumu, docs/03 "HTTP"
  sütunuyla aynı; aynı kod iki dosyada tanımlanamaz. **S5** aynı (ad, değer) sabiti tek dosyada. **S6**
  `contract/` ve `domain/` dataclass'larında `status|state|kind|mode|level|target|channel|outcome|identity_mode`
  çıplak `str` olamaz. **S7** kopya blok testi (normalleştirilmiş 6 satır pencere). **S8** `timeout=` vb. sayı
  değişmezi alamaz. **S9** `os.environ` yalnızca `hisar_core/config.py`, `vault.py`, betikler. **S10** portal
  şemalarında elle `x=v.x` sayısı dosya başına taban. **S11** adaptör dosya öneki = sınıf öneki, `Db*` yasak.
  **S12** `limiter.hit` ilk argümanı `RateBucket`, pencere adlı sabit.
- `infra/` altındaki Python (bao_admin, env_secrets, hisar_guard, drill, gpu, sandbox denetimleri, mcp-demo) CI
  ruff'ına girer (yığın denetimi 19).
- **Tür denetleyicisi** (TL kararı): CI'a girer, modül modül açılır (taban: denetlenen modül listesi büyür).

## C. Ön yüz korumaları ve kod standardı (adım 4–5)

`architecture.test.ts` ve eslint; genel denetimdeki 17. bulgu ve kod standardı S1–S17:

- İnce rota (rota başına satır / hook sınırı), ham `fetch` yalnızca `lib/api`, tek tuş kısayolu taraması
  (`window.addEventListener("keydown"` + tek karakter), `queryKey: [` satır içi yasak (S14), izin denetimi yalnızca
  `can()` / `hasPerm` (ham `includes("platform.`)), elle yazılmış API tipi (`lib/chat/types.ts` benzeri) yasak.
- **S1** `text-[\d` yasak (`components/ui`, `features/landing` hariç); **S2** renk literali yalnızca `index.css`,
  `landing.css`, izinli logolar; **S3** ham Tailwind paleti izin listesinde; **S4** `role="alert"` yalnızca
  `components/shared`; **S5** `alert-dialog` yalnızca `confirm-dialog`, `sheet` yalnızca `side-panel`; **S6**
  `Intl` / `toLocale…` / `"tr-TR"` / `createObjectURL` yalnızca `lib/format|dates|download`; **S7**
  `refetchInterval` / `staleTime` / zamanlayıcı sayı literali almaz; **S8** depolama yalnızca `lib/storage.ts` +
  `lib/session-state.ts`, anahtar `STORAGE_KEYS`'ten; **S9** durum / ton haritası `Record<string,` olamaz;
  **S10** `status|state|kind|tone|role: string` yasak; **S11** kısıt kaynaklı sınır `useTenantLimits()`'ten,
  mesajda sayı gömülmez; **S12** dosya adı = ana bileşen; **S13** `features/<x>/` kök adları; **S15** JSON
  kaynaklı haritalar `Record<(typeof x)[number], …>` (docs/10'a kural); **S16** `lib/` ve `components/shared`
  dışa aktarımı kullanılır (kendi taramamız); **S17** kopya blok eşiği (kendi taramamız).
- `cn` tek içe aktarma yolu; `react-hooks/exhaustive-deps` bastırmaları için gerekçe zorunlu.

## C2. TL kararlarının yeni koda bağlanması (adım 5)

- **pyright:** CI'da; yeni modül ve yeni dosya strict'e girer, taban listesi yalnızca eski dosyaları tutar.
- **Saat dilimi:** `Europe/Istanbul` / `ZoneInfo("…")` / `AT TIME ZONE '…'` değişmezi yalnızca ayar dosyasında
  (AST + regex testi).
- **Tablo:** ön yüzde `<table>` üzerinde elle sıralama (`sort(` + başlık tıklaması) yasak; sıralanabilir tablo
  `@tanstack/react-table` (architecture.test).
- **Güvenlik taraması:** pip-audit ve npm audit her push'ta; yeni bağımlılık bulgusuz girer.
- ANAYASA §8 satırları (pyright, TanStack Table kurulu, pip-audit / npm audit / Trivy) ve §4.2 kod standardı
  bölümü; denetmen kapısı yeni planları bu kurallara göre denetler.

## D. Belge (adım 6)

docs/10 ve ANAYASA §4.2 / §4.1'e "Kod standardı" alt bölümü: her kural, gerekçe, denetleyen test. ADR-094
(taban listeli kod standardı). Mimari harita (koruma katmanı satırı).

## E. Kararlar (plan onayı önerileri de onaylar)

| Karar | Önerim |
|---|---|
| Tür denetleyicisi | **karar verildi: pyright** (TL, 2026-11-22) |
| Domain kuralının açık listeye genişletilmesi (anayasa değişikliği) | evet |
| 400 satır sınırı testlere | hayır; yerine `fakes.py` sözleşme başına bölünür (DZ3) |
| knip / jscpd | hayır; kendi kısa taramalarımız (S16, S17, backend S7) |

## F. Doğrulama

Adım başı commit. Her kural için bir "kırmızı örnek" testi (kuralın ihlali gerçekten yakaladığı, geçici dosyayla).
ruff (backend + evals + infra), pytest (pipefail), `prettier --check src e2e`, `tsc -b --noEmit`, `eslint src
--quiet`, `vitest run`. Teslimde denetmen teslim kapısı.
