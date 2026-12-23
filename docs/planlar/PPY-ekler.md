# PPY — ekler (harfiyen metin; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Sürüm 1 (2026-12-23). Taslak planner. K2 kararı önerildiği gibi çıkmazsa Ek 1 madde 6 değişir.

## Ek 0 — `docs/ANAYASA.md` §2, conversations satırı (tek anayasa değişikliği)

Değişen yalnızca tablo listesi: sona `project_prompts` ve `project_shares`. Sorumluluk cümlesi ve öteki bütün metin aynı.
Gerekçe: §2 "Yeni tablo, bir modüle atanmadan eklenmez".

Eski:

```markdown
| **conversations** (sohbet) | Portal konuşmaları, ekler, geri bildirim, soru içgörüleri, kullanıcının kişisel projeleri (kalıcı talimat ve proje sohbetleri; KPA, ADR-110) | `conversations` `conversation_messages` `conversation_summaries` `conversation_attachments` `message_feedback` `assistant_questions` `question_topics` `question_insights` `projects` | portal içinde |
```

Yeni:

```markdown
| **conversations** (sohbet) | Portal konuşmaları, ekler, geri bildirim, soru içgörüleri, kullanıcının kişisel projeleri (kalıcı talimat ve proje sohbetleri; KPA, ADR-110) | `conversations` `conversation_messages` `conversation_summaries` `conversation_attachments` `message_feedback` `assistant_questions` `question_topics` `question_insights` `projects` `project_prompts` `project_shares` | portal içinde |
```

## Ek 1 — `docs/adr/README.md`

Durum tablosunda ADR-110 satırı yok; ADR-109 satırının ardına eklenir:

```markdown
| 110 | Kişisel proje alanı: proje = kalıcı talimat + sohbetler (KPA A4, 2026-12-20) | geçerli | Ek 1 (PPY): paylaşım, hazır prompt'lar |
```

ADR-110 bölümünün sonuna eklenir (`<…>` yerleri uygulama commit'inde doldurulur):

```markdown
**Ek 1 — proje paylaşımı ve hazır prompt'lar (PPY, 2026-12-23; plan `docs/planlar/PPY.md` sürüm 1 @ <plan-sha>, kayıt
`docs/denetim/2026-12-23-ppy.md`; TL onayı: <tarih> — "<söz>").** Geri dönüş koşulundaki "proje paylaşımı TL kararıyla
istenirse" gerçekleşti. Madde 1'in "başkası göremez" cümlesi, bileşik sahiplik anahtarı ve Sonuç'taki "Paylaşım yok",
"Yeni izin yok" bu ekle değişir; öteki maddeler geçerlidir.
1. **Paylaşım.** Projenin tek sahibi vardır. Sahip projeyi kişiyle ya da grupla (alt gruplarıyla) görüntüleme veya
   düzenleme yetkisiyle paylaşır; tüm kuruma yalnızca görüntülemeyle ve `conversations.projects.share_org` izniyle açar.
   Paylaşımı değiştirmek ve projeyi silmek sahibindedir. Yetkisi olmayan herkes, kurum yöneticisi dahil, 404 alır.
2. **Özne kişi de olabilir.** ADR-092'nin "özne yalnızca grup" kuralı kurum kaynakları (asistan, koleksiyon, bağlantı,
   kurulum, ses) için aynen geçerlidir. Proje kurum kaynağı değil, kişinin kaydıdır: paylaşım satırı `project_shares`'tedir,
   `RESOURCES` defterine girmez, yöneticinin Kaynaklar ekranında adı görünmez. Grup silinince paylaşımları aynı işlemde
   `GroupReferences` ile temizlenir.
3. **Sohbetler kişiye özeldir.** Proje sohbetini yalnızca açan kişi görür. Erişim biterse, proje ya da sahibi silinirse
   başkalarının sohbetleri projesiz kalır (`ON DELETE SET NULL (project_id)`); sahibin proje sohbetleri projeyle silinir.
4. **Yetki her iletide yeniden okunur.** Erişimi kalmayan kişinin iletisine proje talimatı eklenmez.
5. **Talimat en çok 20.000 karakterdir** ve kayıtta bütünüyle denetlenir: Koruma Servisi uzun metni pencere pencere
   yargılar, bir pencere denetlenemezse kayıt reddedilir. Tavan `guard_check_max_chars` varsayılanına bağlıdır.
6. **Başkasının yazabildiği talimat.** Çağıran sahibi değilse ya da projede düzenleme yetkisi verilmiş biri varsa istem
   başlığı metnin paylaşılan projeden geldiğini söyler ve o koşuda kullanıcı belleği kapalıdır; talimat kişinin belleğine
   kalıcı not yazdıramaz. Kurum talimatının üstünlüğü ve yeri (madde 3) değişmez.
7. **Hazır prompt'lar** (`project_prompts`) kullanıcı iletisine gider, sistem istemine girmez; kayıtta değil, gönderilince
   geçitte denetlenir. Ekleme ve değiştirme düzenleme yetkisi, kullanma görüntüleme yetkisi ister.
8. **Kişi araması** yalnızca paylaşım içindir: e-posta ve grup yolu döner, hız sınırlıdır, sorgu loglanmaz.

Reddedilenler: ADR-092 dizi sütunları (kişi öznesinde yabancı anahtar ve silme temizliği vermez); `GET /users`'ı herkese
açmak (rol ve izin sızar); tüm kuruma düzenleme yetkisi; sohbetleri projeyle birlikte silmek (kişi kendi çalışmasını
habersiz kaybeder).

Bilinen boşluk: madde 4'teki "kayıttan sonra sıkılaşan koruma eski talimatı yeniden denetlemez" sınırının etkisi
paylaşılan projede başkalarına da uzanır.

Geri dönüş koşulu: paylaşılan talimatla ölçümde kurum kuralının aşıldığı ya da kanaryanın sızdığı tek örnek çıkarsa madde 6
yeniden açılır. Yeni paylaşım `project_shares_max = 0` ile, özelliğin tamamı `projects_per_user = 0` ile kapatılır.
```
