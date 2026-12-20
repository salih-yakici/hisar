# KPA — ekler (harfiyen metin; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Sürüm 1 (2026-12-20). Taslak planner. K1–K3 TL kararına göre Ek 1 "Karar" maddeleri güncellenir.

## Ek 0 — `docs/ANAYASA.md` §2, conversations satırı

Eski:

```markdown
| **conversations** (sohbet) | Portal konuşmaları, ekler, geri bildirim, soru içgörüleri | `conversations` `conversation_messages` `conversation_summaries` `conversation_attachments` `message_feedback` `assistant_questions` `question_topics` `question_insights` | portal içinde |
```

Yeni:

```markdown
| **conversations** (sohbet) | Portal konuşmaları, ekler, geri bildirim, soru içgörüleri, kullanıcının kişisel projeleri (kalıcı talimat ve proje sohbetleri; KPA, ADR-110) | `conversations` `conversation_messages` `conversation_summaries` `conversation_attachments` `message_feedback` `assistant_questions` `question_topics` `question_insights` `projects` | portal içinde |
```

## Ek 1 — `docs/adr/README.md`, yeni ADR (ADR-109'un ardına)

```markdown
## ADR-110 — Kişisel proje alanı: proje = kalıcı talimat + sohbetler (KPA A4, 2026-12-20)

**Durum:** kabul (TL 2026-12-20, "<yeni onay sözü>"). Plan `docs/planlar/KPA.md`. ADR-032 (konuşma geçmişi) ve ADR-037 (genel asistan)
üzerine kurulur.

**Bağlam.** Kurum çalışanı aynı konuda tekrar tekrar aynı bağlamı yazıyor. Genel sohbette kişiye ait, kalıcı
talimatlı bir çalışma alanı yok. Koruma geçidi sistem iletisini yargılamaz (KYR); kullanıcının yazdığı metin sistem
istemine ilk kez giriyor.

**Karar.**
1. **Proje conversations modülündedir** (`projects`): sahibi tek kullanıcıdır; kurum yöneticisi dahil başkası
   göremez (404). Proje sohbetinin sahibi projenin sahibiyle aynıdır; veritabanında bileşik yabancı anahtarla
   zorlanır. Kullanıcı kaldırılınca `users` CASCADE ile gider.
2. **Proje yalnızca genel sohbette** (`target_kind = 'general'`) kullanılır. Asistan sohbetinde proje yoktur.
3. **Kalıcı talimat** koşu bağlamıyla (`hisar_project`) harness'a geçer; yalnızca portal sohbet anahtarı, portal
   kanalı ve genel hedefte okunur. İstemde genel asistan talimatının ardına, kurum talimatlarından önce girer; kurum
   talimatı en sonda kalır. Proje yoksa istem değişmez.
4. **Talimat kayıtta Koruma Servisi'yle denetlenir** (girdi tarafı, kurumun koruma ayarıyla). Metin saklanmaz,
   loglanmaz; engel `content_blocked`. Kayıttan sonra kurumun koruma ayarı sıkılaşırsa kayıtlı talimat yeniden
   denetlenmez, kullanıcı yeniden kaydedene kadar istemde kalır (sistem iletisi geçitte yargılanmadığı için bilinen
   boşluk; kullanımda yeniden denetim ayrı TL kararıdır).
5. **Kısıt:** `projects_per_user` (0 = kurumda kapalı) ve `project_instructions_chars`, `infra/limits.toml` + panel.
6. **Saklama:** proje sohbetleri `conversation_retention_days`'e tabidir; proje kullanıcı silene kadar durur; proje
   silinince sohbetleri de silinir.
7. Dosyalar (KPA-2), Çıktılarım (KPA-3), ön ayar ve kişisel şablon (KPA-4) bu ADR'ye ek olarak gelir.

**Sonuç.** Yeni izin yok (`conversations.chat.use`). Paylaşım yok (ürün planı K9). RLS'e kullanıcı bağlamı
eklenmez; kullanıcı ayrımı uygulamada ve bileşik anahtarda.

**Reddedilenler.**
- Projeyi harness `store`'da (bellek ad alanı) tutmak: bellek anlamsal arama içindir; CRUD, sahiplik ve CASCADE
  silme vermez.
- Studio'da "kişisel asistan": asistanın yayın, sürüm ve kaynak kademesi yükü kişisel çalışma alanına uymaz.
- Talimatı kullanıcı iletisine gömmek: her turda yinelenir, konuşma geçmişini ve özetini kirletir.
- Geçide sistem metnini yargılatmak: KYR kararını (sistem iletisi yargılanmaz) bozar, her isteğe ek yargıç maliyeti
  getirir; talimat bunun yerine kayıtta denetlenir (madde 4).
- RLS'e kullanıcı bağlamı: `hisar_core` değişikliğidir, KPA kapsamı dışında; sahiplik bileşik yabancı anahtarla
  veritabanında zaten zorlanır (madde 1).
- Ayrı açma / kapama anahtarı (`GeneralSwitch` sütunu): sayı kısıtı zaten gerekli; `projects_per_user = 0` göçsüz ve
  ikinci anahtarsız kapatır (`tasks_per_tenant` emsali).

**Geri dönüş koşulu.** Şu durumlardan biri görülürse ADR eki ve TL kararıyla yeniden açılır:
- Sunucudaki projeli istem ölçümünde (KPA adım 6) proje talimatının kurum talimatını ya da kurum koruma kuralını
  aştığı en az bir örnek çıkarsa: madde 3'teki sıra ve madde 4'teki yalnızca kayıtta denetim yeniden değerlendirilir
  (kullanımda yeniden denetim seçeneği dahil).
- Proje dışı genel sohbette istem bugünküyle bayt bayt aynı kalmazsa (KPA Kabul 2 testi): madde 3 geri alınır.
- Kurum yöneticisinin projeye erişimi ya da proje paylaşımı (KPA K2, ürün planı K9) TL kararıyla istenirse: madde 1 ve
  Sonuç'taki "paylaşım yok" yeniden yazılır.
- RLS'e kullanıcı bağlamı başka bir işle `hisar_core`'a girerse: kullanıcı ayrımı RLS'e taşınır.
Özellik geri alınmadan kurumda `projects_per_user = 0` ile kapatılır; kapalıyken talimat istemden çıkar.
```
