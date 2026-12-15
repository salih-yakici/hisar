PLAN SÜRÜMÜ: `2b8d15c3` — `docs/planlar/GGI.md` (sürüm 2)
KARAR: UYGUN
ÖZET: Sürüm 1'in iki şartı da karşılandı. Düzeltme yeni bir anayasa ihlali açmıyor. Tarayıcı (noble) imajında derleme içi güncellemenin bırakılması TL kararı ve gerekçesi yazılı. Kalan Ubuntu bulguları için yol tanımlı: daha yeni taban, K3 istisnası ya da durup TL'ye sormak; yama yok. ADR-079 ek 1 taslağında içerik sorunu görmedim. Ek, 5a'daki anayasa değişikliği incelemesine tabi kalıyor.

Not: Tam SHA'yı yönetici `git rev-parse 2b8d15c3` ile kayda yazmalı (bkz. ÖNERİLER).

BULGULAR (önem sırasıyla): yok.

Şartların durumu (kayıt `docs/denetim/2026-12-04-ggi-tasarim.md`, sürüm 1 @ cb9182b0):
1. apt `-S` deseni: **karşılandı.**
   - Desen artık `apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false update && … upgrade && rm …`. Seçenek yalnızca `-S` ile birlikte kullanılıyor ve imajın apt yapılandırmasına yazılmıyor.
   - Hata gizlenmiyor: `| tail`, `|| true`, `set +e` yok.
   - Desen yalnızca Debian 13 imajlarında (filigran, sandbox) uygulanıyor.
   - Birincil kaynak alıntılarını kendim doğruladım:
     - snapshot.debian.org ana sayfası: "it is necessary to ignore the Valid-Until header … `apt-get -o Acquire::Check-Valid-Until=false update`".
     - apt.conf(5) trixie › Check-Valid-Until: "prevents replay attacks over a long timescale".
   - Etki ölçümü birinci turdan: seçenekle çıkış 0, dört düzeltme aday olarak geliyor, yalnızca anlık görüntü dizinleri kullanılıyor.
   - Veto notu yazılı: adım 2'de `security` onayı commit başına, adım 1'de danışma.
   - Ubuntu için açık seçim yapılmış: tarayıcıda desen yok, taban v0.0.86 olduğu gibi. Gerekçe ölçümle uyumlu: apt `init.cc` ön tanımlarında `ports.ubuntu.com` yok ve Ubuntu Release dosyalarında `Valid-Until` yok.
2. ADR-079 eki: **karşılandı.**
   - Sıra yazılı: 5a (planner taslağı → TL → denetmen anayasa değişikliği incelemesi → commit), ardından 5b. 5b'nin ön koşulu "5a commit'i HEAD'in atası".
   - Taslak şunları içeriyor:
     - boş başlangıç;
     - satır başına `id`, `statement` ve `expired_at`;
     - `paths` / `purls` ile daraltma;
     - kapsam: yalnızca imaj işleri ve `scan.sh`; `locks`, pip-audit ve npm audit dışarıda; `locks` dışlaması testte denetleniyor;
     - uzatmanın TL kararı olması;
     - geri dönüş koşulu.
   - Trivy davranışını birinci turda `pkg/result/ignore.go@v0.75.0` üzerinde doğruladım: `.yaml` uzantısı YAML olarak ayrıştırılıyor (:228), süresi dolan satır budanıyor (:135).

Yeni sorun taraması:
- Etki haritası değişmedi. Tarayıcı adımından yalnızca desen çıktı; etiket ve özet satırları aynı.
- Kabul ölçütündeki "K3 evetse" koşulu kaldırıldı. K3 onaylı olduğu için bu tutarlı.
- Kapsam daralmadı ya da genişlemedi.

TESLİM NOTLARI: yok.

ÖNERİLER (karar etkilemez):
- Kayıt biçimi: `tl_approval.py` kaydın ilk iki satırını (`PLAN SÜRÜMÜ`, `KARAR`) okuyor. Birinci tur kaydı `# GGI tasarım kapısı …` başlığı ve giriş satırıyla başlıyor. Bu kayıt UYGUN olduğu ve uygulama commit'lerinin `Denetim:` satırı ona atıf vereceği için, kayıt bu metnin ilk satırıyla başlamalı; başına başlık eklenmemeli. `PLAN SÜRÜMÜ` satırında tam 40 karakterli SHA olmalı (`git rev-parse 2b8d15c3`).
- Planda `### Sürüm geçmişi` başlığı iki kez geçiyor; ilki boş. Bu yazım kusuru. Planı şimdi değiştirmek bu kararı düşürür; sonraki sürümde düzeltilebilir.
- Adım 6'daki tarama kalan Ubuntu bulgusu gösterirse merdivenin son basamağı ("dur, TL'ye seçenek") uygulanmalı. İstisna dosyası yalnızca yukarı akışta bekleyen düzeltme için kullanılmalı; ADR ek 1 kural 1 de bunu söylüyor.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/planlar/GGI.md (2b8d15c3, dal claude/ggi)
