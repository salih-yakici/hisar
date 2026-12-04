# GGI tasarım kapısı — 2026-12-04

Denetmen: auditor. Plan `docs/planlar/GGI.md` @ cb9182b0 (sürüm 1). Ajanın raporu aynen:

```text
PLAN SÜRÜMÜ: `cb9182b0f770a6115598390ab9b478df71ddbc3d` — `docs/planlar/GGI.md` (sürüm 1)
KARAR: ŞARTLI UYGUN
ÖZET: Teşhis, kök neden, Pillow 13, v0.0.86 seçimi, `.trivyignore.yaml`, sahiplik ve etki haritası doğru, ölçümle de tutuyor. Ancak planın çekirdek deseni (`apt-get -S <iki hafta önceki ID> update && …`) yazıldığı haliyle çalışmıyor. Plan kuralı gereği anlık görüntü en az iki haftalık. trixie-security / trixie-updates `Valid-Until` alanı yaklaşık 7 gün. Bu yüzden `apt-get update` her zaman çıkış 100 veriyor ve derleme kırılıyor. Desen ve "yama değildir" gerekçesi yeni plan sürümüyle düzeltilmeli.

BULGULAR (önem sırasıyla):
1. [ANAYASA §6 (yetenek iddiası birincil kaynakla), §1.1, §7.14] GGI.md › Teknik ek › Tasarım › Desen — `RUN apt-get -S "$DEBIAN_SNAPSHOT" update && apt-get -S … -y upgrade` iki haftalık anlık görüntüde başarısız oluyor.
   Kanıt: Ölçümü yerelde yaptım. İmaj `python@sha256:a6e34c59…` (apt 3.0.3, arm64), ID `20261125T120000Z`:
   - `E: Release file for https://snapshot.debian.org/archive/debian-security/20261125T120000Z/dists/trixie-security/InRelease is expired (invalid since 1d 20h …)`. trixie-updates için de aynı hata çıkıyor. Çıkış kodu `rc=100`.
   - Canlı trixie-security InRelease: `Valid-Until: Fri, 11 Dec 2026` (Date + 7 gün). Yani iki hafta kuralını sağlayan her ID'de süre dolmuş oluyor.
   - Aynı komut `-o Acquire::Check-Valid-Until=false` ile denendi: çıkış 0, upgrade adayları geldi: `libzstd1 1.5.7+dfsg-1+deb13u1 (Debian-Security)`, `zlib1g …+deb13u1`, `apt 3.0.4`, `libapt-pkg7.0 3.0.4`. Dört bulgunun dördü de bu adaylarda var.
   - `apt-cache -S … policy` yalnızca snapshot.debian.org dizinlerini gösteriyor (canlı kaynak gölgede kalıyor). Snapshot ile 13 paket yükseliyor, canlı depoda 15. Yani sabitleme gerçekten çalışıyor.
   - Kaynak da destekliyor. apt 2.7.14 ve 3.0.3 `apt-pkg/init.cc` içinde `Acquire::Snapshots::URI::Host::deb.debian.org` ve `…::Override::Label::Debian-Security` ön tanımları var. Bu yüzden slim imajda liste dosyası yokken de sunucu bulunuyor.

   Düzeltme: Desene `-o Acquire::Check-Valid-Until=false` eklenmeli (yalnızca `-S` ile birlikte). Planın "Yama değildir, çünkü …" gerekçesi şunu yazmalı:
   - `Valid-Until` bir tazelik denetimi: depo dondurma ve yeniden oynatma saldırısına karşı koruyor. Bilerek seçilen sabit bir anlık görüntüde bu amaç geçersiz.
   - İmza (InRelease) ve hash doğrulaması sürüyor.
   - Bu seçenek apt'nin belgelenmiş seçeneği. snapshot.debian.org kullanımının olağan parçası olduğunu birincil kaynakla gösterin.

   Bu seçenek sandbox ve tarayıcı imajında güvenlik denetimini kapatıyor. Bu nedenle değişiklik veto alanında (`security`) ve (C) türünde: plan sürümü gerekiyor. Plana şunlar da yazılmalı:
   - Derleme hatayı yüksek sesle vermeli (`&&` zinciri; `| tail` ya da `|| true` yok).
   - Noble'da Ubuntu Release dosyalarında `Valid-Until` yok; orada seçenek gereksiz ama zararsız. İki imajda aynı desen mi kullanılacak, plan bunu açıkça seçmeli.

2. [ANAYASA §10 › Kapsam ve ADR gerekenler; team-workflow › Ajan dışı] GGI.md › Adımlar 5 ve Anayasa / ADR etkisi — ADR-079 eki için "taslak planner, yürürlük TL onayı" yazıyor. Anayasa değişikliği incelemesi (denetmen) eksik. Ekin adım 5 kodundan önce yürürlüğe girmesi gerektiği de sıralamada yazmıyor. Güvenlik kapısına istisna mekanizması ekleniyor, yani bir muafiyet.
   Düzeltme: Adım 5'in ön koşulu yazılmalı: "ADR-079 eki: planner taslağı → TL onayı → denetmen anayasa değişikliği incelemesi; adım 5 kodu ekin commit'inden sonra." Ek, dosyanın boş başladığını, satır başına `statement` + `expired_at` zorunluluğunu, kapsamı (yalnızca imaj işleri ve `scan.sh`; `locks` işi değil) ve geri dönüş koşulunu içermeli.

Şartların durumu (önceki kayıt varsa): ilk kayıt.

TESLİM NOTLARI: (ŞARTLI UYGUN'da yazılmaz; bulgu 1–2 plana işlenip yeniden çağrılmalı.)

Doğrulanan ve sorun bulunmayan noktalar (kanıt özet):
- Teşhis: koşu 47249987968 `--log-failed` sayıları planla aynı. watermark 4. sandbox 4 + 29 (24 HIGH / 5 CRIT). Tarayıcı debian 12.15 21 (17 / 4) + 25. Tarama sürüm ve dağıtım dizgesi "debian 13.7".
- Pillow: `backend/uv.lock:1440` `13.0.0`. `infra/sandbox/requirements.txt:667` `pillow==12.3.0`, üretme komutu 1. satırda. `requirements.in`'de pillow yok. Yeni bağımlılık değil (§8). Uyum `uv pip compile` ve `make sandbox-check` ile deneniyor; yeterli.
- v0.0.86: v0.0.84 ve v0.0.85'e göre iki hafta kuralına uyan en yeni sürüm. Taban değişimi (Ubuntu) risk bölümünde var, sunucu düşüş yolu da tanımlı (tarayıcı kapalı kalır).
- Trivy: `pkg/result/ignore.go@v0.75.0` doğrulandı. `.yaml` / `.yml` uzantısı YAML olarak ayrıştırılıyor (:228). `expired_at` dolmuş satır uygulanmıyor (`Prune`, :135). `statement` alanı var. Dosya adı `trivyignore.yaml` uzantı koşulunu sağlıyor.
- Sahiplik: `test_images_pinned.py` ve `test_pip_audit_ignore.py` test-engineer yolunda. Devops'un kendi değişikliğinin testini düzeltmesi team-workflow › Testi kim yazar ile uyumlu. Emsal: 0f6b1cde (DZ3 C9) aynı testi devops akışında değiştirdi. TL istisnası satırı gerekmiyor. Plandaki "gerekirse TL istisnası" ifadesi gereksiz ama zararsız. `EXEMPT` anahtarının `:1`→`:2` yeniden adlandırılması yeni istisna değil, aynı girdi (§10 madde 10 tetiklenmiyor).
- Etki haritası: `git grep` ile yeniden ölçtüm, planla birebir aynı (compose, Makefile:114/161, k8s yaml:26/28, k8s_escape_check.py:23, scan.sh:36, gecelik iş:72, iki test, docs/08:140/213, config.py:9). Sandbox testlerindeki `hisar-sandbox:2` değerleri fikstür, değişmemeleri doğru. `docs/adr/README.md:2324` ve `docs/guvenlik/2026-10-tarama.md:35` tarihsel kayıt, değişmez.
- Kabul ölçütü ve doğrulama: `workflow_dispatch` var (testte de denetleniyor). Dalda `gh workflow run --ref` CI ile aynı mimaride (amd64). E2E yok (§9).

ÖNERİLER (karar etkilemez):
- Yerel derleme arm64 (Mac). Debian'da `-S` arm64'te çalışıyor (ölçüldü). Noble arm64 ise `ports.ubuntu.com` kullanıyor ve apt ön tanımlarında bu ana makine için snapshot sunucusu yok (`init.cc` listesi: archive / security.ubuntu.com, deb.debian.org, ppa). Liste dosyası olmadan "Cannot identify snapshot server" hatası çıkabilir. Plandaki "denenir; çalışmazsa dur" bunu kapsıyor; yine de yerel `sandbox-browser-check` için önceden bilinmesi iyi olur.
- Ubuntu imajında `ARG DEBIAN_SNAPSHOT` adı yanıltıcı. Örneğin `APT_SNAPSHOT` daha doğru.
- snapshot.debian.org ara ara yavaşlıyor ya da hız sınırlıyor; gecelik derleme bu yüzden kırmızıya dönebilir. Risk satırına eklenebilir.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/GGI.md (cb9182b0), /Users/salihyakici/Documents/hisar/infra/sandbox/Dockerfile, /Users/salihyakici/Documents/hisar/infra/sandbox/browser/Dockerfile, /Users/salihyakici/Documents/hisar/infra/watermark/Dockerfile, /Users/salihyakici/Documents/hisar/backend/tests/test_images_pinned.py, /Users/salihyakici/Documents/hisar/backend/tests/test_pip_audit_ignore.py
```
