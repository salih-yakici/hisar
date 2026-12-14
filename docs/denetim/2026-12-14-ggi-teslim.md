# GGI aşama 1 teslim kapısı (2026-12-14)

PLAN SÜRÜMÜ: `840af37d083f21aae41ddcc307c43edf9861bbac` — `docs/planlar/GGI.md` (sürüm 5)
KARAR: ŞARTLI UYGUN
ÖZET: GGI aşama 1'in kodu planla aynı. Etiketler, Dockerfile deseni, Pillow 13, 5c'nin 3 satırı ve 5d'nin 30 satırı yerinde; dal taraması 49254664613'te "Kendi imajlarımız" işi yeşil. Teslim notları 1–3 (sürüm 5) karşılandı. Aşamayı kapatan doğrulama ise yapılmadı: tarayıcı denetimi (`make sandbox-browser-check`) `hisar-sandbox-browser:2` ile ne yerelde ne sunucuda koşuldu. Bu denetim kabul ölçütünde, adım 6b'de ("teslimden önce"), security veto kaydının şart 1–2'sinde ve sürüm 4 kaydının teslim notları 3–4'te isteniyor. TL kararı `2026-12-14-tl-karar-GGI-6b.md` bu sırayı plan sürümü olmadan değiştiriyor. §10 kabul ölçütünü ve kapıyı (A) / (B) istisnasının dışında tutuyor; bu (C) türü bir değişiklik.

BULGULAR (önem sırasıyla):
1. [ANAYASA §10 Kurallar (TL'ye ulaşılamıyorsa…: "kabul ölçütü … kapı bu istisnaya girmez"), ADR-102 madde 2 (C)] docs/planlar/GGI.md:47-49, :301-308; docs/denetim/2026-12-14-tl-karar-GGI-6b.md — kabul ölçütünün "sunucuda temiz" kısmı ve adım 6b'nin "Doğrulama (teslimden önce)" sırası bir TL karar kaydıyla teslim sonrasına alındı. Plan metni değişmedi.
   - Kanıt: plan `:301` "6b. Doğrulama (teslimden önce)", `:308` "Aşama 1 teslim kapısı (auditor) → TL onayıyla birleştirme". Sürüm 3'ten beri plan "tarayıcı denetimi teslimden önce sunucuda" diyor (`25d78647` konu satırı). TL kaydı: "aşama 1 teslim kapısı sunucu denetimi … olmadan yapılır".
   - Kabul ölçütü ve kapı sırası (C) türüdür: yeni plan sürümü, TL onayı ve tasarım kapısı ister. Plan metni değişmeden kayıtla giremez.
   - Düzeltme: plan sürüm 6. Sunucu doğrulaması birleştirmeden sonraki ayrı bir adıma taşınır (ör. 6c ya da 7c'ye bağlı). Bu adım doğrulamanın sonucunu (SAPMA çıkarsa durma ve main'de düzeltme) ve teslim kaydına ek satırını tanımlar. Sonra TL onayı ve tasarım kapısı (6. tur) gelir. Adım commit'lerinin `Denetim:` satırları geçerli kalır, çünkü `tl_approval.py:105` planı commit başına denetliyor.
2. [ANAYASA §11 Veto (security), §10 adım 7] docs/denetim/2026-12-04-ggi-security-adim4.md (Şartlar 1–2), 2026-12-04-ggi-security-4c.md (§2) — security'nin sandbox tarayıcısı için ŞARTLI ONAY şartları karşılanmadı.
   - Kanıt: şart 1 "Teslim kapısından önce tarayıcı denetimi (yerelde ya da sunucuda) temiz olmalı". Şart 2: üç loopback denemesi ve `docker inspect` ortam denetimi; "Sonuç teslim kaydına yazılmalı. Biri erişilebilirse karar RET'e döner".
   - Dalda `:2` imajıyla tarayıcı denetimi hiç koşulmadı. `f9361eff`: "İmaj çekilmedi; sandbox-browser-check sunucuda". `552bbf26`: "Kümede koşu adım 6'da". Yönetici özetindeki yerel koşular yalnızca `sandbox-check` (30/30, 13/13, 8/8), tarayıcı denetimi değil.
   - TL 6b kaydı security'nin "teslim kapısından önce" şartına değinmiyor. Veto şartının zamanını yalnızca security'nin yeni bir kararı değiştirebilir.
   - Düzeltme: devops yerelde (k3d, runc) `make sandbox-browser-check` koşar, `hisar-sandbox-browser:2` ile. Tam çıktı teslim kaydına girer: şema üst küme satırı, her `bilgi` satırı, üç loopback sonucu, düz HTTP sonucu ve "imaj ortamında loopback atlatma ayarı yok" satırı. Security bu çıktıyla şart 1–2'ye karar verir ve gVisor / sunucu doğrulamasının birleştirme sonrasına kalmasını kendi kaydında kabul eder ya da reddeder.
   - Bu adım sürüm 4 kaydının teslim notu 4'ünü (bilgi satırları) ve notu 3'ün yerel kısmını da karşılar. SAPMA çıkarsa iş durur; kural gevşetilmez.

Şartların durumu:
- Sürüm 5 kaydında şart yok.
- Teslim notları (2026-12-14-ggi-tasarim-5.md):
  1. Karşılandı. Koşu 49253355524'ün own-images kaydını kendim çektim. `:2`'de ubuntu 3 bulgu (libc-bin / libc6 CVE-2026-136270, libdbus-1-3 CVE-2026-143951) ve node-pkg 28 bulgu var. 28 npm bulgusunun hepsi `usr/local/lib/node_modules/npm/node_modules/{brace-expansion,tar,undici}/package.json`'da (2 / 22 / 4). `app/node_modules/playwright{,-core}` 0. Kalıba uymayan bulgu yok. 30 benzersiz CVE ile `trivyignore.yaml`'daki tarayıcı satırları birebir aynı. dbus tahminde yoktu; Ubuntu kalıbına uyuyor, 0.0.87 (12-10 derlemesi) onu kapatır.
  2. Karşılandı. `683d945f` ve `914738bd` iletilerinde `Güvenlik danışması:` var. 6a'da yeni Debian satırı eklenmedi.
  3. Karşılandı. undici ve brace-expansion satırları not metniyle aynı. tar satırları `yonetici-karar-GGI-5d-tar` kaydıyla daha doğru kapanış yazıyor ("imajdan npm kaldırılınca (S2 planı)"; 0.0.87'nin npm'i de tar 7.5.22 taşıyor, plan `:118-120`). Bu davranışsız metin farkı; (A) olarak kabul.
  4. Aşama 2'de doğrulanır (adım 7a: bütün `pkg:deb/debian/` satırları silinir).
- Sürüm 4 kaydının notları: 3 kodda karşılandı (`k8s_browser_check.py` `schema_drift`: `required` ve üst düzey anahtarlar birebir, bizim her alanımız `_canon` ile birebir, yalnızca isteğe bağlı yeni alan hoş görülüyor). Kümede çıkan SAPMA'nın işi durdurması koşu yapılmadığı için doğrulanamadı. Not 4 karşılanmadı (bulgu 2).

Doğrulanan, sorun bulunmayan:
- **Kapsam:** `git diff 840af37d HEAD -- docs/planlar/GGI.md` boş. `git diff --stat origin/main..HEAD`'deki her kod ve altyapı dosyası planın etki haritasında ya da kayıtlı (A) kararında: `k8s_browser_check.py` (`88fcaaf7`), docs/08 ve trivyignore başlığı (`c7c5e0c3`) → `yonetici-karar-GGI-inceleme`. Plan dışı dosya yok.
- **Eski etiketler:** `git grep` ile eski etiketlerin yalnızca plandaki "değişmez" yerlerde kaldığını gördüm: test fikstürleri, ADR-042 tarihçesi ve `docs/guvenlik/2026-10-tarama.md` (tarihli rapor).
- **ORTA-1 (`end <= today` geçmiş):** Trivy v0.75.0 `pkg/result/ignore.go` `Prune`: `!ExpiredAt.IsZero() && ExpiredAt.Before(clock.Now(ctx))`. Bu, `2026-12-31` satırının 12-31'de uygulanmadığını doğruluyor. Test beklentisi sıkılaşıyor, zayıflamıyor; ADR-079 ek 1 metni değişmiyor. (A) kabul.
- **DÜŞÜK-2:** `IsZero` satırı hiç düşmüyor. Tarih olmayan `expired_at`'ın kırmızıya çevrilmesi ek 1 kural 2'deki "(YYYY-AA-GG) zorunlu" hükmünün eksik uygulamasını kapatıyor. (A) kabul.
- **ORTA-2:** `LOOPBACK` hedefleri `k8s.py:26-27` sabitleriyle aynı değerde. Betik `modules.harness.domain.browser`'ı zaten içe aktarıyordu. Davranışsız.
- **§4.2.12:** taşıma ya da karışık taşıma + davranış commit'i yok. `88fcaaf7` taşıma değil, literal yerine sabit kullanıyor.
- **Trailer'lar:** `python3 .github/scripts/tl_approval.py origin/main HEAD` → "29 commit denetlendi, 0 sorunlu", çıkış 0. `ac93859f`'de `Güvenlik onayı:` (veto) var, `d22b8a8f`'de `Güvenlik danışması:` var. `c7c5e0c3`, `88fcaaf7` ve `914738bd`'de `Yönetici kararı:` var. Sahiplik: test dosyaları "Testi kim yazar" kuralıyla değişikliği yapan devops'ta, `config.py` agent-engineer'da.
- **CI:** 49254664613 (headSha 914738bd, workflow_dispatch, claude/ggi): locks yeşil, own-images yeşil, images kırmızı (K1, kapsam dışı). 49253355524 (4217d016): own-images kırmızı, yalnızca tarayıcı bulgularıyla.
- **Kapılar:**
  - Yeniden koştum: `uv run --frozen pytest -q tests/test_pip_audit_ignore.py tests/test_images_pinned.py tests/test_architecture.py tests/modules/sandbox tests/contracts/sandbox tests/modules/harness/test_browser_tools.py` → 298 passed, 11 skipped. `tests/test_type_checking.py` → 7 passed, çıkış 0. `ruff check . ../evals ../infra` → çıkış 0. `alembic heads` tek baş.
  - Koşmadım: tam backend takımı (yöneticinin raporu: 4761 passed; 3 hata yalnızca `test_type_checking.py`'de, pyright kurulu değildi, aynı dosyayı yukarıda 7 passed olarak yeniden koştum). Frontend değişmedi.

TESLİM NOTLARI: (ŞARTLI UYGUN; şartlar yukarıda, bulgu 1–2)

ÖNERİLER (karar etkilemez):
- ORTA-1 sonrası canlı kural testi 2026-12-31'de, her push'ta kırmızıya döner. Plan Risk `:67` hâlâ "2027-01-01'den sonra" diyor. Sürüm 6 bu cümleyi düzeltmeli. Adım 7 ve S2 planının fiilî son günü 12-30.
- DÜŞÜK-3: `914738bd`'deki `Güvenlik danışması:` satırında tarih ve rol öneki yok (`d22b8a8f` ve `683d945f` biçimiyle farklı). Betik denetlemiyor; sonraki commit'lerde aynı biçim kullanılmalı.
- `images` işinde sürümsüz purl'ler aynı CVE'yi dış imajlarda da 12-31'e dek gizliyor (security kabulü `683d945f`). K1 planı ölçümünde `--show-suppressed` kullanılmalı.
- Ubuntu glibc satırı Debian satırıyla aynı `id`'yi taşıyor (CVE-2026-136270). 7a, "bütün `pkg:deb/debian/` satırları" ölçütüyle yalnızca Debian satırını silmeli; Ubuntu satırı S2 planınındır.
