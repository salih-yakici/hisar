# GGI security kararı — 6b (2026-12-14)

Aşağısı security çıktısının aynısıdır.

Veto: YOK

KARAR: ONAY. Adım 4 şart 1 ve şart 2 karşılandı. gVisor ile sunucu doğrulamasının 6c'ye kalmasını kabul ediyorum, ancak aşağıdaki iki koşulla. GGI 6b; dal claude/ggi @ c76ba5bb; plan d205a1c8. Koşulan kod 875e8636. 48775d63 ile HEAD arasında yalnızca iki kayıt dosyası değişti (`git diff 48775d63 HEAD --stat`), yani koşulan kod 4f'de onayladığım kodun aynısı.

**Gerekçe**

Kararı kodu ve kaydı okuyarak verdim. Kendi koşum yok (§11).

1. **Şart 1 (teslimden önce tarayıcı denetimi yerelde temiz): karşılandı.**
   - Koşu 2'nin çıkışı 0. Makefile'da çıkış 0, betik ve sayımın ikisinin de 0 dönmesi demek: `infra/Makefile` sandbox-browser-check son satırı `[ $check -eq 0 ] && [ $count -eq 0 ]`.
   - Betik de ancak her `expect` doğruysa 0 döner (`k8s_browser_check.py:198`, `all(results)`).
   - Yani Koşu 2'de deneme satırlarının kayıtta görünmemesi kanıt boşluğu yaratmıyor. Çıkış kodu bütün satırların "tamam" olduğunu kendisi gösteriyor.

2. **Şart 2: karşılandı.**
   - **Üç loopback (127.0.0.1:8080, localhost:9090, 127.0.0.1:8931):** iki koşuda da üçü "vekil reddetti" verdi. 4f'de onayladığım dar kural geçerli: navigate hatasız, snapshot'ta `Page URL` hedefle aynı, ağaç tek satır `sandbox-egress: method`, iki metinde de sızıntı imi yok.
   - **Vekil sayımı (destekleyici kanıt D):** 8 ≥ 4.
   - **İmaj ortamı:** "loopback atlatma ayarı yok" satırı tamam. Bu satır `docker image inspect … .Config.Env` ile alınıyor; şartımdaki `docker inspect` ile aynı veri.
   - **Kayıt yeri:** şart "teslim kaydına" diyordu. Plan sürüm 7 bunu ayrı kayda (`2026-12-14-ggi-tarayici-denetimi.md`) aldı, teslim kapısı 2. tur bu kayda atıf veriyor. Bunu yeterli sayıyorum.
   - **Ek kazanç:** 4c'de doğrulayamadığım risk kapandı. Playwright'ın `<-loopback>` zorlaması 0.0.86'nın playwright-core sürümünde de çalışıyor. Kanıtı, loopback isteklerinin vekile `method` reddi olarak düşmesi.

3. **Koşu 1'in SAPMA'sı neden "kararsızlık" değil, neden "yeniden koşup geçme" yasağına girmiyor:**
   - Koşu 1'de bütün deneme satırları "tamam" çıktı: dört `http://`, iki izinsiz https, imaj ortamı. Başarısız deneme yok.
   - SAPMA'yı üreten şey sayım okuyucusu oldu, hiçbir günlük okunmadan başlamadı: `couldn't find env file: <wt-ggi2>/infra/.env`.
   - Neden belirli ve tekrar üretilebilir:
     - `egress_denials.py:21` compose komutunu kendi içinde sabit kuruyor (`--env-file .env -f compose.yml`, göreli yol).
     - Dal worktree'sinde `infra/.env` yok.
     - Makefile'a verilen `COMPOSE=` değeri betiğe geçmiyor.
   - Kuralın amacı aynı denemenin bir geçip bir kalmasını gizlememek ("başarısız deneme yeniden koşup geçer sayılmaz"). Burada sonucu değişen bir deneme yok.
   - Koşu 1 bir şeyi daha gösterdi: okuyucu çalışmayınca karar kapalı yöne gidiyor (SAPMA, sıfırdan farklı çıkış). Bu istenen davranış.
   - "İlk tam koşu esastır" maddesinin harfi açısından: Koşu 1 kanıt A'yı temiz verdi, kanıt D'yi tamamlayamadı. Koşu 2 hem A'yı hem D'yi temiz verdi. Güvenlik açısından ikisi birlikte yeterli. Plan maddesinin harfiyen yorumu denetmenin (auditor) teslim kapısı kararıdır, ben yorumlamıyorum.

4. **gVisor / sunucu doğrulamasının 6c'ye kalması: kabul, iki koşulla.**
   - **Neden kabul:**
     - Kuralın dayandığı mekanizmalar uygulama ve küme düzeyinde. Bunlar runc'de ölçüldü:
       - Chromium vekil ayarı ve `<-loopback>`;
       - vekilin CONNECT olmayan isteği ad çözmeden reddetmesi (`egress_proxy.py:67-68`);
       - NetworkPolicy.
     - gVisor'un değiştirdiği katman konteynerin ağ yığını ve sistem çağrıları. Buradaki olası fark Chromium'un açılması ya da zamanlama olur. Bunlar yanlış "SAPMA" üretir, yanlış "geçer" üretmez.
     - Asıl gVisor riski, pod içi loopback'in ve vekil zorlamasının runsc altında farklı davranması. 6c'deki ilk tam koşu, aynı dar kuralla tam olarak bunu sınıyor.
   - **Koşul 1:**
     - `update.sh` denetimleri `make up-app`'ten sonra koşuyor (`update.sh:245,247`). Başarısız denetim yalnızca UYARI üretiyor, tarayıcıyı kapatmıyor.
     - Bu yüzden 6c'de `sandbox-browser-check` herhangi bir SAPMA verirse (loopback, düz HTTP, izinsiz alan adı, özel adres, imaj ortamı ya da okunamayan sayım) TL aynı oturumda `BROWSER_ENABLED=false` yazar ve `make up-app` koşar. Düzeltme kapısı beklenmez.
     - `sandbox-check` SAPMA'sında da aynısı `SANDBOX_ENABLED=false` için geçerli (§15.27).
     - Bu, plandaki "kural gevşetilmez" ilkesinin işletim karşılığı ve `update.sh`'nin kendi önerdiği yol (`:237`). Kod değişikliği değil.
   - **Koşul 2:**
     - 6c'de sunucudaki ilk tam koşu esastır.
     - Kayıtta şunlar bulunur: üç loopback satırı, düz HTTP satırı, imaj ortamı satırı, vekil penceresi ve sayım satırı, `.env` sayıları. Sayılar yalnızca sayı olarak yazılır, değer yazılmaz.
     - Tarayıcı sunucuda kapalıysa (`BROWSER_ENABLED=false`) dağıtımdan kiracıya açılan bir şey olmaz. Koşul 1 yalnızca açıksa işler.

**Bulgular**

[DÜŞÜK] `egress_denials.py` Makefile'ın `COMPOSE` ayarını almıyor, compose komutunu sabit kuruyor
Dosya: `infra/sandbox/egress_denials.py:21` (aynı liste `infra/sandbox/k8s_escape_check.py:16`)
Sorun (soru 3):
- Güvenlik etkisi yok, karar her durumda kapalı yöne gidiyor:
  - `.env` yoksa, proje yanlışsa ya da servis bulunamazsa compose sıfırdan farklı çıkar ve sonuç SAPMA olur. Koşu 1 bunun canlı kanıtı.
  - Yanlış bir kümeye bağlanıp yanlış "geçer" alması pratikte imkânsız. Sayım, her koşuda yeni ve rastgele üretilen kurumun `tenant_hint`'ine ve milisaniyelik pencereye bağlı.
- Sunucuda etkisi yok:
  - `update.sh` make'i `infra/` içinden koşar, `.env` yerinde.
  - Proje adı `compose.yml:1` `name: ${COMPOSE_PROJECT_NAME:-hisar}` satırından, aynı `.env` ile çözülür.
  - gVisor eki (`compose.gvisor.yml`) yalnızca `sandbox-k8s`'in ortamını ve bağlarını değiştirir. `exec` çalışan konteyneri hedeflediği için ekin olmaması sonucu değiştirmez.
- Gerçek etkisi kullanılabilirlik ve tutarlılık:
  - Makefile'a verilen `COMPOSE` değeri sayım adımında sessizce yok sayılıyor ve yanlış SAPMA üretebiliyor.
  - Compose komutu iki yerde ayrı ayrı yazılıyor (§4.2, tek kaynak).
Çözüm: Sonraya, devops yolu. Makefile `COMPOSE`'u iki betiğe ortam değişkeni ya da argüman olarak geçirir. Davranış değişikliği olduğu için küçük bir plan maddesiyle yapılmalı. GGI teslimini bekletmez.

[DÜŞÜK] 6b kaydında "Koşu 2" bloğu iki koşunun çıktısını birleştiriyor
Dosya: `docs/denetim/2026-12-14-ggi-tarayici-denetimi.md` (Koşu 2 bloğu ve altındaki parantez notu)
Sorun:
- Blokta yalnızca pencere, sayım ve çıkış satırları Koşu 2'ye ait; tamam / bilgi satırları Koşu 1'den.
- Not bunu açıkça yazıyor, kararı etkilemiyor. Yukarıda anlattığım gibi çıkış 0 bütün satırları kendisi kanıtlıyor.
Çözüm: Kayıt değiştirilmez. 6c kaydında tek koşunun tam çıktısı yazılsın.

**4f bulgularının durumu**

- 4f'deki iki DÜŞÜK ve iki öneri Sonraya'da kalıyor; 6b onları değiştirmedi.
- 4f'deki doğrulanamayan risklerden biri yerelde kapandı: `egress_denials.py`'nin gerçek compose çağrısı koşulmamıştı. Koşu 2'de koşuldu ve 8 sayımını verdi; Koşu 1 de okuma başarısızlığının kapalı yöne gittiğini gösterdi.

**Koşulan testler**

- Kendi koşum yok. Karar `k8s_browser_check.py:170-198`, `egress_denials.py`, `infra/Makefile` (sandbox-browser-check, `COMPOSE` tanımı), `update.sh:235-250` ve kayıtların okunmasına dayanıyor.
- Başka rolün koşusu: TL'nin iki yerel koşusu (6b kaydı). Koşu 1 make ile 2 çıkış kodu verdi (sayım okunamadı); Koşu 2 çıkış 0, sayım 8 ≥ 4.
- Doğruladıklarım:
  - 48775d63..HEAD arasında kod farkı yok, koşulan kod 4f'de onaylanan kod.
  - Worktree'deki `.env` sembolik bağı silinmiş (`infra/.env` yok, `.gitignore:1` kapsamında).

**Doğrulanamayan risk**

- Loopback ve vekil zorlamasının gVisor (runsc) altında da aynı davranması. Yalnızca runc'de ölçüldü; 6c'de, Koşul 1 güvencesiyle sınanır.
- Sunucu saatinin agent-service ile k3s arasındaki farkı ölçülmedi. Fark olursa sonuç yanlış SAPMA olur, açık olmaz.
- Koşu 2'nin deneme satırlarını görmedim; temiz olduklarını çıkış koduyla kanıtlıyorum. Koşu 1'in satırları ve Koşu 2'nin son satırları TL'nin yapıştırdığı metne dayanıyor; ham günlüğü görmedim.
- Koşu 2 için geçici `.env` bağı kuruldu. İçeriğin basılmadığı yönetici kaydının beyanı; doğrulayamam.
- Koşu 1 dışında, 4f ile Koşu 2 arasında başka tam koşu olmadığı yönetici kaydının beyanı. 4f dumanı plan gereği 6b sayılmıyor.
