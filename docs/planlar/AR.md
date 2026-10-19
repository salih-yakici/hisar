# AR — Asistanı arşivleme (pasife alma); kalıcı silme yalnızca arşivden ve engeller yokken

**Durum: onaylandı (TL, 2026-10-19: "uygundur devam et"; K1 kalıcı silme yalnızca arşivden, K2 konuşmalar silinir), tamamlandı.** Kaynak: TL (2026-10-19): "asistan işi bitmeden silinememeli; pasife alma gibi
bir seçenek mi eklesek? Silmek bir sürü şeyi bozabilir, loglama vs." Boyut: S–M.

## 1. Bugün (ölçüldü, kod)

Silme (`DELETE /assistants/{id}`) tek adımda ve geri alınamaz:
- **FK ile birlikte gidenler:** sürümler, gömme ayarları, avatar, değerlendirme ortamları.
- **Olayla gidenler** (`studio.assistant_deleted`): conversations (asistanla açılan **bütün konuşmalar ve geri
  bildirimler**), evaluation (altın set, koşular, kayıtlı araç şemaları).
- **Kalanlar ama kopuk olanlar:** koşu kayıtları (Analitik; yalnızca kısa adla, ad kaybolur), denetim kaydı, bekleyen
  onaylar (kısa adla).
- **Denetlenmeyenler:** süren / onay bekleyen koşu, asistana bağlı görev (O1; tetikte durur), onu alt asistan olarak
  kullanan yayındaki asistan (çalışırken `delegate_missing`), API / gömme ile çağıran uygulamalar (404).

## 2. Karar önerisi

1. **Arşivle (varsayılan eylem; "Sil" düğmesinin yerine):** `assistants.archived_at` (göç). Arşivdeki asistan:
   - hiçbir kanalda çalışmaz: portal, API, gömme, alt asistan, görev → `assistant_archived` (409; tanınır ileti);
   - listede varsayılan gizli, "Arşiv" süzgeciyle görünür;
   - konuşmaları **okunur** kalır, yeni ileti yazılamaz (AY K2 ile aynı davranış);
   - görevleri tetikte durur (neden: "Asistan arşivde");
   - Analitik ve denetim kaydı adıyla birlikte kalır.
   Geri alınabilir: "Arşivden çıkar" (yayın sürümü ve ayarlar olduğu gibi döner).
2. **Arşivlemeden önce bağımlılık uyarısı** (MCP bağlantısı silmedeki gibi, `dependency-impact` deseni): onu alt asistan
   olarak kullanan asistanlar, bağlı görevler, gömme pencereleri, son 30 günde API çağrısı. Engel değil, uyarı.
3. **Süren iş varken arşivlenmez:** kuyrukta / süren / onay bekleyen koşu varsa 409 `assistant_busy` ve sayısı;
   kullanıcı bekler ya da koşuları iptal eder ("Koşuları iptal et ve arşivle").
4. **Kalıcı silme:** yalnızca arşivdeki asistan, yalnızca owner, dört göz açıksa istekle. Engeller (409, listeyle):
   süren / onay bekleyen koşu, ona bağlı görev, onu alt asistan olarak kullanan (arşivde olmayan) asistan. Silmede
   giden veri bugünküyle aynı (aşağıdaki K2'ye bağlı); koşu kayıtları ve denetim kaydı kalır.

## 3. Adımlar

1. Göç: `assistants.archived_at`, `archived_by`. studio: `archive` / `unarchive` / `delete` (yalnızca arşivden),
   engel sorguları (harness sözleşmesinden süren koşu sayısı, görev sayısı; studio'dan alt asistan kullananlar).
2. Çalışma zamanı: harness çözücüsü arşivdeki asistanı her kanalda reddeder (`assistant_archived`); conversations
   arşivdeki asistanın konuşmasını okunur yapar.
3. Portal: "Sil" → "Arşivle" (bağımlılık listesiyle onay penceresi); "Arşiv" süzgeci; arşivdeki kartta "Arşivden
   çıkar" ve "Kalıcı sil"; sohbette arşivdeki asistanın konuşması okunur ve bilgi satırı.
4. Belge: ADR-074, docs/02, 03, 10. Test: birim + API + DB; e2e arşivle → sohbet okunur → arşivden çıkar.

## 3b. Kanıt (2026-10-19)

Göç 0065; studio `AssistantArchive` (arşivle / çıkar / etki / kalıcı sil), harness `PgAssistantWorkload`, çözücü ve
portal sohbetinde `assistant_archived`, görev tetiğinde duraklatma; portal arşiv kontrolleri. Arka uç 2004 test (API,
DB: alt asistan sorgusu, süren iş sayımı ve iptali; çözücü), ön yüz 189; e2e `assistants.spec` (arşivle → liste →
arşivdekileri göster → kalıcı sil) iki boyutta, `evaluations.spec`, `tasks.spec`. Ops `eval-setup --remove` ve e2e
temizliği arşivden siler. Sapma: kalıcı silmede dört göz uygulanmadı (ADR-074).

## 4. Kararlar (TL)

- **K1 — Kalıcı silme kalsın mı?** Öneri: kalsın ama yalnızca arşivden, owner, engeller yokken (KVKK silme talebi ve
  deneme asistanları için gerekli). Alternatif: kalıcı silme tamamen kalksın, yalnızca arşiv.
- **K2 — Kalıcı silmede konuşmalar?** Öneri: bugünkü gibi silinsin (kullanıcının verisi, KVKK); koşu kayıtları
  (içeriksiz analitik) kalsın. Alternatif: konuşmalar saklama süresi dolana kadar kalsın.

## 5. Kapsam dışı

Koleksiyon ve bağlantı silmenin arşive çevrilmesi (aynı desen; ayrı karar).
