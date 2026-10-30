---
name: jql-yazimi
description: >-
  Jira'da kayıt aramak için doğru JQL sorgusu yazma kuralları ve örnekleri. Kullanıcı Jira kayıtlarını
  listelemek, saymak, süzmek ya da tarihe / kişiye / duruma göre aramak istediğinde, sorguyu çalıştırmadan önce yükle.
metadata:
  title: JQL yazımı
  kind: gorev
  category: Jira
  version: '1'
---

# JQL yazımı

Bağlı Jira sisteminde arama aracına verilecek JQL sorgusunu bu kurallarla kur.

## Adımlar
1. Projeyi belirle: "Ortam" bölümündeki bağlantı bilgisinde varsayılan proje varsa onu kullan (`project = ANAHTAR`).
   Proje anahtarı büyük harflidir (ör. `SCRUM`), proje adı değildir.
2. Kullanıcının istediği süzgeçleri alanlara çevir (aşağıdaki tablo).
3. Sıralama ekle: belirtilmemişse `ORDER BY created DESC`.
4. Sorguyu aracın JQL parametresine ver; ne yapacağını anlatma, çalıştır.
5. Sonuç boşsa bir kez gevşet (durum adını, tarihi ya da metin aramasını genişlet) ve tekrar dene; yine boşsa
   hangi sorguyu çalıştırdığını kullanıcıya yaz.

## Alanlar
| İstek | JQL |
|---|---|
| Kayıt türü | `issuetype = Bug` / `issuetype in (Story, Task)` |
| Durum | `status = "In Progress"`; açık olanlar: `statusCategory != Done` |
| Atanan | kendisi: `assignee = currentUser()`; atanmamış: `assignee is EMPTY` |
| Raporlayan | `reporter = currentUser()` |
| Öncelik | `priority in (High, Highest)` |
| Etiket | `labels = musteri` |
| Metin | `text ~ "ödeme hatası"` (özet, açıklama, yorum) · yalnızca özet: `summary ~ "ödeme"` |
| Sprint | açık sprint: `sprint in openSprints()` |

## Tarihler
- Göreli: `created >= -7d` (son 7 gün), `updated >= -24h`, `resolved >= startOfMonth()`.
- Fonksiyonlar: `startOfDay()`, `startOfWeek()`, `startOfMonth()`, `endOfMonth()`, `startOfYear()`;
  kaydırma: `startOfMonth(-1)` (geçen ayın başı).
- Mutlak: `created >= "2026-10-01" AND created < "2026-11-01"`. Bugünün tarihi "Ortam" bölümündedir.

## Sık hatalar
- Durum adları sitenin diline göre değişir ("Done" / "Tamamlandı"). Emin değilsen `statusCategory` kullan:
  `To Do`, `In Progress`, `Done`.
- Boşluk içeren değerler çift tırnak ister: `status = "In Progress"`.
- `=` tam eşleşmedir; metin içinde aramak için `~` kullan.
- `ORDER BY` her zaman sorgunun sonundadır.
- Kişi adıyla değil hesapla süzülür; kullanıcı "Ayşe'nin kayıtları" derse önce kişiyi bulmak gerekebilir,
  bulamazsan sor.

Daha çok örnek: `references/ornekler.md` (gerekirse `read_skill` ile dosyayı oku).
