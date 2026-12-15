# GGI tasarım kapısı — 5. tur (2026-12-14)

PLAN SÜRÜMÜ: `840af37d083f21aae41ddcc307c43edf9861bbac` — `docs/planlar/GGI.md` (sürüm 5)
KARAR: UYGUN
ÖZET: Sürüm 5 yalnızca adım 1–3 ve 6'yı yeni ölçüme bağlıyor; 5c / 5d süreli istisnasını ve adım 7'yi (aşama 2) ekliyor. Bitmiş adımların kodu değişmiyor. 5c'deki üç satır ADR-079 ek 1 kural 1–3'e harfiyen uyuyor. Bunu canlı kural testinin `trivy_ignore_problems` işleviyle ölçtüm: satırlar 2026-12-14 ve 2026-12-31'de 0 sorun veriyor, 2027-01-01'de üçü de "geçmiş". Trivy eşleme iddiaları v0.75.0 kaynağıyla, Debian tarihleri ve sürümleri security-tracker `data/DSA/list` ile doğrulandı. Bu 5. tur; TL S1'de "takip bu planda" diyerek devam yolunu seçti (`03cc609d`), bu da §10'daki "böl / daralt / devam" sorusunu karşılıyor. Kalan bulguların hepsi ADR-102 madde 2 (A) türünde, aşağıda teslim notu olarak yazdım.

BULGULAR (önem sırasıyla): yok ((A) türü kalemler TESLİM NOTLARI'nda).

Kontrol edilenler:
- §10 / ADR-102:
  - Plan commit'inde `TL onayı:` satırı var. TL, `03cc609d` kaydında bu SHA'yı açıkça onayladı ("Onaylı, denetmene gönder (Önerilen)").
  - Plan iki karar sorusu içeriyor (S1, S2; sınır 3). S1 ve S2 planda koşullu dal olarak yazılmış; TL kaydı ikisinde de öneriyi seçti, plan metni değişmedi ((B) kaydı, §10).
  - Bir planda iki teslim kapısı (aşama 1 / aşama 2) için emsal var (`docs/planlar/AK.md`).
  - Sahiplik matrise uyuyor: `config.py` agent-engineer'da; testler "Testi kim yazar" kuralıyla değişikliği yapan devops'ta. Bu kural adım 4 ve 5b'de de böyle uygulandı (`f9361eff` ve `202b88c3` iletilerinde istisna satırı yok, gerekmiyor).
- ADR-079 ek 1 (`docs/adr/README.md:3448`):
  - Kural 1: dosya boş başlıyor (`202b88c3`).
  - Kural 2:
    - Her satırda `id`, `statement`, `expired_at` ve `purls` var.
    - `statement`'lar neden şimdi kurulamadığını (DSA tarihi, iki hafta, `APT_SNAPSHOT` getirmez) ve hangi sürümle kapanacağını (2.41-12+deb13u6, 3.5.10-1~deb13u1, adım 7) yazıyor.
    - Süre 17 gün, sınır 45.
    - Sandbox satırı için `Güvenlik danışması:` 5c'de var.
  - Kural 3: dosyayı yalnızca `security-nightly.yml:56,78` ve `scan.sh:42` okuyor; `locks` işi okumuyor (test `:139-151`).
- Trivy eşlemesi (v0.75.0 kaynağını indirdim):
  - `pkg/result/ignore.go:88-101`: `Match` alanları VE ile birleştiriyor.
  - `:118-128` ve `pkg/purl/purl.go:270-295`: tür, ad alanı ve ad birebir karşılaştırılıyor; satırda sürüm yoksa her sürüm tutuyor; niteleyici yalnızca satırda yazılıysa aranıyor.
  - `purl.go:81-84`: deb paketinde ad alanı işletim sistemi ailesi (`debian` / `ubuntu`), ad ikili paket adı.
  - `:131-140`: süresi geçen satır `Prune` ile düşüyor.
  - `MatchVulnerability` (`ignore.go:152-162`) `paths`'i `PkgPath`'e karşı eşliyor; npm kalıbındaki yol bu yüzden geçerli.
- §7.14, iki hafta kuralı:
  - DSA-6682-1 (04 Dec, openssl 3.5.10-1~deb13u1) ve DSA-6693-1 (08 Dec, glibc 2.41-12+deb13u6; CVE-2026-136270 listede) doğrulandı. İkisi de 20261125 anlık görüntüsünde yok.
  - Apt, zlib ve libzstd düzeltmeleri (11-04, 11-07, 11-24) anlık görüntüde var.
  - Bu anlık görüntüyle adım 1–3 kurala uyuyor. Adım 7'nin ölçütü ("ID iki sürümü de içerir, commit günü en az 14 günlük", `apt-cache policy` ile doğrulanır) tek yol bırakıyor.
- §1.1, yama: istisna ADR-079 ek 1'in tanımladığı bekleme süresi; bitiş tarihi ve kapanış adımı (7 ve S2 planı) belli. `Check-Valid-Until` için "Yama değildir" gerekçesi sürüm 2–4'te kabul edildi, metin değişmedi. npm'i kaldırmak yapısal çözüm, ama TL bunu süreyle ayrı plana bıraktı (S2, `03cc609d`). npm'in tar bulgusu "yukarı akışta bekliyor" türüne giriyor: npm 11.21.3 de tar 7.5.22 taşıyor.
- Etki haritası ve atıflar: üç `git grep` komutunu HEAD `03cc609d`'de yeniden koştum.
  - Plandaki satır numaralarının hepsi doğru: `compose.yml:1087/1160/1168/332`, `security-nightly.yml:74`, `Makefile:114/147/167`, `sandbox-service.yaml:26,28`, `k8s_escape_check.py:23`, `scan.sh:36`, `config.py:9`, `test_images_pinned.py:15,16,20,77-78,109`, `test_pip_audit_ignore.py:58`, `docs/08-dagitim.md:154/227/704`, `infra/sandbox/Dockerfile:5,19`, `requirements.txt:667`, `uv.lock:1439-1440`, `update.sh:187/245/247`, `ANAYASA.md:602`, `adr/README.md:2415/3428/3448`.
  - Python taban özeti 8 yerde aynı.
  - `trivyignore` tüketicileri tam listelenmiş.
- Kısaltılan metinlerin git atıfları: `f9361eff`, `bffd01dd`, `552bbf26`, `f5406bd2`, `202b88c3`, `cb9182b0`, `2b8d15c3`, `25d78647` ve `d1d48421` HEAD'in atası, konu satırları plandaki anlatımla aynı. `d1d48421` içinde "Şart → madde" tabloları var (`:347`, `:357`).
- Test planı (§9): kural testi canlı dosyayı denetliyor, 5c'de elle kırmızı deneme var. `uv run --frozen pytest -q tests/test_pip_audit_ignore.py tests/test_images_pinned.py` sonucu: 83 passed.
- 5d'nin dal taramasına bağlı olması kabul edilebilir:
  - Kalıp ve "yazılmayacak satır" kuralı planda sabit.
  - Her satır bir bulguya karşılık geliyor ve security'ye danışılıyor.
  - Teslim kapısı satırları tek tek denetler.
  - Yerel `docker run` §7.12 gereği seçenek değil.
  - Koşulu aşağıda 1. teslim notunda daralttım.

Şartların durumu (önceki kayıt varsa): Sürüm 4 kaydında (`2026-12-04-ggi-tasarim-4.md`) şart yok. Teslim notları 1–2 karşılandı (`202b88c3`, `bffd01dd`); 3–4 adım 6b'ye işlenmiş, teslimde doğrulanır.

TESLİM NOTLARI (teslimde doğrulanır):
1. GGI.md:241-251, 293-300 (5d, 6a): her tarayıcı satırı iki kalıptan birine birebir uymalı.
   - npm kalıbı yalnızca `usr/local/lib/node_modules/npm/node_modules/**/package.json` yolundaki bulguya uygulanır. Kalıptaki "çalışma anında kullanılmaz" cümlesi yalnızca orada doğru.
   - 6a listesinde iki kalıba da uymayan bulgu çıkarsa (ör. `/app` altındaki çalışma anı paketi, Chromium) 5d'ye satır yazılmaz. İş durur; tür (C).
   - Adım 6a'daki fark notu yalnızca kalıba uyan bulgunun sayısını ya da listesini günceller.
2. GGI.md:297-300 (5d) ve 295-296 (6a'da eklenen Debian satırları): bu commit'lerin iletisinde de `Güvenlik danışması:` satırı olmalı (ADR-079 ek 1 kural 2; plan tablosu 5d için "security danışılır" diyor ama adım metnindeki ileti satırında yok).
3. GGI.md:247-251 (5d npm kalıbı): `statement` neyle kapanacağını adıyla yazar: "imajdan npm kaldırılınca / Playwright MCP 0.0.87 tabanı (S2 planı)" (ADR-079 ek 1 kural 2, "hangi sürümle kapanacak"). Davranışsız metin farkı; (A).
4. GGI.md:315 (7a, aşama 2): yalnızca "üç" satır değil, 6a'da eklenenler dahil bütün `pkg:deb/debian/` satırları silinir. Kabul ölçütü (`:49`) de bunu istiyor.

ÖNERİLER (karar etkilemez):
- GGI.md:225: CVE-2026-136270'in `statement`'ında "anlık görüntü >= 20261208, 2026-12-22 sonrası" yazıyor, Tasarım ise `20261209T000000Z` / 12-23 diyor (`:255-257`). 20261208T000000Z glibc düzeltmesini içermeyebilir. Metin "harfiyen" olduğu için olduğu gibi girer; işleyen seçim Tasarım'daki ölçüt ve doğrulama komutudur.
- GGI.md:128: `_end_date_problems` atfı `:66-81` yazılmış, gerçekte `:68-82`.
- `docs/guvenlik/2026-10-tarama.md:35` `hisar-sandbox:2` için grep isabeti veriyor ama etki haritasında yok. Tarihli tarama raporu olduğu için değişmez; bir satırla anılabilirdi.
- Anayasa boşluğu (TL): "en az iki haftalık" kuralı §7.14 diye anılıyor (plan, `docs/08-dagitim.md:700`, ADR-079 ek 1), ama §7.14 metninde yok. Kural yalnızca ADR-079 Karar (araçlar), `.claude/agents/devops.md:109` ve `voice-engineer.md:47`'de yazılı.
- Anayasa boşluğu (TL): adım 6a / 6b dalı teslim kapısından önce push ediyor (TL onayıyla, sürüm 2–4'ten beri). §10'daki "push edilen aralık" kuralının gerekçesi `origin/main` (ADR, `docs/adr/README.md:4268`). Ana dal dışındaki dalın CI için push'u açıkça yazılı değil.
- Süreç: plan commit'indeki TL sözü K4 yönlendirmesi. Bu metnin onayı ayrı kayıtta (`03cc609d`). Onay sözünün plan metnini gördükten sonra plan commit'ine girmesi kanıt zincirini tek commit'te tutar.
- Dış imajlar (`images` işi) aynı `id` + `purl` satırlarıyla 12-31'e dek gizlenir. Trivy bastırılanları varsayılanda göstermez. K1 planı ölçümünde `--show-suppressed` kullanılabilir.
- Adım 2'nin security veto görev özetine `Check-Valid-Until` gerekçesinin tam metni eklenmeli (`git show d1d48421:docs/planlar/GGI.md`, § Tasarım). Sürüm 5 o metni yalnızca anıyor.
