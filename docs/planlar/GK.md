# Plan: GK — Görev koşusunu canlı izleme, onay akışın içinde, görev isteği

**Durum: taslak, TL onayı bekliyor.** TL (2026-10-29, SV provası): "Görevin akışını nerden göreceğim, nerde ne
yapıyor? … jira mcp bağladım, bana onaylı yazmayı nerde soracak? Sanki ekran ve deneyim eksik" → "araç adımlarını
görmem lazım, görevde neler yapıyor canlı izlemek lazım, ayrıca görev oluştururken talimat yazmak zorunlu …"

## Bugün
- Görev ayrıntısındaki geçmiş satırı yalnızca durum, süre, adım sayısı ve bitince cevap metni gösterir. "Koşu
  ayrıntısı" Analitik › Koşular'a gider: içeriksiz teşhis ekranı (araç adı, süre, token; ANAYASA §7.7), yalnızca
  yönetici, canlı değil.
- Onay (kademe 2) Görevler sayfasının üstünde "Onayını bekleyenler" bölümünde; hangi koşunun hangi adımında ve neden
  istendiği görünmez; kenar çubuğunda sayaç yok.
- Görevin "Talimat" alanı aslında **her çalışmada asistana gönderilen istek** (`/v1/runs` `input`). Ad yanıltıcı:
  TL "asistan talimatını kullan" yazdı, ajan bunu bilgi tabanında belge adı sandı. Asistanın kendi talimatı, skill'leri
  ve bilgi tabanı zaten uygulanır.
- İçerik zaten saklanıyor: görev koşuları görevin kendi LangGraph thread'inde (thread = görev kimliği, OT O3 K5),
  mesajlar araç çağrıları ve sonuçlarıyla checkpointer'da (`PgCheckpointSaver`, RLS'li). Agent Protocol thread uçları
  aynı checkpoint'i okuyor (`thread_service.state_out`; mühürlü ajanda yalnızca konuşma).

## Yaklaşım (yeni saklama yok, yeni kütüphane yok)
Görev koşusu **sohbetteki görünümle** izlenir: checkpoint'teki mesajlardan bu koşuya ait olanlar (checkpoint
metadata'sındaki koşu kimliği) sohbet bileşenleriyle çizilir — plan, araç adımları (tarayıcının açtığı adres, bilgi
tabanı araması, kod, bağlı sistem), üretilen dosyalar, cevap. Koşu sürerken birkaç saniyede bir yenilenir. Onay
gerekiyorsa kart akışın içinde, o adımda çıkar (bugünkü `ActionApproval` + görev onay ucu).

**Kim görür:** görevin sahibi (içerik onun koşusu; yönetici bugün olduğu gibi Analitik'te içeriksiz teşhisi görür).
Mühürlü (marketplace) ajanda araç çağrıları ve sonuçları gösterilmez (MP D3, bugünkü kural).

## Adımlar (adım başı commit)
1. **Koşu dökümü ucu (harness contract + portal-api).** `GET /tasks/{id}/runs/{run_id}/transcript`: görevin
   thread'inden bu koşunun mesajları (checkpoint geçmişinde koşu kimliğiyle); araç girdisi ve sonucu ekranda okunacak
   kadar kısaltılır (`task_transcript_chars` kısıtı, 4000); içerik sahibinin kendi koşusu, sohbet geçmişiyle aynı
   kural (log'a yazılmaz). Bekleyen onay varsa döküme eklenir. Yalnızca sahibi; mühürlüde konuşma.
   Traefik izin listesi, OpenAPI + tipler. Testler: sahiplik, başka kurum, mühürlü, koşu dilimi, kısaltma.
2. **Portal: koşu görünümü.** Görev ayrıntısında koşu satırına tıklayınca yan panelde / sayfada döküm; sohbetin
   mesaj ve araç adımı bileşenleri yeniden kullanılır (salt okunur). Koşu `queued` / `running` iken 3 sn'de bir
   yenileme, bitince durur; "Çalışıyor" satırında son adım ("Fortinet bültenini okuyor…"). Dört durum, mobil.
3. **Onay akışın içinde + sayaç.** `requires_action` koşuda kart dökümde, ilgili adımda (düzenle / onayla / reddet,
   bugünkü uç); Görevler sayfasının üstündeki bölüm kalır ve "Koşuyu aç" bağlantısı alır. Kenar çubuğunda Görevler'in
   yanında bekleyen onay sayısı (görev onay listesinden, 15 sn).
4. **Görev isteği.** Alan adı "Görevin işi" (yardım: "Her çalışmada asistana gönderilir. Asistanın kendi talimatı,
   skill'leri ve bilgi tabanı zaten uygulanır; burada bu görevde ne yapacağını yaz."). Asistan seçilince şablonun
   önerdiği görev metniyle dolar (şablonda isteğe bağlı `task_prompt`; yoksa boş). Zorunluluk kalır (boş istekle ajan
   ne yapacağını bilemez); öneri dolu geldiği için yazmak gerekmez. `zafiyet-etki-analizi` şablonuna `task_prompt`.
5. **Belge.** docs/10 (görev ayrıntısı, koşu görünümü, onay), docs/03 (uç), docs/11 (kısıt), docs/demo/sov-bt.md
   (kapanışta canlı koşu).

## Doğrulama
pytest (uç, sözleşme), vitest (döküm çizimi, yenileme durması), tsc -b, eslint, prettier; tarayıcıda geçici kurumla:
görev "Şimdi çalıştır" → canlı adımlar → onay kartı dökümde → onay → koşu sürer; masaüstü + mobil. E2E yalnızca TL
isterse.

## Kapsam dışı / soru
- Yöneticinin başkasının görev içeriğini görmesi (bugün yok; KVKK ve iç denetim açısından ayrı karar).
- SSE ile gerçek akış (sohbetteki gibi token token): arka plan koşusu işçide; yoklama yeterli görünüyor. İstenirse
  sonraki adım.
- Not: görev thread'i koşular arasında sürer (önceki koşular bağlamda). Yanlış istekle yapılmış bir koşu sonraki
  koşuları etkileyebilir; görev isteği değişince thread'in sıfırlanması (yeni thread) bu planda **önerilen ek**:
  istek değişince sonraki koşu temiz başlar. Onaylarsan 4. adıma eklenir.
