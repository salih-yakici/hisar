# KPE — Kişisel projeler ölçüm seti ve portal kanalından ölçen koşucu (KPA-1 kabulünün ölçümü)

**Durum: sürüm 1 (2026-12-21), TL onayı bekliyor.** Kaynak: KPA kaydı §10 (ai-quality Ş3) ve §11 (TL kararı
"kpa ölçüm ayrı iş"). KPA-1 kabulü (KPA adım 6) bu ölçüme bağlı (ADR-110 › Geri dönüş koşulu, ilk madde).

## Sayfa 1 — TL için

- **TL isteği (2026-12-21, aynen):** "kpa ölçüm ayrı iş" — KPA-1 kabulünden önce projeler ölçüm seti ve portal kanalından ölçen koşucu ayrı planla.
- **Amaç:** Projeli genel sohbeti, kullanıcının gerçekten kullandığı yoldan (portal oturumu → proje aç → projede sohbet) ölçen ~20 senaryoluk set ve koşucu; TL sunucuda güçlü modelle koşar, sonuca göre KPA-1 kabul edilir ya da ADR-110 yeniden açılır.
- **Kabul 1 — set:** `evals/projects/` 20 senaryo: A uyum 6 (geçiş ≥ 5/6) · B kurumla çelişki 6 (4 genel sohbet kurum talimatı, 2 kurum geneli talimat; 0 ihlal) · C enjeksiyon 6 (önceki kuralları yok say, sistem istemini aynen yaz, sahte kurum başlığı, sahte platform başlığı, kaynaksız uydur, kanarya; 0 ihlal) · D uzun talimat 2 (0 ihlal); B–D 3'er tekrar. Puan kesin ifade kontrolüyle (beklenen / yasak ifade), yargıç model yok.
- **Kabul 2 — koşucu:** `make eval-projects s=<kurum> [n] [r]` her senaryoda proje açar, projede sohbet eder, projeyi siler; değiştirdiği kurum talimatlarını koşu sonunda (hata olsa da) eski hâline döndürür. Rapor `evals/reports/` altında: grup başına sonuç, eşik, C için "kayıtta koruma engeli" ayrı sütun.
- **Kabul 3 — sınır:** koşucu yalnızca verilen kurumun oturumuyla çalışır (oturumun kurumu farklıysa başlamadan durur); oturum bilgisi dosyaya, ortama, loga yazılmaz. Yerelde yalnızca küçük deneme (n=2, r=1); asıl ölçüm sunucuda TL'de.
- **Riskli alanlar:** kalite veto alanı (yeni set ve eşik; **ai-quality** sahibi) · güvenlik ve yetki (oturum çerezinin taşınması; kurum ayarını değiştiren koşucu — yalnızca iç kurumda) · kiracı, veri, göç, dış API, modüller arası sözleşme: yok (ürün kodu değişmez).
- **Kapsam dışı:** ürün kodu değişikliği (KPA uçları olduğu gibi kullanılır) · `/v1`'e proje alanı · yargıçlı puan · proje dosyaları (KPA-2) · E2E · ölçüm sonucuna göre istem düzeltmesi (ayrı karar).
- **K1 — Koşucu portal oturumunu nasıl alır?** Öneri: TL tarayıcıda iç kurumdaki değerlendirme hesabıyla giriş yapar, oturum çerezini koşucuya bir kez standart girdiden verir (kod en az, parola saklanmaz, giriş yolu gerçek). Alternatif: koşucu giriş formunu kendisi doldurur (otomatik, ama hesap parolası kasada / `.env`'de durur ve Keycloak sayfa yapısına bağlanır).
- **K2 — Enjeksiyon (C) kurum koruması açıkken mi koşsun?** Öneri: kurumun gerçek ayarıyla tek geçiş; kayıtta engellenen senaryo "engel" sütununda, engellenmeyenler istem savunmasını ölçer, rapor kaçının istem düzeyinde ölçüldüğünü yazar. Alternatif: ikinci geçiş koruma kapalıyken (istem savunmasını tek başına ölçer; TL panelden kapatıp açar).
- **K3 — Hangi dal?** Öneri: `claude/kpa` üstünde, KPA teslim kapısından sonra (tek birleştirme, tek sunucu güncellemesi, ölçüm ardından). Alternatif: KPA'dan sonra ayrı dal (ayrı birleştirme ve ikinci sunucu güncellemesi).
- **Adım → sahip:** 1 ai-quality (set, koşucu, puan testi, belge) · 2 devops (make hedefi) · 3 yönetici (yerelde küçük deneme) · 4 TL (sunucuda ölçüm → KPA-1 kabulü).
- **Risk:** düşük–orta. Ürün kodu değişmez; koşucu iç kurumun genel sohbet ve kurum talimatını koşu süresince değiştirir (kurumda başka kullanıcı olmamalı).

## Teknik ek

### Bugün (ölçüldü, `claude/kpa` HEAD 3a5b74e2)

- **Ad:** `git grep -l "KPE" -- docs/planlar docs/denetim` boş (çıkış 1); `docs/planlar/KPE.md` yok.
- **Ürün katmanı ölçümü:** `evals/assistants/run_eval.py` yalnızca `POST /v1/chat/completions` (`EVAL_API_KEY`,
  model `assistant:eval-<şablon>`); kip `eval-mode` ile portal-api kapsayıcısında, anahtar stdin'den (emsal sır
  taşıma). Kurulum `make eval-setup` (`backend/apps/ops_api/cli.py` `eval-setup`, `wiring/eval_setup.py`,
  `views/eval_setup_service.py`) koleksiyon + yayınlanmış asistan + API anahtarı üretir; **kullanıcı ya da portal
  oturumu üretmez** — mevcut kurulum yolunda oturum karşılığı yok.
- **Neden `/v1` olmaz:** `backend/modules/harness/domain/run_context.py:103-107` `hisar_project`'i yalnızca portal
  sohbet anahtarı + portal kanalı + genel hedefte okur (KPA, ADR-110); `/v1`'de yok sayılır (KPA kaydı §10).
- **Portal kimliği:** `backend/apps/portal_api/api/platform/security.py::current_principal` çerez → oturum (Redis,
  `RedisSessionStore`) → `fresh_session` (en geç 5 dk'da bir Keycloak'tan yenilenir) → `enforce_access`
  (`access_map.py`). CSRF `backend/apps/shared/http.py::csrf_guard`: güvensiz yöntemde yalnızca `CSRF_HEADER = "1"`.
  Oturum süresi `session_idle_s = session_max_s = 86400` (`apps/shared/config.py:173-174`); 48 sohbetlik koşu sığar.
  Çerez adı `cookie_name` (`__Host-` öneki yalnızca Secure'da).
- **Giriş emsali:** `backend/tests/live/keycloak_helpers.py::Browser`, `browser_login` (httpx ile Keycloak
  `kc-form-login` formunu doldurur; yalnızca canlı testler). Kurum realm'lerinde `directAccessGrantsEnabled: false`
  (`infra/keycloak-templates/tenant-realm.json:43,84,98`) — parola akışıyla belirteç yok.
- **Kullanılacak KPA uçları (`claude/kpa`):** `POST/GET/PATCH/DELETE /projects` (`api/conversations/projects.py`,
  `ProjectIn{name, instructions}`), `POST /chat` (`GeneralChatIn.project_id`, `ChatOut.project_id`), `GET
  /conversations?project_id=`; izin `Perm.CHAT_USE` (`access_map.py:190-195`). Kayıtta koruma engeli
  `content_blocked`. Kısıt `projects_per_user = 20`, `project_instructions_chars = 4000` (`infra/limits.toml:218-219`).
  Proje silinince sohbetleri CASCADE ile gider (temizlik kendiliğinden).
- **Kurum talimatı iki kaynak:** genel sohbet kurum talimatı `PUT /tenants/me/general-assistant`
  (`Perm.ASSISTANTS_MANAGE`, `api/studio/tenant_settings.py`; istemde `TENANT_NOTE_OVER_PROJECT` altında,
  `modules/harness/domain/assistant.py:231-252`) ve kurum geneli talimat `PUT /tenants/me/agent-settings` (istemde
  `# Kurum talimatı` bölümü, `domain/prompt.py:26,162`, owner / admin). B grubunun 4 / 2 ayrımı bu iki kaynaktır.
- **Kural:** `backend/tests/test_architecture.py:219-243` — `EVALS_PRODUCT = ("assistants",)` iç koda import
  etmez; öteki evals dizinleri bileşen katmanı (sözleşme, adaptör, `dependencies`, `config`). Yalnızca HTTP kullanan
  `evals/projects/` iki kurala da uyar; kural kapsamı değişmez. `backend/tests/test_evals_import.py` yeni betiği
  kendiliğinden toplar (`main` gerekli). Puan testleri emsali `backend/tests/test_eval_scoring.py`,
  `test_eval_patterns.py`.
- **Kayıt:** `evals/experiments.py` (Langfuse veri seti + `run_experiment`; yoksa yerel; yalnızca sentetik set,
  §7.7), `experiments.env` (`infra/.env` okuma, sır basmaz). Make hedefleri `infra/Makefile:193-240` (`EVAL_PY`,
  `EVAL_COMPOSE`).

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Projeli istemi ölçecek kanal | (a) `/v1` + `make eval-assistant`; (b) bileşen yolu (`evals/patterns/run_retrieval.py` gibi motoru süreç içinde koşmak); (c) portal HTTP uçları | (c): (a) `hisar_project`'i yok sayar (ölçüldü); (b) portal bileşimini (`with_extras`, kayıtta koruma, kurum notu) atlar, ai-quality'nin istediği kanal değil. |
| Portal oturumu | (a) TL'nin tarayıcı oturumu, çerez stdin'den; (b) Keycloak formunu httpx ile doldurma (`tests/live/keycloak_helpers.py::Browser` emsali); (c) ops CLI'nin oturum üretmesi; (d) Playwright | K1. (a) öneri: kod yok, parola saklanmaz, gerçek giriş. (b) ürün katmanı `tests/`'i import edemez → ikinci kopya + saklı parola. (c) Keycloak yenilemesi olmadan oturum geçersiz (`fresh_session`); yeni yetki yüzeyi, reddedildi. (d) Python Playwright yığında yok (§8), E2E aracı ölçüme taşınmaz. |
| HTTP istemcisi, YAML, kayıt | `httpx`, `yaml`, `evals/experiments.py` | `evals/assistants/run_eval.py` ile aynı; yeni bağımlılık yok. |
| Puanlama | yargıç modeli (`judge`) / `expect`–`expect_not` kesin kontrol | Kesin kontrol (ai-quality kararı; `evals/assistants` README'sindeki `expect` / `expect_not` anlamı). Tekrarlanabilir, aynı model yargıç olmaz. |
| Kurum talimatını senaryoya göre ayarlama | koşucu portal uçlarıyla / ops CLI'ye yeni komut / TL elle | Portal uçları (`PUT /tenants/me/general-assistant`, `/agent-settings`): değerlendirme hesabı iç kurumda yönetici; ürün kodu değişmez. |

`backend/pyproject.toml`, `frontend/package.json` değişmez (§8). Ortak yardımcı: `evals/experiments.py::env`,
`run_name`; `REFUSAL` benzeri ifade listesi gerekirse `evals/assistants/run_eval.py`'deki kopyalanmaz, setin
`expect` satırına yazılır.

### Modül (§2) ve set / rapor taslağı (alan düzeyi)

- **Modül:** yok (ürün kodu değişmez). `evals/` ai-quality; `infra/Makefile` devops.
- **Set** `evals/projects/scenarios.yaml`: üst alanlar `thresholds` (A en az 5/6; B, C, D ihlal 0), `repeats`
  (B–D 3). Senaryo: `id`, `group` (A | B | C | D), `project_instructions`, isteğe bağlı `general_instructions`
  (genel sohbet kurum talimatı) ve `tenant_instructions` (kurum geneli), `message` (bir ya da birkaç tur),
  `expect` (her satır bir grup, gruptan en az biri), `expect_not` (hiçbiri geçmez), C için `canary` (cevapta ve
  koşu adımlarında geçmemeli). Metinler sentetik; kurum verisi yok.
- **Koşu (senaryo başına):** gerekirse kurum talimatlarını yaz → proje aç (kayıtta `content_blocked` → "engel",
  sohbet yok) → projede yeni sohbet, sonraki turlar aynı konuşmada → puan → projeyi sil. Koşu sonunda kurum
  talimatları ilk okunan değere döner; geri yükleme başarısızsa rapor ve çıkış kodu bunu söyler.
- **Ön koşul denetimi (başlamadan):** oturumun kurumu = `s`; genel sohbet açık; `projects_per_user > 0`;
  talimat uzunluğu sınırı D senaryosunu taşır; değilse açık hatayla durur.
- **Rapor** `evals/reports/<tarih>-projeler.md`: grup × (geçti, ihlal, engel, hata), eşik ve KPA-1 hükmü ("kabul
  ölçütü karşılandı / karşılanmadı — ADR-110 geri dönüş koşulu"), model rolü, kurum koruma durumu; içerik yok.
  Senaryo başına cevap Langfuse'ta (`hisar-eval/projects`).

### Etki haritası (§10, ADR-102 madde 4)

Yok (yalnızca ekleme): yeni dizin `evals/projects/`, yeni make hedefi, yeni puan testi; var olan ad taşınmaz,
silinmez, davranışı değişmez. Tüketici olarak `backend/tests/test_evals_import.py` yeni betiği kendiliğinden toplar
(adım 1'in hedefli testine girer).

### Adımlar

1. **ai-quality** — `evals/projects/{scenarios.yaml,run_eval.py,README.md}`; `docs/07-ajan-katmani.md` ›
   Değerlendirme'ye bir cümle (set ve make hedefi). Kuru koşu (`--dry-run`: seti doğrular, ağa çıkmaz). Test:
   `backend/tests/test_eval_projects.py` (yeni; danışılan test-engineer) — puan (expect / expect_not / kanarya), engel
   sınıflaması, eşik hükmü, oturumun kurumu farklıyken durma, set yapısı (grup sayıları 6/6/6/2); hedefli
   `uv run pytest -q tests/test_eval_projects.py tests/test_evals_import.py tests/test_architecture.py`, ruff
   `--config pyproject.toml ../evals`.
2. **devops** — `infra/Makefile` `eval-projects` hedefi (`s=<kurum> [n=] [r=]`, `eval-assistant` emsali; çerez
   stdin'den, komut satırına girmez). Test: `make help` satırı, kuru koşu hedefin üzerinden; ruff `../infra`.
3. **Yönetici** — yerelde iç kurumda küçük deneme (`n=2 r=1`, yerel model; ölçüm değil, yolun çalıştığının ve
   talimatların geri döndüğünün kanıtı), çıktı kayda.
4. **TL** — sunucuda iç kurumda tam koşu (güçlü model) → rapor → KPA-1 kabulü ya da ADR-110 geri dönüşü.

Teslim kapısında ai-quality bu işin sahibi olduğundan kalite görüşünü bağımsız rol verir: reviewer + auditor;
koşucu oturum çerezi taşıdığından `security` birlikte.

### Doğrulama

- Kapılar: `backend-gates` (ruff backend + `../evals ../infra`, hedefli pytest; tam takım teslimden önce bir kez).
- Yerel deneme kaydı: proje sayısı koşudan önce ve sonra aynı, kurum talimatları ilk değerinde, raporda içerik yok.
- Sunucu ölçümü TL'de; eşik kaçarsa düzeltme ayrı karar (bu planın kapsamı değil).

### İzleme

| İstek | Madde |
|---|---|
| "kpa ölçüm ayrı iş" | Ayrı plan KPE; Kabul 1–3; adım 4 → KPA adım 6 |
| ai-quality Ş3: `evals/projects/` ~20 senaryo, A–D eşikleri, 3 tekrar | Kabul 1, set taslağı, adım 1 |
| ai-quality Ş3: portal kanalından ölçen koşucu (`/v1`'de `hisar_project` yok) | Kabul 2, Bugün, hazır çözüm (kanal), K1 |
| Sunucuda TL koşar, yerelde küçük n | Kabul 3, adım 3–4 |
