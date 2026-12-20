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

**Durum:** taslak (KPA-1). Plan `docs/planlar/KPA.md`. ADR-032 (konuşma geçmişi) ve ADR-037 (genel asistan)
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
   loglanmaz; engel `content_blocked`.
5. **Kısıt:** `projects_per_user` (0 = kurumda kapalı) ve `project_instructions_chars`, `infra/limits.toml` + panel.
6. **Saklama:** proje sohbetleri `conversation_retention_days`'e tabidir; proje kullanıcı silene kadar durur; proje
   silinince sohbetleri de silinir.
7. Dosyalar (KPA-2), Çıktılarım (KPA-3), ön ayar ve kişisel şablon (KPA-4) bu ADR'ye ek olarak gelir.

**Sonuç.** Yeni izin yok (`conversations.chat.use`). Paylaşım yok (ürün planı K9). RLS'e kullanıcı bağlamı
eklenmez; kullanıcı ayrımı uygulamada ve bileşik anahtarda.
```
