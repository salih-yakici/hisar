# TAR: asistanın kullandığı web tarayıcısının yükseltilmesi

Sürüm 1, 2026-12-31. TL onayı: "Hepsini güncelle" (2026-12-31; iki soruda öneriler geçerli). GGI'de "S2" denen iş. Tek aşama, tek PR.

## Sorun

1. Asistanın web sitesi açarken kullandığı tarayıcı (Chromium) Kasım sürümünde kalmış. Gecelik tarama bunu göstermiyor; güvenlik ekibinin asıl uyarısı bu.
2. Tarayıcı imajında 30 güvenlik bulgusu süreli istisnayla bekliyor, iki bulgu da açık. Gecelik taramanın "Kendi imajlarımız" işi bu iki bulgu yüzünden kırmızı.
3. İki istisna 2027-01-15'te düşer. O gün iş bitmemişse bütün dallarda test kırmızı olur.

## Çözüm

1. Taban Playwright MCP 0.0.88 olur; Chromium 159.0.8154.6 yerine 160.0.8195.19 gelir. Yeni etiket `hisar-sandbox-browser:3`.
2. Çalışırken kullanılmayan npm ve npx imajdan silinir. 30 istisna satırının hepsi kalkar, dosya boş listeye döner.
3. Beklenen Chromium sürümü imaj tanımına yazılır: farklıysa derleme durur. Tarayıcı denetimi sürümü ekrana basar.
4. Yeni sürüm sayfa çıktısının başlığını değiştirmiş ("Snapshot" yerine "Snapshot r1"). Tarayıcı denetimi bunu tanımadığı için hata verirdi; başlık kuralı düzeltilir, ölçütler gevşemez.

## Kabul ölçütü

- Yeni imajda istisnasız tarama 0 HIGH / CRITICAL; `trivyignore.yaml` boş; dalda elle koşulan gecelik işin "Kendi imajlarımız" adımı yeşil.
- İmajda Chromium 160.0.8195.19 var, npm ve npx yok; denetim çıktısında sürüm yazar.
- Asistanın 11 tarayıcı aracı ve parametreleri aynı kalır; onay kuralları değişmez.
- `make sandbox-browser-check` yerelde, birleştirmeden sonra sunucuda gVisor ile temiz.

**Takvim:** kod en erken 2027-01-01 (0.0.88 iki haftasını o gün 02.37'de doldurur). Birleştirme hedefi 2027-01-11; sunucu denetimi en geç 2027-01-14.
**Riskli alan:** güvenlik (sandbox yalıtımı; security teslimde veto hakkıyla bakar). Veri, yetki ve dış API değişmez.
**Senin işin:** onay, birleştirme, sunucuda bir kez `update.sh`.

## TL'ye iki soru

1. **Tarayıcı bundan sonra nasıl güncel kalsın?**
   - **Öneri:** gecelik işe tek denetim eklenir: tarayıcı tabanı 45 günden eskiyse "Kendi imajlarımız" kırmızı olur ve GitHub e-posta atar. Aylık yükseltmeye yer bırakır (14 gün bekleme + 30 gün). Push testlerini kırmaz. 0.0.88 için ilk uyarı 2027-02-01 gecesi gelir. Anayasa satırında sürüm numarası yazmaz; sürüm imaj tanımında durur. Böylece her yükseltmede anayasa değişmez; tek sayfa plan ve onay yine gerekir.
   - Alternatif: ayda bir elle hatırlama; kod yok ama bu kez olduğu gibi kaçabilir.
2. **Telefon santralinin (Asterisk) eski paketleri ne zaman?** Bugün taradım: 4 bulgu var (glibc, 2 openssl, passwd) ve bu imaj gecelik taramada yok.
   - **Öneri:** hemen ardından ayrı küçük iş. Değişiklik kısa ama imaj baştan derlenir ve telefon denemesi ister; tarayıcının 14 Ocak tarihini ona bağlamayalım.
   - Alternatif: bu plana eklemek.

## Ölçüm (2026-12-31, yerel, arm64)

0.0.86 ve npm'siz 0.0.88, `start.mjs` değişmeden, salt okunur kök ve yetkisiz kullanıcıyla, `sandbox-egress` yerine aynı ret metnini veren deneme vekiliyle çalıştırıldı. Küme ve gerçek vekil kullanılmadı.

| Konu | Sonuç |
|---|---|
| Trivy 0.75.0, gecelik ölçütler, istisna dosyası olmadan | npm'siz 0.0.88: 0 bulgu |
| Araç şemaları (`schema_drift`, gerçek `tools/list`) | Sapma yok. 11 aracımızın şeması ve açıklaması iki sürümde aynı. Fark yalnız izin listesinde olmayan araçlarda (`browser_evaluate`, `browser_network_requests`, `browser_take_screenshot`, `browser_console_messages`). `browser_tools.json` değişmez |
| Bugünkü denetim kuralı | Dört `http://` denemesi de SAPMA: `_TREE` yalnız `### Snapshot` başlığını tanıyor. Vekil reddi gerçekte var |
| Başlıkta isteğe bağlı ` r<sayı>` ile | 0.0.88'de üç koşu, 0.0.86'da bir koşu temiz |
| Ürün kodu (`browser_tools.py` `_SNAPSHOT_FILE`) | Yeni dosya yolu (`mcp/<oturum>/page-….yml`) da eşleşiyor. Yanıta bazen "Snapshot changes since r3" bölümü ekleniyor; başlatıcı seçenekleri aynen geçerli |
| Chromium sürüm denetimi derlemede | Doğru sürümde derlendi, yanlış sürümde durdu |

Yayın notları (0.0.87, 0.0.88) okundu: tarayıcıyı başka istemcilere açma artık varsayılan kapalı; istemci çıktıları ayrı dizinde; sekme başına istek ve olay kaydı sınırlı. Bizi etkileyen kaldırma yok.

**Ölçülmeyen:** amd64 imaj (dalda gecelik iş ve sunucu gösterir), gVisor, gerçek vekil, onaydan sonra süren oturum.

## Hazır çözüm notu

| İhtiyaç | Bakılan | Karar |
|---|---|---|
| Taban | 0.0.87; 0.0.88 | 0.0.88: Chromium aynı, oturum yalıtımı düzeltmeleri var |
| npm bulguları | npm'yi yükseltmek; istisna; silmek | Silmek: `start.mjs` yalnız `node` çağırır, paketlerde npm'yi başlatan çağrı yok (security B3) |
| Sürüm denetimi | Konteyneri ayrıca çalıştırmak; derlemede denetim + etiket | İkincisi: `sandbox-browser-check` imajı zaten `image inspect` ile okuyor |
| Yaş uyarısı | Renovate / Dependabot; push testi; gecelik iş | Gecelik iş: yeni araç yok (§8). Taban tarihi `docker buildx imagetools inspect` ile katman indirmeden okunur (denendi) |

## Etki haritası ve sahipler

| Değişen | Tüketici | Sahip |
|---|---|---|
| `infra/sandbox/browser/Dockerfile`: taban ve özet (`sha256:e2b408bd18452f9fcdbdda0d00c8377c430aaa6525cdc647e06557e4ec240fd3`), npm silme, Chromium sürümü, etiket; sonda yine `USER 10001:10001` | `start.mjs` değişmez | devops |
| `:2` → `:3` | `compose.yml`, `Makefile` (iki yer), `k8s/sandbox-service.yaml`, `security/scan.sh`, `security-nightly.yml`, docs/08; testler `test_images_pinned.py`, `test_pip_audit_ignore.py` | devops |
| `k8s_browser_check.py` başlık kuralı | `test_browser_check_rule.py`: 0.0.88 örneği yeşil; `Snapshot changes since r1` başlığı ağaç sayılmaz; bütün eski SAPMA örnekleri kırmızı kalır | devops |
| `Makefile` `sandbox-browser-check`: Chromium satırı | `update.sh` › `run_check` (yalnız çıkış kodu ve `SAPMA` okur, değişmez) | devops |
| `trivyignore.yaml` → `vulnerabilities: []` | `test_pip_audit_ignore.py` boş listeyi kabul ediyor. İki Ubuntu satırı dış imajlarda da (`grafana/alloy`, `ubuntu/squid`) aynı bulguyu gizliyordu; o iş zaten kırmızı, bulgular orada görünür olur | devops |
| Gecelik yaş denetimi (soru 1) | `security-nightly.yml` › `own-images`, docs/08, `test_pip_audit_ignore.py` | devops |
| `browser.py` sürüm cümlesi; yeni yanıt örneği | `test_browser_tools.py` | agent-engineer |
| ANAYASA §8, ADR-078 ek 2 | aşağıdaki metin | TL onayı; yönetici commit'ler |

Etkilenmeyen: `test_agent_sandbox.py`, `contracts/sandbox/test_sandboxes.py` (kendi örnek etiketleri), `.env.example`, ön yüz, evals, göç.

## Adımlar

1. **devops** (security danışması): devops satırlarının hepsi tek commit'te; imaj, istisnalar ve testler ayrı girerse ara commit kırmızı olur.
2. **agent-engineer:** sürüm cümlesi ve test. Modele giden araç metni değişmez.
3. **Yönetici:** belge metni; dalda gecelik iş, çıktısı imaj imaj okunur ve kayda girer.
4. **Teslim kapısı:** reviewer, auditor, security. Önce tek tam koşu ve yerel kümede `make sandbox-browser-check`; ilk tam koşu esastır.
5. **Birleştirmeden sonra TL:** `~/hisar/infra/.env` içinde `SANDBOX_BROWSER_IMAGE` sabitlenmişse satır kaldırılır (`grep -c '^SANDBOX_BROWSER_IMAGE=' .env`, beklenen 0). Sonra `update.sh`; tarayıcı kapalıysa `make sandbox-browser-check` elle. Çıktı kayda girer.

## Geçiş ve geri dönüş

- Sunucuda SAPMA çıkarsa aynı oturumda `BROWSER_ENABLED=false`, `make up-app`; asistanlar tarayıcısız çalışır.
- İmajı eskiye döndürmek 30 bulguyu geri getirir ve 2027-01-15'ten sonra yeni TL istisnası ister. Bu yüzden önce tarayıcı kapatılır, sonra düzeltilir.

## Kapsam dışı

Dış imajlar (security ayrı bakıyor), Asterisk (soru 2), yeni tarayıcı aracı ya da yetkisi, model ölçümü, E2E.

## Ek: anayasa ve ADR metinleri

> **§8, "Sandbox tarayıcısı" satırında (soru 1 öneriyle):** "`mcr.microsoft.com/playwright/mcp` 0.0.86, özetle sabit (Ubuntu 24.04); Chromium" yerine "`mcr.microsoft.com/playwright/mcp`, sürüm ve özet `infra/sandbox/browser/Dockerfile`'da sabit; Chromium; taban en az 14, en çok 45 günlük (ADR-078 ek 2)".
> Alternatif seçilirse yalnız "0.0.86" → "0.0.88".

> **ADR-078 ek 2 — taban 0.0.88, npm'siz imaj, yükseltme takvimi (TAR, 2026-12-31).** **Karar:** (1) Taban 0.0.88 (2026-12-17; yayın notları 0.0.87 ve 0.0.88 okundu), Chromium 160.0.8195.19. (2) npm ve npx imajdan silinir: çalışma anında kullanılmıyor, bulguları istisna gerektiriyordu. (3) Beklenen Chromium sürümü imaj tanımındadır; derleme denetler, `sandbox-browser-check` yazar. (4) Tarayıcı tabanı zafiyet taramasına göre değil takvimle yükseltilir: Trivy Chromium'u raporlamaz. Taban 45 günden eskiyse gecelik iş kırmızı olur; yeni taban en az iki haftalık olur (§7.14). Sürüm §8'de değil imaj tanımında yazar; yükseltme tek sayfa planla yapılır, araç şemaları ve yayın notları her seferinde karşılaştırılır. **Reddedilen:** istisnaları uzatmak (Chromium eski kalır); yaş denetimini push testine koymak (ilgisiz dalları kırar); Renovate / Dependabot (yeni araç). **Sınır:** Chromium düzeltmesi Playwright MCP yayınlanınca ve iki hafta dolunca gelir; acil açıkta TL tarayıcıyı kapatır ya da erken sürüme izin verir. **Geri dönüş koşulu:** ADR-078'inki aynı; üç ay üst üste uygun yaşta taban bulunamazsa süre TL'ye yeniden sorulur.
> Soru 1'de alternatif seçilirse karar 4 ve son koşul çıkar.
