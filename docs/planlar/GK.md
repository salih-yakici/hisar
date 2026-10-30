# Plan: GK — Görev koşusunu canlı izleme, onay akışın içinde, görev isteği

**Durum: uygulandı (2026-10-30; TL onayı: "onaylıyorum başla").** TL (2026-10-29, SV provası): "Görevin akışını nerden göreceğim, nerde ne
yapıyor? … jira mcp bağladım, bana onaylı yazmayı nerde soracak? Sanki ekran ve deneyim eksik" → "araç adımlarını
görmem lazım, görevde neler yapıyor canlı izlemek lazım, ayrıca görev oluştururken talimat yazmak zorunlu …"

AM2 ve AM3'e göre güncellendi (2026-10-30). Yeni saklama yok, yeni kütüphane yok, göç yok.

## Bugün
- Görev ayrıntısındaki geçmiş satırı durum, süre, adım sayısı ve bitince cevabı gösterir. "Koşu ayrıntısı"
  Analitik › Koşular'a gider: içeriksiz teşhis ekranı, yönetici için, canlı değil.
- Onay (kademe 2) Görevler sayfasının üstünde; hangi koşunun hangi adımında ve neden istendiği görünmez; kenar
  çubuğunda sayaç yok.
- Görevin "Talimat" alanı aslında **her çalışmada asistana gönderilen istek**. Ad yanıltıcı.

**Elimizde hazır olanlar (AM2, AM3):**
- Her görev koşusu kendi thread'inde ve thread saklanıyor (`runs.thread_id`). Koşunun dökümü ayıklama gerektirmeden
  bütün thread'dir; görev silinince gider.
- Adımlar checkpoint'te: her araç iletisinin `artifact`'ı adımı taşıyor (`run_trail`, mühürlüde ayıklanmış), plan
  `todos` durumunda.
- Portalda hazır parçalar: `StepItems` (iç içe alt görev adımları dahil), `PlanCard`, `ActionApproval`.

## Yaklaşım
Koşu satırına tıklayınca sohbetteki görünüm açılır: plan kartı, adımlar (açılan adres, arama, kod, bağlı sistem, alt
görev), dosyalar, onay kartı, cevap. Koşu sürerken 3 saniyede bir yenilenir. Veri koşunun thread'indeki son
checkpoint'ten okunur.

**Kim görür:** görevin sahibi. İçerik onun koşusu. Yönetici bugünkü gibi Analitik'te içeriksiz teşhisi görür.
**Mühürlü ajan:** adımlar zaten ayıklanmış saklanır (MP D3); ek kural gerekmez.

## Adımlar (adım başı commit)
1. **Koşu dökümü ucu.** `GET /tasks/{id}/runs/{run_id}/transcript` (harness sözleşmesi + portal-api):
   - koşunun durumu, plan (`todos`), adımlar (`steps`, `children` dahil), son mesaj, bekleyen onay;
   - sahiplik `TaskService`'te: başkasının görevi 404;
   - araç çıktısı kısaltılır (`task_transcript_chars`, 4000), log'a yazılmaz;
   - eski ortak thread'deki koşular (AM2 öncesi) döküm yerine "Bu koşunun ayrıntısı saklanmadı" der.
   Traefik `/api/tasks/` altında zaten açık. OpenAPI ve tipler.
2. **Alt görevin canlı adımları.** Biten alt görevin adımları kökün `artifact`'ında; süren alt görevinkiler iç içe
   grafiğin ad alanındaki checkpoint'te. Uçta bu ad alanı da okunur. Çerçeve bunu kolay vermiyorsa ilk sürümde süren alt
   görev "sürüyor" görünür, alt adımlar bitince gelir; bu durumda sana bildiririm.
3. **Portal: koşu görünümü.** Görev ayrıntısında koşu satırı açılır. `queued` / `running` / onay beklerken 3 sn'de bir
   yenileme, bitince durur; üstte "Çalışıyor: <son adım>". `stepLabel` yeniden kullanılır. Dört durum, mobil.
4. **Onay akışın içinde ve sayaç.** Bekleyen onay kartı dökümde (düzenle, onayla, reddet; bugünkü uç). Görevler sayfasının
   üstündeki bölüm kalır, "Koşuyu aç" bağlantısı alır. Kenar çubuğunda bekleyen onay sayısı (15 sn). Alt görevdeki yazma
   ve plan onayı da aynı kart.
5. **Görev isteği.** Alan adı "Görevin işi", yardım: "Her çalışmada asistana gönderilir. Asistanın kendi talimatı,
   skill'leri ve bilgi tabanı zaten uygulanır; burada bu görevde ne yapacağını yaz." Asistan seçilince şablonun önerdiği
   metinle dolar (şablonda isteğe bağlı `task_prompt`; yoksa boş). Zorunluluk kalır, öneri dolu geldiği için yazmak
   gerekmez. `vulnerability-impact-analysis` şablonuna `task_prompt`.
6. **Belge.** docs/10, docs/03, docs/11, docs/demo/sov-bt.md.

## Doğrulama
pytest (uç: sahiplik, başka kurum, mühürlü, eski koşu, kısaltma), vitest (çizim, yenilemenin durması), tsc -b, eslint,
prettier. Yerel modelle ölçüm yok; ekran görünümü kısa bir tarayıcı kontrolüyle, sahte verili döküm ya da geçici kurumla
(masaüstü + mobil). E2E yalnızca TL isterse.

## Kapsam dışı
- Yöneticinin başkasının görev içeriğini görmesi (KVKK ve iç denetim açısından ayrı karar).
- SSE ile token token akış: arka plan koşusu işçide; yoklama yeterli. İstenirse sonraki adım.
- Sohbetteki alt görev görünümü zaten AM3'te.

## Eski taslaktan çıkanlar
- "Görev isteği değişince thread sıfırlansın" önerisi: AM2 her koşuyu temiz başlattığı için gereksiz.
- Koşu kimliğiyle checkpoint dilimleme: koşu başına thread olduğu için gereksiz.

## Uygulama notları
- Biten koşunun adımları koşu kaydında (`runs.output`) zaten var; yalnızca süren koşu checkpoint'ten okunur. Bu yüzden
  eski ortak thread'deki koşular da görünür, "saklanmadı" mesajı gerekmedi; `task_transcript_chars` kısıtı da gerekmedi
  (adım çıktıları yazılırken zaten kısaltılıyor).
- Süren alt görevin iç adımları iç içe grafiğin ad alanından okunuyor (gerçek checkpointer testiyle doğrulandı). Aynı anda
  birden çok alt görev sürüyorsa iç adımlar bitince görünür.
- Portal-api checkpointer havuzu açar (görev koşusu dökümü için).
