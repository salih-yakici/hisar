# PPY — ekler (harfiyen metin; yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle)

Sürüm 2 (2026-12-23). Taslak planner.

## Ek 0 — `docs/ANAYASA.md` (iki yer: §2 ve §7.18)

### §2, conversations satırı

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

### §7 madde 18

Gerekçe: madde kaynak bağını "grup dizileri", kapsamı "modül izni bütün kaynakları kapsar", değiştirmeyi "yalnızca modül
izniyle" diye tanımlar; kişisel projede üçü de farklıdır. ADR eki anayasa kuralını daraltamaz (§14).

Eski:

```markdown
    verir, hiçbir zaman eksiltmez; erişimi değiştirmek yalnızca modül izniyle). Kurumlar realm düzeyinde ayrılır (kurum başına realm). Uç düzeyi kapı: her kurum ucu erişim
```

Yeni:

```markdown
    verir, hiçbir zaman eksiltmez; erişimi değiştirmek yalnızca modül izniyle). **Kişisel kayıt (ADR-110 Ek 1):**
    kişisel proje kurum kaynağı değildir; erişimini yalnızca sahibi, kişiye ya da gruba verir; hiçbir modül izni
    (yönetici dahil) onu kapsamaz; tüm kuruma açmak ayrı izin ister. Kurum kaynaklarının kuralı aynen geçerlidir.
    Kurumlar realm düzeyinde ayrılır (kurum başına realm). Uç düzeyi kapı: her kurum ucu erişim
```

## Ek 1 — `docs/adr/README.md`

Durum tablosunda ADR-110 satırı yok; ADR-109 satırının ardına eklenir:

```markdown
| 110 | Kişisel proje alanı: proje = kalıcı talimat + sohbetler (KPA A4, 2026-12-20) | geçerli | Ek 1 (PPY): paylaşım, hazır prompt'lar |
```

ADR-110 başlığının hemen altına işaret notu:

```markdown
> **Ek 1 (PPY, 2026-12-23) değiştirir:** madde 1 (yalnızca sahibi görür, bileşik sahiplik anahtarı) ve Sonuç'taki "Yeni izin
> yok", "Paylaşım yok".
```

ADR-110 bölümünün sonuna eklenir (`<…>` yerleri uygulama commit'inde doldurulur):

```markdown
**Ek 1 — proje paylaşımı ve hazır prompt'lar (PPY, 2026-12-23; plan `docs/planlar/PPY.md` sürüm 2 @ <plan-sha>, kayıt
`docs/denetim/2026-12-23-ppy.md`; TL onayı: <tarih> — "<söz>").** Geri dönüş koşulundaki "proje paylaşımı TL kararıyla
istenirse" gerçekleşti. Madde 1'in "başkası göremez" cümlesi, bileşik sahiplik anahtarı ve Sonuç'taki "Paylaşım yok",
"Yeni izin yok" bu ekle değişir; öteki maddeler geçerlidir.
1. **Paylaşım.** Projenin tek sahibi vardır. Sahip projeyi kişiyle ya da grupla (alt gruplarıyla) görüntüleme veya
   düzenleme yetkisiyle paylaşır; tüm kuruma yalnızca görüntülemeyle ve `conversations.projects.share_org` izniyle açar.
   Paylaşımı değiştirmek ve projeyi silmek sahibindedir. Yetkisi olmayan herkes, kurum yöneticisi dahil, 404 alır.
2. **Özne kişi de olabilir.** Kurum kaynaklarında özne yalnızca gruptur ve bağ kaydın yanındaki dizidedir (ANAYASA §7.18;
   YT3 K2 ve K6). Bu kural asistan, koleksiyon, bağlantı, kurulum ve ses için aynen geçerlidir. Proje kurum kaynağı değil,
   kişinin kaydıdır (§7.18 › Kişisel kayıt); sahibi iş arkadaşını doğrudan seçer. Bu yüzden K2 ve K6'dan ayrılır: bağ ayrı
   tabloda (`project_shares`) durur, `RESOURCES` defterine girmez, yöneticinin Kaynaklar ekranında adı görünmez. Grup silinince
   paylaşımları aynı işlemde `GroupReferences` ile temizlenir. Herkesi kapsayan bir gruba verilen yetki tüm kuruma açma
   iznini gerektirmez; bilinen sınırdır.
3. **Sohbetler kişiye özeldir.** Proje sahibi ve paylaşılan kişiler birbirinin sohbetini görmez; geri bildirim (ADR-036) ve
   sesli görüşme yazısının bugünkü kuralları sürer. Erişim biterse, proje ya da sahibi silinirse
   başkalarının sohbetleri projesiz kalır (`ON DELETE SET NULL (project_id)`); sahibin proje sohbetleri projeyle silinir.
4. **Yetki her iletide yeniden okunur.** Erişimi kalmayan kişinin iletisine proje talimatı eklenmez.
5. **Talimat en çok 20.000 karakterdir** ve kayıtta bütünüyle denetlenir: Koruma Servisi uzun metni pencere pencere
   yargılar (6.000 karakter, 1.300 örtüşme), bir pencere denetlenemezse kayıt reddedilir. Tavan `guard_check_max_chars` varsayılanına bağlıdır.
6. **Başkasının yazdığı ya da yazabildiği talimat.** Şu üç durumdan biri varsa koşu paylaşılmış sayılır: çağıran sahibi
   değildir; projede düzenleme yetkisi verilmiş biri vardır; kayıtlı talimatı son değiştiren sahibi değildir
   (`projects.instructions_by_other`). Üçüncüsü yalnızca sahip talimatı değiştirip kaydedince kalkar; düzenleyenin
   ayrılması, yetkisinin, hesabının ya da grubunun silinmesi onu kaldırmaz. Paylaşılmış koşuda istem başlığı metnin
   paylaşılan projeden geldiğini söyler ve kullanıcı belleği kapalıdır: talimat kişinin belleğine kalıcı not yazdıramaz.
   Kurum talimatının üstünlüğü ve yeri (madde 3) değişmez.
7. **Hazır prompt'lar** (`project_prompts`) kullanıcı iletisine gider, sistem istemine girmez; kayıtta değil, gönderilince
   geçitte denetlenir. Ekleme ve değiştirme düzenleme yetkisi, kullanma görüntüleme yetkisi ister.
8. **Kişi araması** yalnızca paylaşım içindir: e-posta ve grup yolu döner, hız sınırlıdır; arama metni istek gövdesinde
   gider, loglanmaz.

Reddedilenler: YT3 K6'nın dizi sütunları (kişi öznesinde yabancı anahtar ve silme temizliği vermez); YT3 K2'nin "tek
kişilik grup" yolu (grubu yalnızca yönetici açar; her paylaşım yöneticiye iş çıkarır ve gruplar çoğalır); talimatın son
yazarının kimliğini saklamak (hesap silinince bilgi kaybolur, ek kişisel veridir); `GET /users`'ı herkese
açmak (rol ve izin sızar); tüm kuruma düzenleme yetkisi; sohbetleri projeyle birlikte silmek (kişi kendi çalışmasını
habersiz kaybeder).

Bilinen boşluk: madde 4'teki "kayıttan sonra sıkılaşan koruma eski talimatı yeniden denetlemez" sınırının etkisi
paylaşılan projede başkalarına da uzanır.

Geri dönüş koşulu: paylaşılan talimatla ölçümde kurum kuralının aşıldığı ya da kanaryanın sızdığı tek örnek çıkarsa madde 6
yeniden açılır. `project_shares_max = 0` tüm kurum dahil bütün paylaşımları etkisiz kılar, satırları
silmez; projelerin tamamı `projects_per_user = 0` ile kapatılır.
```
