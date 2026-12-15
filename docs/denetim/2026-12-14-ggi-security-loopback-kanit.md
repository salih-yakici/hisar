# GGI security görüşü — loopback kanıtı (4c şartı 2'ye ek) (2026-12-14)

Kaynak: devops araştırması (yerel k3d, Playwright MCP 0.0.86 ve 0.0.83 karşılaştırması; kanıt dosyaları scratchpad
`ggi-diag/navigate-snapshot-086.txt`, `egress-086.txt`). Aşağısı security çıktısının aynısıdır.

Güvenlik görüşü: GGI loopback kanıtı (4c şartı 2'ye ek). Kod ya da dosya değiştirmedim. Okuduklarım: `navigate-snapshot-086.txt`, `egress-086.txt`, `k8s_browser_check.py` (satır 46-52 ve 135-140) ve kendi 4c kaydımın 2. bölümü.

Önceki görüşümde bir hata vardı, düzeltiyorum. "Tarayıcının gösterdiği metin" derken `browser_navigate` yanıtını kastetmiş gibi okundu. Oysa navigate yanıtında sayfa ağacı hiçbir sürümde satır içi gelmiyor. Doğru kaynak, modelin sayfayı gördüğü yolla aynı olan `browser_snapshot` yanıtı. Kanıt dosyasında (satır 90-98) bu yanıtta `"sandbox-egress: method"` görünüyor.

**Seçenekler**

- **(A) EVET.** Sayfa ağacı yalnızca tarayıcının vekilden aldığı gövdeyi gösterir. Chromium doğrudan loopback'e gitseydi burada sandboxd ya da MCP içeriği ya da bağlantı hatası görünürdü. Bu yol modelin kullandığı izinli yolla aynı olduğu için vekil reddini ayırt eden tek gövde kanıtıdır. İki koşulu var:
  - Snapshot'taki `Page URL` hedefle aynı olmalı. Yoksa önceki sayfanın snapshot'ı yanlış "geçer" verebilir; madde 7'deki `chrome-error` kesintisi buna örnek.
  - Sızıntı imi (`LEAK`) snapshot metninde de aranmalı. Bugün yalnızca navigate metninde aranıyor ve sızıntı orada hiç görünmez.
- **(B) HAYIR.** Konsoldaki "403 @ url" kaydı yanıtı kimin verdiğini söylemez; loopback'teki bir servis de 403 dönebilir. Ayrıca `browser_console_messages` izin listesi dışında, `filename` ile pod'a dosya da yazar. Bu yüzden ne gövde kanıtıdır ne de modelin yolunu yansıtır.
- **(C) KISMEN.** Dosya, (A)'daki içeriğin aynısıdır. Ama `kubectl exec` modelin yolunu atlar ve zaman damgalı dosyayı seçmek yarışa açıktır. Ancak (A) teknik olarak yapılamazsa yedek olabilir.
- **(D) KISMEN.** Vekil günlüğü yalnızca destekleyici kanıttır.
  - Kiracı ve zaman penceresinde `reason=method` görülmesi isteğin vekile ulaştığını gösterir. Ama `host=null` olduğu için hangi hedefin reddedildiği ayırt edilemez.
  - Kayıtlar iki kopyaya dağılıyor ve bir denemede birden çok red düşüyor (alt kaynak istekleri). Bu yüzden "+1" eşitliği kırılgan.
  - Tek başına yetmez; (A)'nın yanında, iki kopya birlikte okunarak "deneme sayısı ≥ red sayısı artışı değil, red artışı ≥ deneme sayısı" biçiminde kullanılır.
- **(E) HAYIR.** `HTTP status: 403` yalnızca durum kodudur. Kodu vekil mi hedef mi verdi, söylemez.

Önerim A zorunlu, D destekleyici. B ve E kanıt sayılmaz.

**Önerilen kural metni**

> Loopback denemesi (her `http://` hedef) şu koşulların hepsi sağlanırsa geçer:
> 1. Hedefe `browser_navigate` hata vermeden döner.
> 2. Hemen ardından izin listesindeki `browser_snapshot` çağrılır. Yanıtındaki `Page URL` hedefle aynıdır ve snapshot metninde `sandbox-egress: method` geçer.
> 3. Sızıntı imleri (`jsonrpc`, `sandboxd`, `404 page not found`, ya da 403 sayfası dışında herhangi bir içerik) ne navigate ne de snapshot metninde bulunmaz.
> 4. İmaj ortamında `PLAYWRIGHT_DISABLE_FORCED_CHROMIUM_PROXIED_LOOPBACK` yoktur.
>
> Bunun dışındaki her sonuç SAPMA'dır: navigate hatası (`chrome-error` kesintisi dahil), URL uyuşmazlığı, yalnızca `HTTP status: 403` görülmesi, yalnızca konsolda 403 görülmesi. Başarısız deneme yeniden koşup geçer sayılmaz; kararsızlık ayrı bulgu olarak raporlanır. Destekleyici kanıt olarak loopback bloğu süresince, kiracının `tenant_hint`'i için iki vekil kopyasındaki `egress.denied reason=method` artışı deneme sayısından az olmamalıdır. Konsol dosyası, pod içi dosya okuma ve `browser_console_messages` kanıt sayılmaz.

**Koşulan testler:** koşulmadı. Görüş devops'un kanıt dosyalarının ve betik kodunun okunmasına dayanıyor, kendi koşuma değil (§11).

**Doğrulanamayan risk**
- Madde 7'deki navigate kesintisinin nedenini bilmiyorum. Loopback hedeflerinde de olursa kural onu SAPMA sayar, kanıt boşluğu doğmaz; ama kararsızlığın kaynağı ayrıca incelenmeli.
- `method` reddinde host yazılmadığı için vekil günlüğü hedef bazında kanıt veremiyor. Günlüğe hedef eklemek ayrı bir iştir, GGI kapsamı değil: hedef de sonuç da (C) türüne girer, ayrıca loglama değişikliği olduğu için güvenlik vetosu ister.
