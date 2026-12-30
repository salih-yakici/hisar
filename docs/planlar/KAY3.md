# KAY3 — Koşu ayrıntısı kaydının son düzeltmeleri

**Durum: sürüm 2 (2026-12-30), TL onaylı.** TL sürüm 1'i gördü; "Yani jsonun küçük bir parçasını göster" ve "Tamam hepsini bitir … komple yap bitir" dedi. Dayanak: `docs/denetim/2026-12-30-kay.md` §12, §14–16. Taban: main `e51367b1`.

## Amaç
Kayıt açılmadan önce kalan üç eksiği tek seferde kapatmak. Kayıt bugün kapalı.

## Kabul ölçütleri
1. Sonuç ne kadar büyük olursa olsun yalnız baştaki parçası işlenir ve yazılır (bugünkü sınır, en çok 2.000 karakter). Büyük sonuç bütünüyle çözülmez, öteki konuşmaları bekletmez. Parçadaki `{"name": "password", "value": "…"}` çiftinde değer gizlidir; JSON kesilmiş ya da önünde metin olsa da. Asistanın cevabı değişmez.
2. Kayıt kapalıyken geçmiş paneli: "Sohbetlerini yalnızca sen görürsün; kurum yöneticisi sorularını ve cevaplarını göremez." Kayıt açıkken metin değişmez. Eski kaydın durduğu ayrıca yazmaz (öneri kabul).
3. Koleksiyon sohbeti ve asistan düzenlemedeki deneme: "Sohbetlerin bir süre sonra otomatik silinir."

## Kararlar
| Konu | Karar |
|---|---|
| Büyük sonuç | `domain/run_detail.py` › `_without_pairs`'in sonuç metnindeki bütün JSON çözümü kalkar; metin var olan sınır + pay ile kesilip guard'a gider |
| Ad / değer çifti (metin) | `hisar_core/log.py`'deki tek sır listesine desen: `name` / `key` değeri sır adıysa aynı nesnedeki `value`. İki sıra, tek ve çift tırnak, kaçışlı tırnak, girintili JSON; kapanmamış değer sona kadar. Kesim ve log aynı aralığı kullanır |
| Yapılandırılmış girdi | Değişmez: alan alan bakılır, değer guard'a gitmez |
| Hazır çözüm (§6) | Kısmi JSON çözümü (`pydantic_core`) denendi: kesik ekte hata veriyor, adı kesilen çiftte değeri açık bırakıyor. Var olan desen listesi genişler, yeni kütüphane yok |
| Kapanınca cümle | Yalnız metin; sunucudan yeni bilgi ve sorgu yok |
| Kalan sınır | Adı kesimin dışında kalan çift, YAML ve metin içinde metin JSON; docs/07'de yazılır |

Riskli alan: kişisel veri ve log gizlemesi (security görüşü). Göç, izin, sözleşme, üretilen şema, dış API, modele giden metin değişmez.

## Etki haritası
| Ad | Tüketici | Adım |
|---|---|---|
| `secret_spans`, `redact` | bütün servislerin logları (yalnız daha çok gizler), guard `excerpt`; `test_log.py`, `test_excerpt.py`, 200 ms testi | 1 |
| `_without_pairs` | `RunDetailLog.set_result`; `test_run_detail_recorder.py`, `test_run_detail_capture.py`; docs/07 | 2 |
| Kayıt kapalıyken cümle | `lib/tenant-limits/hooks.ts`, `locales/en/common.json`, `chat-panel.test.tsx`, docs/10 | 3 |
| "Bir süre sonra otomatik silinir." | `conversation-bar.tsx`, `locales/en/common.json`, `chat-panel.test.tsx` | 3 |

## Adımlar
1. **platform-engineer:** sır listesine çift deseni; testler (her kesim konumu, iki sıra, kesik JSON, önünde metin, alarm alanları, süre).
2. **agent-engineer** (1'den sonra): sonuçta bütün çözüm kalkar; testler; docs/07.
3. **frontend-engineer:** iki cümle, İngilizceleri, testler, docs/10.

Sonda tek tam koşu ve teslim kapısı (reviewer, security, denetmen).

## Sunucu denemesi (TL için; bu işin dışında)
**Ne zaman:** hukuk metni hazır ve teyidin kayıtta olduktan sonra. Deneme kurulum anahtarını açmayı gerektirir; anahtar açıkken her kurumun sahibi kaydı açabilir. Bu yüzden deneme bitene kadar yalnız deneme kurumunda aç. Komutlar okur, veri değiştirmez; anahtar ve portal adımları hariç.

1. `~/hisar/infra/.env` içinde `RUN_DETAIL_ENABLED=true` yap, sonra:
```bash
cd ~/hisar/infra && make guard-check && make up-app
```
2. Portalda deneme kurumunda Ayarlar › Kurum › Koşu ayrıntısı kaydı'nı aç. **Yeni** bir sohbette kod çalıştıran asistana yaz: "Python ile şunu yazdır: deneme@ornek.com ve parola = gizli123". Bir dakika sonra Analitik › Koşular'da o koşuyu aç. Beklenen: e-posta ve parola maskeli.
3. Kayıt, denetim satırı ve sayaç. Beklenen: son satırda `acik_eposta` ve `acik_parola` `f`; koşuyu her açışına bir denetim satırı; `written` en az 1, öteki sonuçlar yok ya da 0:
```bash
docker compose exec -T postgres psql -U hisar -d hisar <<'SQL'
SELECT tenant_id, run_id, created_at, steps::text LIKE '%deneme@ornek.com%' AS acik_eposta,
       steps::text LIKE '%gizli123%' AS acik_parola
FROM run_details ORDER BY created_at DESC LIMIT 3;
SELECT created_at, resource AS kosu FROM audit_log
WHERE action = 'run.detail_viewed' ORDER BY created_at DESC LIMIT 3;
SQL
docker compose exec -T agent-service python -c "import urllib.request as u; print(*[s for s in u.urlopen('http://127.0.0.1:9464/metrics').read().decode().splitlines() if s.startswith('hisar_run_detail_total')], sep='\n')"
```
4. Toplu maske sürerken koruma denetimi. `KURUM`'a 3. adımdaki `tenant_id`'yi yaz. İlk ölçüm boşta, ikincisi yük altında. Beklenen: iki `en uzun` arasındaki fark en çok 200 ms ve yük satırında yalnız `200`:
```bash
KURUM=<tenant_id>
olc() { docker compose exec -T portal-api python - "$KURUM" <<'PY'
import sys, time, httpx
from apps.portal_api.config import get_portal_settings
s = get_portal_settings()
body = {"tenant_id": sys.argv[1], "side": "input", "text": "merhaba", "policy": {}}
times = []
with httpx.Client(base_url=s.guard_service_url, headers={"x-hisar-service-token": s.guard_service_token}, timeout=10) as c:
    for _ in range(40):
        t = time.perf_counter(); c.post("/internal/check", json=body).raise_for_status()
        times.append((time.perf_counter() - t) * 1000); time.sleep(0.1)
print(f"ortanca {sorted(times)[20]:.0f} ms, en uzun {max(times):.0f} ms")
PY
}
olc
docker compose exec -T agent-service python - "$KURUM" <<'PY' &
import collections, sys, time, httpx
from apps.agent_service.config import get_agent_settings
s = get_agent_settings()
body = {"tenant_id": sys.argv[1], "limit": 2000, "texts": ["1" * 2500] * 20}
seen, end = collections.Counter(), time.monotonic() + 40
with httpx.Client(base_url=s.guard_service_url, headers={"x-hisar-service-token": s.guard_service_token}, timeout=30) as c:
    while time.monotonic() < end:
        seen[c.post("/internal/mask-batch", json=body).status_code] += 1
print("yük:", dict(seen))
PY
sleep 5; olc; wait
```
5. Biri tutmazsa `.env`'de `RUN_DETAIL_ENABLED=false` yap, `make up-app` koş ve çıktıyı gönder.
