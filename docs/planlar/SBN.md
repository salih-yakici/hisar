# SBN — Sohbet yazma kutusu sadeleşir: saklama notları "i" düğmesinde, "Yeni sohbet" başlıkta

**Durum: sürüm 2 (2026-12-22), adım 6 eklendi; TL isteği (2026-12-22, aynen): ""Genel asistan yazma, özetleme, çeviri ve genel sorularda yardım eder; kurum genel sohbete belge bağladıysa erişebildiklerinde de arar. Bir konuya özel sorular için ilgili asistanı seç."" ya bunu kaldırmış mıydık genel asistanda ? bunu da kaldır. sadece texxt"; plan sürüm 2 TL onaylı 2026-12-22 ("Uygundur"). Sürüm 1: maket TL onaylı ("uygundur öneriler yapalım": Konu 1 Seçenek A, Konu 2 öneri); plan TL onayı 2026-12-22 "security reddetmesin. hepsi i'nin içinde olsun" — K1 yedeği yok; bütün notlar (sesli görüşme notu dahil) "i"de.**

## Sayfa 1 — TL için

- **TL isteği (2026-12-22, aynen):** (1) "sohbet ekranında yazan aşağıdaki metni kaldır sadeliği bozuyor ya da küçük bir i butonunda göster "Sesli görüşmenin yazısı denetim için 30 gün saklanır; kurumunda görüşme kayıtlarını görme yetkisi olanlar okuyabilir. Eklediğin dosyanın metni bu sohbetle saklanır; dosyanın kendisi bu asistanın kod çalıştırması için 24 saat saklanır, sonra silinir. Eklediğin resim bu sohbetle saklanır, sohbet silinince silinir."" (2) "Son olarak gönder yanında bulunan yeni sohbet butonu da kötü, onu geçmiş yanına mı taşısan daha iyi olmaz mı ?" (3) Maket: "uygundur öneriler yapalım". (4) Sürüm 2 isteği Durum satırında aynen.
- **Kabul 1:** yazma kutusunun altındaki not paragrafı kalkar; yerine "i" simgeli **Verilerin nasıl saklanır** düğmesi. Basınca küçük pencerede o sohbette geçerli notlar madde madde (soru konuları, sesli görüşme, dosya, resim). Esc ya da dışarı tıklama kapatır; Esc'te odak düğmeye döner. Not yoksa düğme yok. Portal sohbeti, Dene ve koleksiyon sohbeti aynı.
- **Kabul 2:** pencere açıkken Esc yalnız pencereyi kapatır; süren cevabı durdurmaz.
- **Kabul 3:** yazma kutusundaki "Yeni sohbet" kalkar (üç yüzeyde). Sohbet ekranında, geniş ekranda geçmiş paneli kapalıyken başlıkta "Geçmiş"in yanında **+ Yeni sohbet**; açık sohbet yoksa pasif. Projedeki sohbette bugünkü gibi aynı projede yeni sohbet açar.
- **Kabul 4 (sürüm 2):** Sohbet ekranında genel asistanın boş sohbetinde tanıtım cümlesi görünmez; iki biçimi de kalkar (belge açık: "… erişebildiklerinde de arar …", kapalı: "… Kurumunun dokümanlarına erişmez …"). "Yalnız metin" olduğu için karşılama başlığı, örnek sorular ve seçicideki genel asistan ipucu ("Yazı, özet, çeviri; …") aynen kalır. Asistan, koleksiyon ve Dene tanıtımları da değişmez.
- **Değişmeyenler:** dar ekran (başlıkta "+", çekmecede "Yeni sohbet"), açık geçmiş panelindeki "Yeni sohbet", Dene / koleksiyondaki "Yeni sohbet" + "Geçmiş" çubuğu, notların metni, gömülü pencere.
- **Riskli alanlar:** güvenlik ve aydınlatma, **security** veto alanı. Sesli görüşme notu GSA'da security şartıydı: "Görüşme başlamadan önce kullanıcıya görüşmenin yazısının saklandığı ve `voice.calls.view` izni olanların görebildiği açıkça söylenir" (şart 10). Soru konuları notu da KVKK aydınlatmasıdır. Not artık bir tık arkada. Tasarım kapısında security bakar. Sürüm 2: belge erişim bilgisi ekrandan kalkmaz, seçicinin açılan listesindeki genel asistan ipucuna kalır (iki durum için de aynı bilgi, bir tık arkada; ölçüldü). Kiracı, veri, göç, dış API, kalite: yok.
- **Kapsam dışı:** not metinlerini değiştirmek · dar ekran başlığı · Dene / koleksiyon çubuğu · genel sohbette soru konuları notu (bugün yok; genel sohbetin sorusu zaten toplanmıyor).
- **K1 — TL kararı (2026-12-22, aynen): "security reddetmesin. hepsi i'nin içinde olsun".** Yedek yol yok: sesli görüşme notu da "i" açılır penceresinde. Bu, GSA security şart 10'un ("Görüşme başlamadan önce kullanıcıya görüşmenin yazısının saklandığı … açıkça söylenir") yorumunu değiştirir: not görüşme başlamadan önce tek tıkla erişilebilir ve "i" düğmesi yazma kutusunun altında her zaman görünür. Security tasarım kapısında bu yorumu değerlendirir; veto ederse karar TL'ye geri gelir (TL risk kabulü yazılı).
- **Adım → sahip:** 1–3 frontend-engineer (bölme, "i" düğmesi, Yeni sohbet) · 4 test-engineer (bir e2e satırı) · 5 yönetici (teslim kapısı: reviewer + auditor + security) · sürüm 2: 6 frontend-engineer (tanıtım cümlesi), 6b test-engineer (bir e2e satırı), 7 yönetici (adım 6 için ek teslim kapısı) · TL (onay, push).
- **Risk:** düşük. Yalnız ön yüz, yeni bağımlılık yok. Asıl risk aydınlatmanın görünürlüğü (security kararı, K1).

## Teknik ek

### Bugün (ölçüldü, claude/sbn = main ec98332e)

- **Not satırı:** `frontend/src/components/shared/chat/chat-composer.tsx:162` `notice` tek `<p>` (`notice?: string`, :61). `ChatConversation` (`chat-conversation.tsx:81`, :353) aynen geçirir. Kaynaklar:
  - Sohbet ekranı: `features/conversations/components/target-chat.tsx:106-120` kurumdan gelen notu, dosya notunu (ham yükleme açıksa "24 saat", değilse "dosyanın kendisi saklanmaz") ve resim notunu `.join(" ")` ile tek cümle yapar. `chat-home.tsx:243` genel hedefte yalnız sesli görüşme notunu verir (`generalVoiceNotice`, :204-210, yorum "security şart 10"). Asistan hedefinde soru konuları notu (`routes/_app/chat.tsx:103`, `QUESTION_NOTICE`, `features/tenant/question-notice.ts`).
  - Dene: `features/assistants/components/assistant-mode.tsx:353` (`trying` değilse `QUESTION_NOTICE`, `routes/_app/playground.tsx:75`). Koleksiyon: `features/collections/components/chat-panel.tsx:89` (`routes/_app/collections/$collectionId.tsx:23`).
  - Genel hedefte soru notunun olmaması doğru: `backend/modules/conversations/services/conversations.py:271` genel sohbetin sorusunu toplamaz.
- **Aydınlatma kaynakları:** şart 10 `docs/denetim/2026-12-20-gsa.md:37`. Kapanışı (:677): "`generalVoiceNotice` yazma alanının not satırında". docs/10:598-599 "düğmeye basmadan önce de görünür (yazma alanının altındaki not satırı)". Soru konuları: ADR-033 madde 2 (`docs/adr/README.md:1578` "portal sohbetinde çalışana not"); `features/tenant/components/question-insights-toggle.tsx:32` "Çalışanlar sohbet ekranında bu konuda bilgilendirilir". Görüşme başlayınca görüşme ekranı notu ayrıca gösterir (`chat-home.tsx:189-199` `voice.note`; değişmez).
- **Yeni sohbet:**
  - Yazma kutusu: `chat-composer.tsx:149-160` (`onNewChat`, :39, :59-60; dar ekranda gizli). `chat-conversation.tsx:352` tur varken verir; `onNewChat` yoksa `chat.reset()` yedeği (:78-79). Üç üretim çağıranı da `onNewChat` verir (`target-chat.tsx:105` `onNew`, `assistant-mode.tsx:352`, `chat-panel.tsx:87`). Yedeği yalnız `chat-conversation.test.tsx:51-56` kullanır.
  - Sohbet ekranı başlığı: `chat-home.tsx:314-356`. "Geçmiş" düğmesi panel kapalıyken, geniş ekranda (:314-326); dar ekranda "+" (:347-355, `startNew`). Panel: `chat-sidebar.tsx:23-25`. Projede `onNew` proje sayfasına gider (:238).
  - Dene / koleksiyon: `components/shared/chat/conversation-bar.tsx:54-56` kendi "Yeni sohbet" düğmesine sahip.
- **Dosya boyu:** `chat-home.tsx` 396 satır (sınır 400). Başlık düğmesi sığmaz, önce bölme gerekir (adım 1). `chat-conversation.tsx` 386 satır; bu iş satır siler.
- **Esc:** `chat-conversation.tsx:166-173` koşu sürerken `window` keydown'da Esc → `stop()`. Radix kapatma katmanı (`@radix-ui/react-popover` 1.1.23 `dist/index.mjs:213-237`, `DismissableLayer`) olayı yaymayı kesmez. Önlem alınmazsa açık pencerede Esc cevabı da durdurur (Kabul 2).
- **Popover:** `components/ui/popover.tsx` yok. `radix-ui` 1.6.7 `Popover`'ı dışa aktarır (`node_modules/radix-ui/dist/index.d.ts:37-38`); `@radix-ui/react-popover` 1.1.23 zaten `package-lock.json`'da (:2274), kilit değişmez. Davranış (`dist/index.mjs:176-179`, kipsiz): kapanınca odak tetikleyiciye döner, dışarı tıklamada dönmez.
- **Testler:**
  - Not: `routes/_app/-chat/chat-page.test.tsx:144-174` (not tıklamadan önce görünür; görüşme kapalıyken not yok), `chat-images.test.tsx:85`.
  - Yeni sohbet: `components/shared/chat/chat-conversation.test.tsx:37-56` (iki test), `routes/_app/-chat/chat-layout.test.tsx:130-187` (panel, çekmece).
  - E2E: `e2e/sandbox.spec.ts:48` notun görünürlüğünü sınar. `e2e/chat.spec.ts:35-50` paneldeki ve dar ekrandaki "Yeni sohbet"i kullanır; değişmez.

### Bugün — sürüm 2 (ölçüldü, claude/sbn HEAD 91a81de3; adım 1–4 kodda, teslim kapısında)

- Metin: `frontend/src/features/conversations/intro.ts` `introOf`, genel dal :12-20, `generalDocuments`'a göre iki `t()`. Tek üretim çağıranı `features/conversations/components/chat-home.tsx:240`: `slots ? "" : introOf(t, target, assistants, general?.documents ?? false)`. Projede zaten boş.
- Boş tanıtım çizilmez: Sohbet ekranı `welcome` verir. `framed` ve `centered` (`components/shared/chat/chat-conversation.tsx:222-223`) → :247-251 `(welcome || intro)` ve `{intro && <p …>}`. Boş dize paragraf üretmez. Boş tanıtımı çizen `turns.length === 0` dalı (:253-257) yalnız `welcome`'suz yüzeylerdedir (Dene, koleksiyon). Bu yüzeyler `introOf` kullanmaz.
- `general?.documents`'ın öteki tüketicisi seçici ipucu `chat-home.tsx:263` → `target-picker.tsx:42-44`. İki metni var: "Yazı, özet, çeviri; kurum belge bağladıysa erişebildiklerinde de arar" / "…; kurum belgelerine bağlı değil". İpucu yalnız açılan listede çizilir (`target-combobox.tsx:142`); tetikleyici yalnız adı gösterir. Belge bilgisi bu yüzden kullanıcıda kalır, seçici açılınca görünür. `general?.documents` kullanılmaya devam eder.
- Çeviriler: `locales/en/chat.json:7` (kapalı biçim) ve :119 (açık biçim). `src/i18n-keys.test.ts:50` "kullanılmayan çeviri yok": iki satır silinmezse test kırmızı. İpucu anahtarı :123 kalır.
- Testler: `routes/_app/-chat/chat-page.test.tsx:100-125`, iki test. Biri belge açık, biri kapalı; her biri giriş cümlesini ve seçici ipucunu bekler. E2E: `e2e/chat.spec.ts:18` `getByText(/Genel asistan yazma, özetleme/)` görünür bekler. Bu sorgu başka spec'te yok (`git grep -n "Genel asistan yazma" -- frontend/e2e`).
- Belge: `docs/10-portal-tasarim.md:501` "boş sohbette ortada karşılama (…), hedefin giriş cümlesi, …". :504-506 seçici ipucu (değişmez). Kayıtlar (`docs/denetim/2026-12-18-gy.md:1068, :1092`) tarihçedir.

### Hazır çözüm notu (§6)

| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| "i" penceresi | shadcn `Tooltip` (var) / shadcn `Popover` (`npx shadcn add popover`) / kendi açılır kutu | Popover. Tooltip'te dokunmatik yok, üzerine gelince açılır, uzun metin sığmaz. Popover tıklama, Esc, dışarı tıklama ve odak dönüşünü kendisi yönetir (yukarıda kaynak). Kendi kutumuz yığını yeniden yazar. `radix-ui` kurulu, yeni bağımlılık yok. `components/ui/popover.tsx` CLI çıktısıdır, elle düzenlenmez; `cn` içe aktarımı mevcut `components/ui` dosyalarıyla aynı (emsal `radio-group.tsx`, RM adım 7). |
| Notların listesi | `.join(" ")` / dize listesi | Liste: madde madde gösterim için. `ChatConversation` / `ChatComposer` notu dize listesi alır, birleştirme `TargetChat`'te kalır. |
| Başlıktaki Yeni sohbet | yeni bileşen / mevcut `Button` + `PlusIcon` (dar ekran "+" ve panel deseni) | Mevcut desen; `startNew` / proje `onNew` aynı işlev, ikinci kopya yok. |
| Genel tanıtımın kalkması (sürüm 2) | yeni gizleme seçeneği / `introOf` genel dalı boş döner / çağıran genelde boş geçer | Mevcut mekanizma: boş tanıtım zaten çizilmez (`chat-conversation.tsx:250`). Hangi ucun boş vereceğine uygulamada karar verilir; en az kod ve ölü parametre bırakmayan uç. Yeni seçenek yok. |
| Esc çakışması | koşu dinleyicisini kaldırmak / pencerenin kendi `onEscapeKeyDown` olayı | Radix'in olay kancası. Kural uygulamada seçilir, Kabul 2 testiyle sabitlenir. Esc ile durdurma pencere kapalıyken bugünkü gibi. |

Yama şüphesi (§1.1): yok. Bileşen kendi mekanizmasıyla kullanılır; özel durum dalı yok.

### Modül ve sözleşme

Yalnız ön yüz, `components/shared/chat` ve `features/conversations`. Arka uç, üretilen şema, i18n dışı sözleşme değişmez. Bileşen sözleşmesi:
- `ChatConversation.notice` ve `ChatComposer.notice`: dize → dize listesi (boş liste ya da yok = düğme yok).
- `ChatConversation.onNewChat` ve `ChatComposer.onNewChat` kalkar. `chat.reset()` yedeği de kalkar; üretim çağıranı yok.
- `TargetChat.onNew` kalkar; Yeni sohbet işlevi `ChatHome` başlığında.
- Dış prop'lar (`ChatHome.notice`, `ChatPanel.notice`, `AssistantMode.chatNotice`) dize kalır.
- Yeni çeviri anahtarı: "Verilerin nasıl saklanır" (`locales/en/chat.json`).

### Etki haritası (§10, ADR-102 madde 4)

Hepsi frontend-engineer'ın, e2e satırı hariç:
- `notice` tipi: `chat-composer.tsx`, `chat-conversation.tsx`, `target-chat.tsx`, `assistant-mode.tsx`, `chat-panel.tsx` (adım 2).
- `onNewChat` kaldırma: `chat-composer.tsx`, `chat-conversation.tsx`, `target-chat.tsx`, `assistant-mode.tsx`, `chat-panel.tsx`, `chat-home.tsx`; test `chat-conversation.test.tsx` (adım 3). Öteki `ChatConversation` testleri (`chat-conversation-refusal`, `chat-images`, `dictation`, `message-length`, `use-chat-run`) hedefli koşuya girer.
- Belgeler: `docs/10-portal-tasarim.md:511-514` (Yeni sohbet yeri), :598-599 ("not satırı" → "i" düğmesi). docs/10:1036 görüşme ekranı notudur, değişmez. GSA kaydı tarihçedir.
- E2E: `e2e/sandbox.spec.ts:48` → test-engineer (adım 4).
- Sürüm 2 (adım 6): `introOf` tek çağıranı `chat-home.tsx:240`. `generalDocuments` parametresi ölürse kalkar; `general?.documents` seçicide kalır (:263). Çeviri `locales/en/chat.json:7, :119`, `i18n-keys.test.ts`. Test `chat-page.test.tsx:100-125`. Belge `docs/10-portal-tasarim.md:501`. Bunlar frontend-engineer'ın. `e2e/chat.spec.ts:18` test-engineer'ın (adım 6b). Uygulamada HEAD'de yeniden `git grep -n "introOf\|Genel asistan yazma\|Kurumunun dokümanlarına erişmez"`.
- Eval: yok.

### Adımlar

1. **frontend-engineer — bölme (davranışsız, §4.2.12):** `chat-home.tsx` başlık satırı (:314-356) aynı dizinde ayrı bileşen dosyasına taşınır. Test: `npx vitest run src/routes/_app/-chat` (değişmeden yeşil), `npx tsc -b --noEmit`, lint.
2. **frontend-engineer — "i" düğmesi:** `npx shadcn add popover` → `components/ui/popover.tsx`. Not listesi düğmesi `components/shared/chat` altında; `notice` dize listesi; `TargetChat` birleştirmesi listeye; çeviri; docs/10:598-599. Testler (§9, bileşen / rota):
   - `chat-page.test.tsx` şart 10 testi: tıklamadan önce düğme görünür ve görüşme düğmesine basmadan pencerede not okunur. "Görüşme kapalıyken not yok" kalır.
   - `chat-images.test.tsx:85`: not pencerede.
   - Yeni: not yoksa düğme yok; birden çok not ayrı madde; Esc kapatır ve odak döner; koşu sürerken açık pencerede Esc koşuyu durdurmaz, kapalıyken durdurur (Kabul 2).
3. **frontend-engineer — Yeni sohbet:** yazma kutusundan ve `ChatConversation`'dan kalkar; `ChatHome` başlığında (adım 1 dosyası) geniş ekran düğmesi; docs/10:511-514.
   - `chat-conversation.test.tsx:37-56` iki test taşınır, silinmez. Kaynak atıfı kısmı yerinde kalır. "Yeni sohbet çağırana devredilir" `chat-layout.test.tsx`'e gelir: başlık düğmesi açık sohbetten boş sohbete götürür, projede aynı projeye. "Geçmiş yoksa ekranı temizler" yedeği kalktığı için yerine yazma kutusunda "Yeni sohbet" olmadığı sınanır; Dene / koleksiyonda çubuktaki düğme kalır.
   - `chat-layout.test.tsx` yeni: panel kapalıyken başlıkta "Geçmiş" yanında, boş sohbette pasif, panel açıkken başlıkta yok (panelde var).
   - jsdom CSS uygulamaz; aynı adlı dar ekran "+" ile karışmasın, sorgu kapsamlı.
4. **test-engineer — e2e:** `e2e/sandbox.spec.ts:48` notu okumadan önce "Verilerin nasıl saklanır"ı açar. Danışılan frontend-engineer. E2E koşulmaz (TL istemedikçe); tsc ve prettier `e2e` dahil.
5. **Yönetici — teslim kapısı:** reviewer + auditor + **security** (şart 10 ve ADR-033 aydınlatma). Tam koşu bir kez (`frontend-gates`). Tarayıcıda ekran görüntüsü: geniş / dar ekran, açık / kapalı panel, açık pencere, koyu tema. Ayrı port, ajan başına.
6. **frontend-engineer — genel tanıtım cümlesi (sürüm 2, Kabul 4):** genel hedefte boş tanıtım. `intro.ts` genel dalı boş döner ya da `chat-home.tsx:240` genelde boş geçer, az kodlu uç. Ölü kalan `generalDocuments` parametresi ve iki çeviri (`locales/en/chat.json:7, :119`) silinir. `docs/10-portal-tasarim.md:501` "hedefin giriş cümlesi" → genel asistanda giriş cümlesi yok. Testler (rota):
   - `chat-page.test.tsx:100-125` iki test yeni kabule çevrilir: belge açıkken de kapalıyken de tanıtım cümlesi yok. Seçici ipucu beklentileri aynen kalır (iki durumun metni ve öteki metnin yokluğu). Bu zayıflama değil, kabul değişikliğidir (Kabul 4).
   - Asistan hedefinde tanıtım (açıklama ya da yedek cümle) bugünkü gibi görünür (var olan beklenti, yoksa eklenir).
   - Hedefli: `npx vitest run src/routes/_app/-chat src/features/conversations src/i18n-keys.test.ts`, `npx tsc -b --noEmit`, lint.
6b. **test-engineer — e2e:** `e2e/chat.spec.ts:18` tanıtım cümlesi beklentisi kalkar; yerine yokluğu ya da seçicinin "Genel asistan" içeriği (satır 17 zaten var) sınanır. Danışılan frontend-engineer. Koşulmaz; tsc ve prettier `e2e` dahil.
7. **Yönetici — adım 6 / 6b teslim kapısı:** reviewer + auditor ek bakış (adım 6, 6b diff'i). Security gerekmez: aydınlatma değil, tanıtım metni. Kapı komutları ve tam koşu (`frontend-gates`) yeniden, sonuç aynı kayda. Genel sohbetin boş hâlinin ekran görüntüsü (belge açık / kapalı).

### Doğrulama

`frontend-gates` kapıları: `npx tsc -b --noEmit`, `npm run lint`, `npx prettier --check src e2e`, `npx vitest run`, `src/i18n-keys.test.ts`. Adım başı hedefli: `npx vitest run src/components/shared/chat src/routes/_app/-chat src/features/conversations src/features/assistants src/features/collections`. Arka uç ve OpenAPI değişmez.

### İzleme

| İstek | Madde |
|---|---|
| "metni kaldır … ya da küçük bir i butonunda göster" | Kabul 1, 2; hazır çözüm (Popover); adım 2 |
| (metnin aydınlatma ve şart 10 niteliği) | Riskli alan; K1 yedek; adım 5 security |
| "yeni sohbet butonu … geçmiş yanına" | Kabul 3; adım 1, 3 |
| "… ya bunu kaldırmış mıydık genel asistanda ? bunu da kaldır" | Kabul 4; Bugün sürüm 2; adım 6, 6b, 7 |
| "sadece texxt" | Kabul 4: seçici ipucu, karşılama, örnekler, öteki tanıtımlar değişmez |
| "uygundur öneriler yapalım" (maket: dar ekran, panel, Dene / koleksiyon değişmez) | Değişmeyenler; adım 3 testleri |
