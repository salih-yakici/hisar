# SSD — Sohbet, sayfa değiştirip dönünce kaldığı yerden sürer

**Durum: sürüm 1, TL onayladı (2026-12-28, "uygundur"); tasarım kapısı bekliyor.**

## Sayfa 1 — TL için

**İstek (aynen, 2026-12-28):** "genel asistanla konuşup sayfa değiştrip dönünce son konuşmayı direkt geçmişe atıyor, yeni sohbet ekranı geliyor, böyle olmaması lazım"

**Neden:** açık sohbet yalnız sayfa adresinde yazıyor; menüdeki Sohbet bağlantısı bu bilgiyi taşımıyor. Bakarken aynı yerde iki hata daha çıktı, ikisini de testle gördüm: ilk cevap yazılırken ayrılıp dönersen cevap geliyor ama sonraki mesajın **ayrı bir sohbet** açıyor; sen başka sayfadayken cevap hata alırsa dönünce **sorun da hata da kayboluyor**.

**Kabul**
1. Sohbet'ten başka sayfaya gidip menüden dönünce aynı sohbet açılır; genel asistanda da öteki asistanlarda da.
2. "Yeni sohbet"e basıp ya da başka asistan seçip ayrılırsan dönünce o boş sohbet gelir, eskisi geri gelmez.
3. İlk cevap gelmeden ayrılıp dönünce soru ve yazılan cevap görünür; cevap bitince sonraki mesaj aynı sohbete eklenir.
4. Sen yokken cevap hata aldıysa dönünce sorun, hata ve (bugünkü kurala göre uygunsa) "Tekrar dene" görünür.
5. Hatırlanan sohbet silinmişse hata değil boş sohbet açılır.
6. Belirli bir asistana ya da sohbete giden bağlantı aynen çalışır. Sekme kapanınca ve çıkışta hatırlanan silinir; aynı sekmede başka kullanıcı göremez.

**Bilmen gereken değişiklik:** Sohbet ekranındayken menüde yeniden "Sohbet"e basmak artık boş sohbet açmaz, açık olanda kalır. Yeni sohbet için düğmesi var.
**Riskli alan:** yok (yalnız ekran; sunucu, yetki, veri ve dış API değişmez). **Maket:** gerekmez, yeni görsel öğe yok.
**Kapsam dışı:** Projeler. Menüdeki Projeler listeyi açmaya devam eder; proje sohbetin projenin sayfasında listelenir. 3. ve 4. madde proje sohbeti, koleksiyon sohbeti ve Playground'da da düzelir (ortak kod).
**Soru:** yok.
**Adımlar:** 1 ortak yardımcıya taşıma → 2 süren cevap düzeltmesi → 3 hatırlama ve belge (üçü frontend-engineer) → 4 tek satır E2E adresi (test-engineer).

## Teknik ek

### Bugün (ölçüldü, `origin/main` 93961781)
Geçici kopyada gerçek rota ağacıyla (`renderRoute`) denendi; tarayıcıda denenmedi.

| Senaryo | Sonuç |
|---|---|
| `/chat?assistant=general&conversation=X` → `/settings` → `/chat` | adres `{}`, karşılama ekranı |
| Yeni sohbette ilk ileti → ayrıl → koşu sürerken dön → cevap biter | cevap görünür, adres boş kalır; ikinci ileti `conversation_id` taşımaz, yeni konuşma açar |
| Yeni sohbette ilk ileti → ayrıl → istek hata alır → dön | soru yok, uyarı yok |

- **Adres:** `routes/_app/chat.tsx` `ChatPage`; parametresiz gelenler: menü (`app/navigation.ts`), Panel hızlı işlemi (`quick-actions.tsx`), "Sohbete git" (`assistant-mode.tsx`, `assistants-list.tsx`, `playground.tsx`) ve üyenin giriş yönlendirmesi (`routes/_app/index.tsx`). Çözüm rotada olduğu için bu dosyalara dokunulmaz.
- **Çözülmüş hâli var:** Playground aynı işi `features/assistants/playground-memory.ts` ile yapıyor (sekme belleği, rota `beforeLoad`'ında yönlendirme, `loadSessionOwner`).
- **İkinci hata:** `use-chat-run.ts` `RunStore.run`, konuşma kimliğini yalnız bitişte hiç ekran bağlı değilse saklıyor (`mounted === 0`). Ekran dönmüşse kimlik, gitmiş ekranın `useConversationChat.send` kapanışında kalıyor.
- **Üçüncü hata:** `ChatRuns.resolve` boştaki depoyu `reset` ile sunucunun turlarına çeviriyor; `reset` hatayı yalnız girdi engelinde (`dropped`) koruyor. Sunucu cevapsız soruyu kaydetmez (`ConversationService.stream`, `_save` yalnız cevapta), yani soru başka yerde de yok.
- **Sesli görüşme:** sohbete yazılmaz ve kimlik üretmez; ayrılınca görüşme görünümü kapanır. Dönünce görüşmeden önce açık olan sohbet gelir. Değişiklik yok.
- **Koleksiyon sohbeti ve Playground:** açık konuşmayı zaten hatırlıyor. **Proje:** `/projects` hatırlamıyor, kapsam dışı.

### Hazır çözüm notu
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Son sohbet konumunu hatırlamak | `playground-memory.ts`; `useSessionState`; menü bağlantısına parametre eklemek | Playground'un yardımcısı `lib`'e taşınır, depolama anahtarı parametre olur (özellikler birbirini import edemez; ikinci kopya yok). `useSessionState` çizimden sonra çalışır, boş ekran bir an görünürdü. Menüye parametre yalnız menüyü çözer |
| Yönlendirme | TanStack Router `beforeLoad` + `redirect({ replace: true })` | Bugünkü desen; geri tuşu parametresiz adrese takılmaz |
| Süren koşu | `ChatRunProvider` | Var olan depo düzeltilir; yeni durum kütüphanesi yok |

### Kararlar
| Konu | Karar |
|---|---|
| Ne zaman dönülür | Yalnız adreste `assistant`, `conversation`, `project` ve `view` yokken. Eski proje yönlendirmeleri önce çalışır |
| Ne hatırlanır | Ekranda açık olan `{assistant, conversation?}`; her adres değişiminde yazılır. "Yeni sohbet", asistan seçme ve açık sohbeti ya da hepsini silme adresi zaten konuşmasız yazar, hatırlanan da öyle olur |
| Kapalı ya da silinmiş asistan | Adresteki asistan tanınmıyorsa hatırlanan silinir; ekran bugünkü gibi varsayılana düşer |
| Bulunamayan konuşma | Sunucu 404 `not_found` derse ve konuşma hatırlamayla açıldıysa adres konuşmasız hâliyle değiştirilir, hatırlanan güncellenir. Bağlantıyla gelen bugünkü hatayı görür. Ağ ve sunucu hatası (404 dışı) bugünkü gibi hata ve "Tekrar dene"; hatırlanan silinmez |
| Rota beklemesi | Konuşmanın varlığı `beforeLoad`'da sorulmaz: yavaş ağda menü tıklaması beklerdi |
| Geri tuşu | Parametresiz adreste ilk konuşma açılınca adres yeni kayıt eklemez, yerine yazılır; yoksa Geri aynı sohbete döndürürdü. Öteki geçişler bugünkü gibi |
| Süren ilk cevap | Koşuyu başlatan ekran gitmişse, bitişte konuşma kimliği o an bağlı ekrana verilir; hiç ekran yoksa bugünkü gibi dönünce. Başlatan ekran duruyorsa ikinci bildirim yok |
| Yokken hata | Kimse bakmazken hata alan koşunun turları ve hatası, dönünce bir kez korunur. "Tekrar dene" kuralı (`retryable`) aynı: yazmadan sonra ve girdi engelinde yok. Kullanıcının durdurduğu koşu bugünkü gibi |
| Sahiplik ve ömür | `lib/session-state` kuralı aynen: kurum + e-posta öneki, çıkışta silme, sekme ömrü. Saklanan yalnız kimlikler, içerik yok |

### Etki haritası
| Tüketici | Etki | Adım |
|---|---|---|
| `playground-memory.ts` ve testi, `routes/_app/playground.tsx` | Taşıma ve ad; davranış aynı | 1 |
| `use-chat-run.ts` kullanan `chat-conversation.tsx` → `target-chat.tsx` (Sohbet, proje), `chat-panel.tsx` (koleksiyon), `assistant-mode.tsx` (Playground; `keepTurns` denemesi değişmez) | `onConversation` artık dönülmüş ekranda da çağrılır; üçü de bugün aynı geri çağırmayı veriyor, imza değişmez | 2 |
| `chat-conversation.test.tsx`, `use-chat-run.test.tsx` | Yeni durumlar eklenir | 2 |
| `chat.tsx`, `target-chat.tsx` / `chat-surface.tsx` / `chat-home.tsx` (bulunamadı bildirimi), `lib/storage.ts` (yeni anahtar) | Hatırlama | 3 |
| `chat-history.test.tsx` ("`/chat` yönlenmez"), `chat-layout.test.tsx` | İkisi de belleği her testten önce temizliyor; beklentiler aynı kalır, koşar | 3 |
| `docs/10-portal-tasarim.md` › Ekran durumu, Sohbet | Hatırlama, silinmiş sohbet, yokken biten ya da hata alan cevap | 2, 3 |
| `frontend/e2e/guardrails.spec.ts` (`ask` iki kez `/chat` açıyor) | İkinci soru önceki sohbete eklenirdi; adres `/chat?assistant=general` olur | 4 |
| Şema, uç, göç, kısıt, çeviri | Yok | — |

### Adımlar
| # | Sahip | İş | Test (vitest) |
|---|---|---|---|
| 1 | frontend-engineer | Playground yardımcısını `src/lib`'e taşı, anahtar parametre; davranış yok | taşınan test, `architecture`, `code-standard` |
| 2 | frontend-engineer | Süren ilk cevap ve yokken hata | dönünce biten koşu kimliği bir kez verir; başlatan ekran duruyorsa fazladan bildirim yok; yokken hata turu ve hatayı korur, ikinci dönüşte tekrar etmez; yazmadan sonraki hatada "Tekrar dene" yok; ikinci ileti `conversation_id` taşır (rota testi) |
| 3 | frontend-engineer | Hatırlama, bulunamayan konuşma, geri tuşu, docs/10 | rota testleri: Kabul 1 (genel ve asistan), 2, 5, 6; tekil silme ve hepsini silme; parametreli bağlantı; eski proje adresi; geri tuşu; 404 ile 500 ayrımı; başka kullanıcı |
| 4 | test-engineer | `guardrails.spec.ts` adresi | E2E koşulmaz (yalnız TL isterse); lint ve tip |

Adım 4, adım 3'ten önce ya da onunla birlikte girer. Sonda `frontend-gates` tam koşusu ve teslim kapısı.

**Tarayıcıda doğrulama (geniş ve dar ekran):** Kabul 1–5 sırayla; menüye fareyle gelince (ön yükleme) ve basınca boş ekran görünüp kaybolmuyor; Geri tuşu; Playground eskisi gibi.

### Bulgu (bu planda yapılmaz)
- Playground'da hatırlanan konuşma silinmişse hata ekranı geliyor (`assistant-mode.tsx`); yönetici aracı, "Yeni sohbet" ile çıkılıyor. İstenirse ayrı küçük iş.

### İzleme
| İstek | Madde |
|---|---|
| "sayfa değiştrip dönünce son konuşmayı direkt geçmişe atıyor" | Kabul 1, adım 3 |
| "yeni sohbet ekranı geliyor, böyle olmaması lazım" | Kabul 1, 3, 4; adım 2, 3 |
