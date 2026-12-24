# PJY — Projeler ana menüde ayrı giriş: kendi sayfaları, geçmiş paneli yalnız sohbetler

**Durum: sürüm 1 (2026-12-22), maket TL onaylı (Seçenek A: "ana menüde ayrı "Projeler" girişi (önerim): uygundur"); plan TL onaylı 2026-12-22 ("uygundur olmasın"): K1 yönetici kararı (öneri), K2 TL kararı (proje sayfasında Geçmiş paneli yok). Kod SBN main'e girdikten sonra başlar.**

## Sayfa 1 — TL için

- **TL isteği (2026-12-22, aynen):** "projects'in geçmiş altında olması da kötü ya tasarım olarak, onunda tasarım olarak başka yerde olması lazım bence." Maket seçimi (aynen): "ana menüde ayrı "Projeler" girişi (önerim): uygundur".
- **Amaç:** Projeler bir "yer" olur. Ana menüde kendi girişi ve kendi sayfaları olur. Sohbet ekranının geçmiş paneli yalnız sohbetleri gösterir.
- **Kabul 1:** ana menünün Genel grubunda, Sohbet'in hemen altında klasör simgeli **Projeler** girişi var; basınca Tüm projeler sayfası açılır (`/projects`). Tüm projelerde, proje sayfasında ve proje sohbetinde (`/projects/<proje>`, sohbet açıkken `?conversation=<sohbet>`) menüde Projeler seçili görünür, Sohbet seçili görünmez.
- **Kabul 2:** giriş yalnız şu üç koşulda görünür: kişinin sohbet izni var, kurumda genel asistan açık ve kurumun proje sınırı 0'dan büyük. Kurum bilgisi yüklenene kadar giriş görünmez (açılıp kaybolmaz). Kapalı kurumda proje adresleri bugünkü "kapalı" ekranlarını gösterir; dönüş düğmesi kuralları aynen kalır, proje isteği atılmaz.
- **Kabul 3:** Tüm projeler ve proje sayfası bugünkü içerik ve davranışla çalışır: kartlar, sayı / sınır, Yeni proje, Düzenle / Sil, talimat kartı, projenin sohbetleri, proje çipi, 404 / 403 ekranları. Projede yeni sohbet projeye bağlı açılır. İlk cevap akarken ekran yeniden kurulmaz. Proje sohbetinin yazma kutusu genel sohbetle aynı yetenekleri ve aynı "Verilerin nasıl saklanır" notlarını taşır.
- **Kabul 4:** proje sayfasının başlık satırında konum yolu görünür: "Projeler › <ad>", sohbet açıkken "<ad> › <sohbet>"; parçalar tıklanır. Açık proje sohbetinde **Yeni sohbet** aynı projede yeni sohbet açar. Proje sayfasında Geçmiş paneli yoktur (K2).
- **Kabul 5:** Sohbet ekranının geçmiş panelinde ve dar ekran çekmecesinde yalnız şunlar kalır: Yeni sohbet, arama, sohbetler. Projeler bölümü kalkar. Proje sohbeti listede proje adıyla görünür, basınca proje sayfasında açılır. Kurumda projeler kapalıysa proje sohbeti bugünkü gibi Sohbet ekranında açılır; şerit ve hedef adı aynen kalır.
- **Kabul 6:** eski adresler (`/chat?view=projects`, `/chat?project=<proje>` ve sohbetli hâli) yeni adrese yönlenir. Geri tuşu yönlenen adrese takılmaz; projeye ve sohbete geri tuşuyla bugünkü gibi dönülür.
- **Riskli alanlar:** güvenlik ve aydınlatma dolaylı: proje sohbetindeki notlar (SBN security şartları) değişmez, genel sohbetle aynı parçadan gelir ve Kabul 3 testiyle sabitlenir. Yetki: giriş yalnız arayüz kolaylığıdır, yaptırım sunucuda (403 `projects_disabled`, sahibi dışındakine 404) ve değişmez. Kiracı, veri, göç, modüller arası sözleşme, üretilen şema, dış API, kalite: yok. Arka uç değişmez.
- **Kapsam dışı:** proje özelliklerinin kendisi (alanlar, sınırlar, form, metinler) · proje sayfasında geçmiş paneli · proje dosyaları / Çıktılarım (KPA-2/3) · `/chat?conversation=<proje sohbeti>` adresinin projeye yönlenmesi (bugünkü gibi Sohbet ekranında açılır) · E2E koşusu.
- **K1 (yönetici kararı, öneri uygulanır) — Girişin kurum koşulu nerede?** Öneri: uygulama kabuğu menüyü kurum bilgisine göre süzer, menü tanımı değişmez (operatör konsolu emsali). Alternatif: menü öğesine yeni bir "kurum koşulu" alanı; ortak kabuk bunu yorumlamak için kurum bilgisini öğrenmek zorunda kalır, operatör konsolu da aynı kabuğu kullanır.
- **K2 (TL kararı 2026-12-22: "uygundur olmasın") — Proje sayfasında Geçmiş paneli olsun mu?** Öneri: olmasın. Projenin sohbetleri proje sayfasında listelenir, bütün geçmiş menüden bir tıkla Sohbet ekranında. Alternatif: proje sayfasında da Geçmiş paneli; Sohbet ekranının çerçevesi proje rotasına da taşınır (daha çok kod, iki ekranda aynı panel).
- **Adım → sahip:** 1–3 frontend-engineer (bölme, yeni sayfalar ve menü, eski yerin kaldırılması) · 4 yönetici (teslim kapısı: reviewer + auditor) · TL (onay, push).
- **Risk:** düşük. Yalnız ön yüz, yeni bağımlılık yok. Asıl maliyet sohbet bileşenini iki ekranda aynı ayarlarla kuran ortak parçanın ayrılması (adım 1).

## Teknik ek

### Bugün (ölçüldü)

Taban: SBN dalı `claude/sbn` @ c377c746 (SBN adım 3; ana dal 7ce45f65 + SBN). PJY kodu SBN main'e girdikten sonra güncel HEAD'de yeniden ölçülür.

- **Projelerin yeri:** `frontend/src/features/conversations/components/chat-home.tsx` (SBN'de 364 satır):
  - kural :107-110: `projectsOn = generalEnabled && useTenantLimits().projects_per_user > 0`; `useProjects(projectsOn)`;
  - gezinme :112-123: `openProject`, `openProjects`, `goHome`; `openConversation` proje sohbetini `{project, conversation}` ile açar;
  - geçmiş etiketi :124: `labelOf`, proje sohbetinde proje adı (liste `useProjects`'ten);
  - panel :157-181: `ChatSidebar` `projects` yuvasına `ProjectsPanel`;
  - başlık :215-226: `newChat` (projede aynı projeye, SBN), `crumbs` ("Projeler", "<ad>", "<ad> › <sohbet>");
  - sohbet kurulumu :228-283: `chat(slots?)`, `TargetChat`'i hedefe göre (ek, ham yükleme, resim, konuşan, ses, `generalVoiceNotice` / `notice`, `orphan` şeridi) kurar; `ProjectView` aynı işlevi `chat` prop'uyla alır;
  - gövde :329-359: `view === "projects" || projectId` → `GeneralOff` / `ProjectsOff` / `ProjectsPage` / `ProjectView`, değilse `chat()`.
- **Bileşenler:**
  - `projects-panel.tsx` (112 satır): tek tüketici `chat-home.tsx:22,168`;
  - `chat-sidebar.tsx:12,18,26`: `projects` yuvası;
  - `chat-header.tsx` (SBN, 94 satır): geçmiş düğmesi, çekmece, konum, "Yeni sohbet";
  - `project-view.tsx` (140 satır, `ProjectChatSlots`), `projects-page.tsx` (108, kendi `h2` "Projeler"), `project-parts.tsx` (`ProjectsOff`, `GeneralOff`, `ProjectNotFound`);
  - yorumlar `project-view.tsx:40`, `projects-page.tsx:2` `ChatHome`'u anar.
- **Adres:**
  - `frontend/src/routes/_app/chat.tsx` (114 satır, 8 hook; ince rota sınırı `frontend/src/test/rules/layers.ts:38-39` 120 satır / 8 hook): arama şemasında `project` :24, `view` :26; `replace` kuralı :95;
  - `ChatLocation.project` / `.view`: `features/conversations/types.ts:2-9`; tüketicileri yalnız `chat-home.tsx` ve `chat.tsx` (`git grep -n ChatLocation`);
  - `?project=` / `view=projects` üreten başka kod yok: `git grep` ön yüzde yalnız `chat-home.tsx`, arka uçta ve `catalog/`'da yok, belgede docs/10:498-500.
- **Menü:**
  - `frontend/src/app/navigation.ts:96`: `{ to: "/chat", … perm: "conversations.chat.use" }`; `NavItem.to` sabit yol birliği :43-76;
  - `activeItem` :189-194 en uzun öneki seçer, `/projects/<id>` "Projeler"i seçili gösterir;
  - süzgeç `frontend/src/app/app-shell.tsx:79-82` yalnız `perm`; emsal `frontend/src/routes/ops.tsx:31-34`: düzen menüyü süzüp `groups` olarak verir;
  - `frontend/src/routes/-app/app-layout.tsx` bugün `/tenants/me` okumaz;
  - kurum bilgisi `lib/tenant-limits/api.ts::tenantQueryOptions` (`general_assistant`, `limits.projects_per_user`); "yüklenmeden kapalı" emsali `lib/tenant-limits/hooks.ts::useImageInputAllowed`; `useTenantLimits` yüklenmeden 20 döner (`defaults.ts:40`), menüde kullanılamaz.
- **Rota ve dağıtım:**
  - eski adres yönlendirme emsali `beforeLoad` + `redirect({ …, replace: true })`: `routes/_app/assistants/index.tsx:20-22`, `routes/_app/settings.tsx:27-30`; ayrık detay rotası emsali `routes/_app/tasks_.$taskId.tsx`;
  - `@tanstack/react-router` ^1.170.41; `routeTree.gen.ts` yalnız `vite build` / `vite dev` ile yenilenir;
  - sunucuda `/projects` portal'a gider: Traefik `infra/traefik/dynamic.yml:137-140` portal artık kuralı (öncelik 10), API yalnız `PathPrefix(/api)` (:111); `/api-keys` istisnası (:126) `/api` önekine takıldığı içindir, `/projects` takılmaz; `frontend/nginx.conf:21` SPA yedeği. Altyapı değişmez.
- **Testler:**
  - `routes/_app/-chat/chat-projects.test.tsx` (311 satır, 20 test): Tüm projeler dört durum + sınır; proje sayfası dört durum; 404 / 403 / kısıt 0 (panel yok, adres 403 ekranı, proje isteği yok; eski sohbet şeridi, geçmişte hedef adı); genel kapalı (ekran, ilk asistana dönüş, asistan yoksa düğme yok, şerit yok); panel (Projeler Sohbetler'in üstünde, proje sohbeti proje adıyla); gönderim (`project_id`, devamda `conversation_id`, konum); silme onayı;
  - SBN `chat-layout.test.tsx:224-250`: "projedeki sohbette aynı projede yeni sohbet açar";
  - `routes/-app/app-layout.test.tsx` (4 test, `/settings` üzerinde; `/tenants/me` sahtelenmiyor);
  - `features/conversations/components/project-form-dialog.test.tsx` adresten bağımsız.
- **E2E:** `frontend/e2e/`'de proje senaryosu yok: `git grep -n -i -E "proje|project=|view=projects" -- frontend/e2e` yalnız Playwright `info.project.name`, bir yorum (`sandbox-network.spec.ts:14`) ve bir ek dosyası metni (`chat.spec.ts:75-79`) döndürür. `e2e/chat.spec.ts:35-50` paneldeki "Yeni sohbet"i kullanır, o düğme kalır. E2E dosyası değişmez, koşu yok.
- **Belgeler:** docs/10:498-500 (adresler), :515-534 (KPA paragrafı: "geçmiş panelinde … Projeler bölümü", "Projeler bölümü yok"); docs/mimari-harita.md §8 :298 ekran satırı ("Sohbet, Playground"). :359 KPA-1 tarihçe satırıdır, değişmez.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Ayrı adres | arama parametresi (bugün) / TanStack Router dosya rotası | Dosya rotası: `/projects` ve ayrık `/projects/$projectId` (emsal `tasks_.$taskId.tsx`), `conversation` arama parametresi `validateSearch` + zod (yığın, `nuqs` dersi). Menünün seçili öğesi `activeItem` önekiyle kendiliğinden doğru. |
| Eski adres | bileşende etkiyle `navigate` / rotanın `beforeLoad` + `redirect` | `beforeLoad` + `redirect({ replace: true })`. Emsali `assistants/index.tsx`, `settings.tsx`. Çizimden önce yönlenir, geçmişte kayıt bırakmaz. Kalıcı; birkaç satır. |
| Girişin kurum koşulu | `NavItem`'a alan + `AppShell` kurum bilgisini öğrenir / düzende süzgeç (`ops.tsx:31-34`) | Düzende süzgeç (K1). `AppShell` iki konsolda ortak ve kurumdan habersiz kalır. Menü tanımına yeni alan girmez. |
| "Projeler açık mı" kuralı | her yerde satır içi (bugün `chat-home.tsx:108-109`) / `lib/tenant-limits/hooks.ts`'te tek tanım | Tek tanım `lib/tenant-limits/hooks.ts`'te; `useImageInputAllowed` emsali, yüklenmeden kapalı. Üç kullanıcısı var (menü, Sohbet ekranı, proje rotaları); özellikler birbirini import etmez, kabuk `features`'a bağlanmaz. |
| Sohbeti proje rotasında aynı ayarlarla kurmak | proje rotası `ChatHome`'u proje kipinde çizer (bugünkü bağ) / `chat()` gövdesini kopyalamak (S17 tekrar kuralı) / gövdeyi ayrı bileşene taşımak | Ayrı bileşen, `features/conversations/components` altında (öneri ad `chat-surface.tsx`). Hedefe göre `TargetChat` kurulumu (ek, ham yükleme, resim, konuşan, ses, notlar, şerit) tek yerde kalır. `ChatHome` ve proje sayfası bunu kullanır; aydınlatma notları iki ekranda aynı kaynaktan gelir. |
| Rota düzeyi veri (kurum, asistanlar, genel asistan yetenekleri, ses) | proje rotasında `chat.tsx`'i kopyalamak (8 hook sınırı, S17) / ortak hook | Ortak hook `routes/_app/-chat/` altında (`use-chat-speech.ts` emsali; öneri ad `use-chat-setup.ts`). Yükleniyor / hata kuralı iki rotada aynı olur. |
| Proje sayfasının başlık satırı | yeni başlık bileşeni / SBN `ChatHeader` | `ChatHeader`; geçmiş düğmesi ve çekmece isteğe bağlı olur, ikinci başlık bileşeni yazılmaz. |
| Simge | yeni varlık / `lucide-react` `FolderIcon` (kurulu, `projects-panel.tsx`'te kullanılıyor) | `FolderIcon`. |

Yama şüphesi (§1.1): yok. Yönlendirme ve rota yığının kendi mekanizmasıyla kurulur; özel durum dalı yok.

### Modül ve sözleşme

Yalnız ön yüz: `features/conversations`, `app/navigation.ts`, `routes/-app/app-layout.tsx`, `routes/_app/`, `lib/tenant-limits`. Arka uç, uçlar (`/api/projects`, `/api/conversations?project_id=`), OpenAPI ve `*.gen.ts` değişmez; yeni hata kodu yok. Bileşen ve adres sözleşmesi (alan düzeyi):

- **Adres:**
  - yeni `/projects`; yeni `/projects/$projectId` + `conversation?: uuid`;
  - `/chat` arama şemasında `project` ve `view` yalnız yönlendirme için okunur; `ChatLocation`'dan `project` ve `view` kalkar.
- **Menü:** `NavItem.to` birliğine `"/projects"` eklenir. `NAV_GROUPS` Genel: Sohbet, Projeler (`FolderIcon`, `perm: "conversations.chat.use"`), Panel, Analitik.
- **Kural:** `lib/tenant-limits/hooks.ts`'e "kurumda projeler açık" okuyucusu. Kurum yüklenmeden `false`; sonra `general_assistant && projects_per_user > 0`.
- **Bileşenler:**
  - `ChatHome`'dan `projectId`, `view` prop'ları kalkar; geçmişten proje sohbetini açmak için çağırana yeni geri çağrı (rota `/projects/$projectId` adresine gider);
  - `ChatSidebar.projects` yuvası kalkar; `ProjectsPanel` silinir;
  - `ChatHeader`: geçmiş ile ilgili prop'lar isteğe bağlı;
  - `ProjectView`, `ProjectsPage`: içerik aynı, gezinme geri çağrıları yeni adrese. Sayfa başına tek `h1`: Tüm projelerde "Projeler", proje sayfasında görünmez `h1`. Sekme başlığı "Projeler".
- **Çeviri:** menü etiketi "Projeler" (`locales/en`, mevcut değerle aynı: "Projects").

### Etki haritası (§10, ADR-102 madde 4)

Hepsi frontend-engineer'ın; başka sahipli tüketici yok.

- **Taşıma (adım 1, davranışsız):**
  - sohbet kurulumu `chat-home.tsx` → yeni bileşen dosyası; tüketicisi `chat-home.tsx`, `project-view.tsx` (`ProjectChatSlots`);
  - rota verisi `chat.tsx` → `routes/_app/-chat/` hook; tüketicisi `chat.tsx`;
  - proje kuralı `chat-home.tsx` → `lib/tenant-limits/hooks.ts`.
  - Testler: `routes/_app/-chat/*.test.tsx`, `features/conversations`.
- **Ekleme (adım 2):**
  - `navigation.ts` (`NavItem.to` birliği): tüketicileri `app-shell.tsx`, `routes/ops.tsx` (yalnız tip), `activeItem`;
  - `app-layout.tsx` artık `/tenants/me` okur: `app-layout.test.tsx` sahte yanıtı;
  - `routeTree.gen.ts` yeniden üretilir.
- **Kaldırma (adım 3):**
  - `ChatLocation.project` / `.view`, `ChatHome.projectId` / `.view`, `ChatSidebar.projects`, `ProjectsPanel`: tüketicileri yukarıda ölçüldü (`chat-home.tsx`, `chat.tsx`, `chat-sidebar.tsx`); testler `chat-projects.test.tsx`, SBN `chat-layout.test.tsx:224-250`;
  - eski adresler: docs/10:498-500.
- **Belgeler:** docs/10 Sohbet bölümü (:498-500, :515-534; menü girişi ve proje sayfası başlığı); docs/mimari-harita.md §8 ekran satırı. Etkileşimli harita güncellemesi gerekirse yönetici.
- **Eval, e2e, arka uç:** yok.
- **SBN sırası:** SBN aynı dosyalara dokunuyor (`chat-home.tsx`, `chat-sidebar.tsx`, `chat-header.tsx`, `target-chat.tsx`, `chat-layout.test.tsx`, `chat-page.test.tsx`, docs/10). PJY kodu SBN main'e girince başlar; satır numaraları o HEAD'de yeniden ölçülür. SBN teslim notu 3'teki "projede `onNavigate({ assistant: GENERAL_VALUE, project })`" davranışı PJY'de proje rotasının "Yeni sohbet"ine geçer (Kabul 4); testi taşınır, silinmez.

### Adımlar

Her adım ayrı commit ve yeşil. Rota dosyası değişen adımda önce `npx vite build`, sonra `npx tsc -b --noEmit`. Hedefli koşu: `npx vitest run src/routes/_app/-chat src/routes/_app/-projects src/routes/-app src/features/conversations src/components/shared/chat`, kural testleri (`architecture`, `code-standard`, `i18n-keys`) ve lint.

1. **frontend-engineer — bölme (davranışsız, §4.2.12):** sohbet kurulumu ayrı bileşene; rota verisi ortak hook'a; "projeler açık" kuralı `lib/tenant-limits/hooks.ts`'e. Hepsi bugünkü tüketicileriyle. Testler değişmeden yeşil.
2. **frontend-engineer — yeni sayfalar ve menü (ekleme):**
   - Kod: `routes/_app/projects.tsx`, `routes/_app/projects_.$projectId.tsx` (ince; veri adım 1 hook'undan). Proje sayfası çerçevesi `features/conversations/components` altında: sabit yükseklik, yalnız yazışma kayar, `ChatHeader` geçmişsiz, `ProjectsPage` / `ProjectView`, kapalı ekranları.
   - Menü öğesi ve `app-layout.tsx` süzgeci (K1). Çeviri. Bu adımda eski adresler çalışmaya devam eder.
   - Testler (rota, `renderRoute`):
     - `chat-projects.test.tsx`'in sayfa testleri `routes/_app/-projects/` altına yeni adreslerle taşınır: Tüm projeler ve proje sayfası dört durum, sınır, 404 / 403 / kısıt 0 / genel kapalı adres ekranları, gönderim, devam, konum, silme. Hiçbiri silinmez ya da daraltılmaz; dosya 400 satırı aşarsa ikiye bölünür.
     - Yeni: proje sohbetinde "Verilerin nasıl saklanır" genel sohbetle aynı notları gösterir; açık proje sohbetinde başlıktaki "Yeni sohbet" aynı projeye götürür, boş proje sayfasında pasif; ilk cevap akarken adres değişince sohbet yeniden kurulmaz.
     - `app-layout.test.tsx`: giriş Sohbet'in altında görünür; `/projects` ve `/projects/<id>` adreslerinde seçili, Sohbet seçili değil; kısıt 0, genel asistan kapalı, izin yok ve kurum yüklenmeden görünmez.
3. **frontend-engineer — eski yerin kaldırılması ve yönlendirme:**
   - Kod: `chat.tsx` `beforeLoad` yönlendirmesi; `ChatHome` proje dalları, `ProjectsPanel` (`projects-panel.tsx` silinir), `ChatSidebar.projects`, `ChatLocation.project` / `.view` kalkar. Geçmişten proje sohbeti `/projects/<id>?conversation=<kimlik>` adresine gider.
   - Testler:
     - `chat-projects.test.tsx`'te kalanlar Sohbet ekranı testi olarak yeniden yazılır: panelde ve çekmecede Projeler yok; proje sohbeti proje adıyla, basınca proje sayfası; kısıt 0'da eski sohbet şeridi ve hedef adı; genel kapalıda şerit yok.
     - SBN `chat-layout.test.tsx:224-250` proje rotası testine taşınır.
     - Yeni: üç eski adres yeni adrese yönlenir, geçmişte eski adres kalmaz.
     - Boşalan `chat-projects.test.tsx` kaldırılır; her testin yeni yeri commit iletisinde listelenir.
   - Belgeler: docs/10, docs/mimari-harita.md §8, `project-view.tsx` / `projects-page.tsx` yorumları.
4. **Yönetici — teslim kapısı:** reviewer + auditor. `frontend-gates` tam koşusu bir kez. Tarayıcıda ekran görüntüsü, ajan başına ayrı port: geniş ve dar ekran, açık ve koyu tema; menüde Projeler (seçili / değil); Tüm projeler; proje sayfası; proje sohbeti; geçmiş paneli ve çekmece projesiz; kısıt 0 kurumda menü.

### Doğrulama

`frontend-gates`: `npm run gen:types` + `git diff --exit-code` (değişiklik beklenmez), `npx vite build`, `npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`, `npx vitest run`, `npm audit --omit=dev --audit-level=high`. Arka uç ve OpenAPI değişmez (`git diff --stat origin/main -- backend infra` boş). E2E koşulmaz.

### İzleme

| İstek | Madde |
|---|---|
| "projects'in geçmiş altında olması da kötü" | Kabul 5; adım 3 (panelden kaldırma, testler) |
| "başka yerde olması lazım" + "ana menüde ayrı "Projeler" girişi (önerim): uygundur" | Kabul 1, 2, 6; hazır çözüm (dosya rotası, yönlendirme, düzende süzgeç); K1; adım 2 |
| (maket A: ProjectView aynen, proje sohbeti geçmişte proje etiketiyle, kurumda kapalıysa giriş yok) | Kabul 2, 3, 5; adım 1 (ortak parça), 2, 3 |
| (SBN: projede aynı projede yeni sohbet, notlar "i"de) | Kabul 3, 4; K2; etki haritası › SBN sırası |
