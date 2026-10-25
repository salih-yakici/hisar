# Plan: GT — Tam güvenlik taraması

**Durum: onaylandı (TL, 2026-10-25: "onaylıyorum başla").** Kaynak: TL (2026-10-25): "sistemde full bir security scan yapalım";
kararlar: dört alanın hepsi (bağımlılık, kod, yapılandırma, canlı deneme), araçlar test aracı olarak §8'e,
önce rapor sonra düzeltme planı.

## Amaç ve çıktı
Platformun bugünkü hâlinin bağımsız güvenlik fotoğrafı. Çıktı tek rapor: `docs/guvenlik/2026-10-tarama.md` —
her bulgu için önem (kritik / yüksek / orta / düşük / bilgi), kanıt (dosya:satır ya da istek / yanıt, sır yok),
etki, öneri. Kod değişmez; düzeltmeler raporun ardından TL'nin seçtiği maddelerle ayrı plan. Açık kalanlar docs/09
güvenlik tablosuna satır olarak girer.

## Araçlar (önce yığın, sonra olgun açık kaynak; §6, §8)
| Alan | Araç | Neden | Yeni mi |
|---|---|---|---|
| Python kodu | **ruff `S` kuralları** (flake8-bandit) | yığında var; bugün bilerek kapalı (S608 gürültüsü) — tarama için tek seferlik açılır | hayır |
| Python bağımlılıkları | **pip-audit** (PyPA, Apache-2.0) | `uv.lock` → OSV / PyPI açık veritabanı | evet |
| npm bağımlılıkları | **npm audit** | npm'in kendisi, kurulum yok | hayır |
| Konteyner imajları, IaC, sır | **Trivy** (Aqua, Apache-2.0; sabit sürüm + özetli imaj) | bütün imajlar (backend, portal, sandbox, tarayıcı, sandboxd, dış imajlar), Compose / k8s manifestleri, depoda sır | evet |
| TS / çok dilli desen | **Semgrep CE** (LGPL-2.1, yalnızca açık kurallar, telemetri kapalı) | ön yüz ve Python için ikinci göz (XSS, açık yönlendirme, SSRF desenleri) | evet |
| Canlı (yalnızca yerel yığın) | **OWASP ZAP** baseline (Apache-2.0, sabit imaj) + kendi senaryolarımız (pytest canlı yardımcıları, `tests/live`) | başlık / çerez / pasif tarama ZAP'ta; mantık açıkları senaryoda | evet (ZAP) |

Yeni dört araç §8 "Test ve kalite" satırına (ADR-079), yalnızca geliştirme ve CI; üretimde çalışmaz. İndirmeler
(pip-audit paketi, Trivy / Semgrep / ZAP imajları) en az iki haftalık sabit sürümle, plan onayından sonra.

## Adımlar
1. **Araçlar + ADR-079 + §8.** Sürümler sabit; `make security-scan` hedefi (raporları `evals/reports/guvenlik/`'e,
   commit edilmez) — sonra CI'a bağlamak ayrı karar.
2. **Bağımlılık ve imaj taraması:** pip-audit, npm audit (ön yüz + üretim bağımlılıkları ayrı), Trivy imaj
   (tüm compose + sandbox imajları), Trivy config (Compose, `infra/sandbox/k8s`, Dockerfile'lar), Trivy secret
   (depo, `.env` hariç — `.env` yalnızca `check-env`).
3. **Statik analiz:** ruff S, Semgrep; her bulgu elle doğrulanır (yanlış pozitif raporda ayrı listelenir).
4. **Elle kod incelemesi** (security rolünün kontrol listesi): kiracı süzgeci + RLS (her SQL'de `tenant_id`, `FORCE`),
   yetki (rol, sahiplik, IDOR), oturum / CSRF / çerez, sır yönetimi ve loglarda sızıntı (§7.7), SSRF (MCP adresi,
   REST bağlantısı, webhook, tarayıcı), girdi / dosya yükleme (arşiv, MIME), sandbox ve tarayıcı yalıtımı, servis
   belirteçleri, LiteLLM anahtar kapsamı, Keycloak realm'leri, operatör konsolu.
5. **Yapılandırma ve altyapı:** Compose sertleştirme (kök, yetkiler, salt okunur, ağlar, açık portlar), Traefik
   üretim ayarı ve güvenlik başlıkları, `.env.example` üretim denetimi (`check-env` HISAR_ENV=prod), k3s ağ
   politikaları, Redis ACL, Postgres rolleri, yedek şifreleme.
6. **Canlı deneme (yalnızca yerel yığın, iki deneme kurumu, sonda temizlik):** ZAP baseline (portal, API, operatör
   konsolu); senaryolar — kurumlar arası erişim (her kaynak türünde kimlik değiştirme), rol yükseltme, CSRF,
   oturum sabitleme / iptali, API anahtarı kapsamı, gömme belirteci, hız sınırları, açık yönlendirme, SSRF (iç
   adres, DNS rebinding, yönlendirme), tarayıcı (file://, özel IP, yönlendirme, indirme), sandbox kaçışı
   (`make sandbox-check`, `make sandbox-browser-check`), talimat saldırısıyla onaysız yazma denemesi.
7. **Rapor:** önem sırasıyla bulgular, kapsam ve sınırlar (üretim taranmadı; GPU sunucusu ve WAF yalnızca belge
   üzerinden), yanlış pozitifler, önerilen düzeltme grupları. TL'ye sunulur → düzeltme planı ayrı.

## Kapsam dışı
Üretim sunucusuna karşı canlı tarama (TL'nin ayrı yazılı izniyle, ayrı plan); kaynak kodu dışarı gönderen SaaS
tarayıcılar (Snyk, Semgrep Cloud — §7.11); DoS / yük testi.

## Doğrulama
Araçlar sabit sürümle koşar ve raporları üretir; her kritik / yüksek bulgu elle yeniden üretilir (kanıtla);
canlı denemede açılan kurumlar, anahtarlar ve sandbox alanları sonda silinir (`deneme-*`); mevcut test takımı
yeşil kalır (kod değişmez).
