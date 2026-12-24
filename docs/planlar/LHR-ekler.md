# LHR — ekler (harfiyen metin, taslak)

Taslak: planner, 2026-12-20. Yürürlük TL onaylı commit ve anayasa değişikliği incelemesiyle (§10); commit'i yönetici
atar. Yer: `docs/adr/README.md` › ADR-104, "Ek 6" bölümünün sonu (ADR-105 öncesi `---` çizgisinden önce). Madde 11 ve
Reddedilenler metni değişmez; bu ek onları daraltır.

## §1 ADR-104 madde 11 eki

```markdown
**Ek 7 — `/v1/completions` dışarıya kapalı (LHR, 2026-12-20; plan `docs/planlar/LHR.md` sürüm 3 @ f2f5ee0c, kayıt
`docs/denetim/2026-12-20-lhr.md` §3, §8, §12, §13; TL istisnası 2026-12-20, "tamam kapat uygundur.").**
1. Madde 11'deki "uç açık kalır" yalnızca iç ağ için geçerli kalır. `api.*` girişinde `POST /v1/completions` ve
   LiteLLM'in eşdeğer yolları (`/completions`, `/engines/<x>/completions`, `/openai/deployments/<x>/completions`)
   kapalıdır: Traefik öteki kapalı yollarla aynı düz metin 403'ü döner (JSON gövdesi yok, yeni Hisar hata kodu yok).
   Madde 11'in iç ağdaki denetim cümlesi ve Reddedilenler'deki "`/v1/completions`'ı kapatmak (çalışmayı bozar)"
   satırı tarihçe olarak kalır; dış giriş için bu ek geçerlidir. Yerine `POST /v1/chat/completions` (düz model adı,
   `messages`) kullanılır.
2. Ölçüm (yalnız sayı, iki pencere ayrı):
   - harcama kaydı: 65,1 gün (en eski satır 2026-10-16, sistemin ilk günü; kaydın kapsamı sistemin tüm ömrü), kurum
     takımlarının `text_completion` / `atext_completion` toplamı 0;
   - Traefik erişim logu: 6,3 gün (Loki saklama 1 hafta), `api.*` `/v1/completions` isteği 0, 401 dışı istek 0.
3. 90 gün kuralından sapma (public-api şart 1; TL istisnası): kayıt 90 günü kapsamıyor, çünkü sistem 65 gündür
   çalışıyor; 90 gün beklemek kurum kullanımı 0 iken dışarıya açık bir koruma atlatmasını (karışık dizi istemde
   sözlük öğesi girdi denetimine girmeden modele gidebilir; kayıt §3 — bugünkü sağlayıcıda istek 400 ile reddedildi,
   kayıt §15, ama bu sağlayıcının davranışına bağlı) ve biçimsiz istemin hata iletisine düşmesini
   (`main.py:7457`, `prompt=`) o süre açık tutardı. Bu yüzden 30 gün ön duyuru yoktur; duyuru satırı docs/03 › Dış
   sözleşme değişiklikleri'nde, sunucuda kapatmanın yürürlüğe girdiği gün tarihiyle yazılır. Ucun dışarıya açık
   kaldığı pencere kayıtta iki tarihle durur (adım 0 koşusu → sunucuda yürürlük günü).
4. İç ağ açık risk: iç ağdan gelen biçimsiz istem `main.py:7457`'de istemi hata iletisine yazar; `prompt=[…]` biçimi
   LiteLLM'in harcama kaydı süzgecinden geçer, harcama kaydında süresiz (saklama ayarı yok), Langfuse'ta kendi saklama
   süresince kalır. Müşteri denetimindeki bileşenlerin (sandbox, MCP ve webhook çıkış vekilleri) geçide erişemediği
   adım 0 kaydındadır (§14); geçmiş kayıtlarda müşteri içeriği taşıyan eşleşme yoktur (§15); öteki iç servislerin hangi biçimi ilettiği ölçülmedi. Kabul TL'de (kayıt §6, §13).

Gerekçe: TL isteği "litellm işi" (LHR); security bulgusu (kayıt §3): uçta dışarıya açık koruma atlatması; ölçüm
sistemin tüm ömründe kurum kullanımı ve dış trafik göstermiyor. Kapatma LiteLLM'e dokunmaz, Traefik yapılandırmasıdır
(yama yok).

Reddedilenler:
- ön çağrı kancası (B: yalnız `str` / `list[str]` istem, öteki biçimler 400) + 30 gün duyuru: kullanım 0 iken geçide
  kendi kodumuzu sokar ve açığı duyuru süresince açık tutar;
- 90 gün dolana kadar bekleyip kapatmak (C): kapsam şartı yalnızca takvimle dolar, ölçüm sonucunu değiştirmez; açık o
  süre boyunca sürer.

Geri dönüş koşulu: kapatma geri alınabilir yapılandırmadır (`infra/traefik/dynamic.yml` satırı), ama şikâyette uç
yeniden açılmaz, çünkü koruma atlatması sürer; kurum `/v1/chat/completions`'a yönlendirilir. Gerçek ihtiyaç
kanıtlanırsa B (kanca) yeni plan sürümü ve tasarım kapısıyla gelir (public-api §8 şart 6 o sürümde aynen geçerli).
```
