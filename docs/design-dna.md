# Tasarım DNA'sı

Portal, geliştiriciler ve BT yöneticileri için bir kontrol panelidir. Pazarlama
sitesi değil. Kullanıcı günde birkaç kez girip bir iş yapıp çıkar.

Bundan çıkan tek cümlelik duruş: **sessiz, yoğun, net.** Dikkat çekmeye çalışmaz,
bilgiyi hızlı okutur.

## Konumlanma

| | Tercih | Neden |
|---|---|---|
| Yoğunluk | Sıkışık | Tablo ve liste ağırlıklı; az kaydırma |
| Derinlik | Kenarlık, gölge değil | Gölge yoğun arayüzde gürültü yaratır |
| Renk | Nötr taban, tek vurgu | Renk anlam taşımalı, dekorasyon değil |
| Hareket | Az ve hızlı | Her gün kullanılan araçta animasyon yorar |
| Ton | Olgun, abartısız | Kurumsal alıcı ciddiyet bekler |

## Renk

Tailwind zinc ölçeği taban, tek indigo vurgu. CSS değişkeni olarak tanımlanır.

### Açık tema
```css
--bg-page:        #FAFAFA;
--bg-surface:     #FFFFFF;
--bg-raised:      #F4F4F5;
--border:         #E4E4E7;
--border-strong:  #D4D4D8;
--text-primary:   #18181B;
--text-secondary: #52525B;
--text-muted:     #A1A1AA;
--accent:         #4F46E5;
--accent-hover:   #4338CA;
--accent-bg:      #EEF2FF;
--success:        #16A34A;
--warning:        #CA8A04;
--danger:         #DC2626;
--info:           #0284C7;
```

### Koyu tema
```css
--bg-page:        #09090B;
--bg-surface:     #18181B;
--bg-raised:      #27272A;
--border:         #27272A;
--border-strong:  #3F3F46;
--text-primary:   #FAFAFA;
--text-secondary: #A1A1AA;
--text-muted:     #71717A;
--accent:         #6366F1;
--accent-hover:   #818CF8;
--accent-bg:      #1E1B4B;
--success:        #22C55E;
--warning:        #EAB308;
--danger:         #EF4444;
--info:           #38BDF8;
```

### Kullanım kuralı

Vurgu rengi **seyrek** kullanılır: birincil buton, aktif navigasyon öğesi, odak
halkası, bağlantı. Başka hiçbir yerde değil.

Durum renkleri yalnızca durum için: yeşil `ready`, sarı `processing`, kırmızı
`failed`. Dekoratif kullanım yok.

Rozet ve etiketlerde metin rengi, dolgunun aynı ailesinden koyu tonu olur.
Siyah veya gri metin renkli dolgu üstüne konmaz.

## Tipografi

| Kullanım | Boyut | Ağırlık | Satır yüksekliği |
|---|---|---|---|
| Sayfa başlığı | 24px | 500 | 1.3 |
| Bölüm başlığı | 18px | 500 | 1.4 |
| Kart başlığı | 15px | 500 | 1.4 |
| Gövde | 14px | 400 | 1.6 |
| Tablo hücresi | 13px | 400 | 1.5 |
| Yardım metni, etiket | 12px | 400 | 1.5 |

**İki ağırlık: 400 ve 500.** 600 ve 700 kullanılmaz — yoğun arayüzde ağır durur.

Font: `Inter`, yedek `system-ui, -apple-system, Segoe UI, sans-serif`.

Monospace: `JetBrains Mono`, yedek `ui-monospace, SFMono-Regular, monospace`.
Nerede kullanılır: API anahtarları, UUID'ler, model adları, kod örnekleri,
dosya adları, token sayıları.

Hiçbir yerde 12px altına inilmez. Büyük harf (ALL CAPS) kullanılmaz; rozet
metinleri de cümle düzeninde yazılır.

## Boşluk

Taban birim **4px**. Ölçek: 4, 8, 12, 16, 24, 32, 48, 64.

| Öğe | Değer |
|---|---|
| Kart iç boşluğu | 20px |
| Bölüm arası | 32px |
| Form alanları arası | 16px |
| Tablo hücre yatay | 12px |
| Sayfa kenar boşluğu | 24px |

## Yüzey ve kenar

| Öğe | Değer |
|---|---|
| Kontrol köşesi (buton, input) | 6px |
| Kart köşesi | 8px |
| Rozet | 9999px (pill) |
| Kenarlık | 1px `--border` |

**Gölge kullanılmaz.** Tek istisna açılır katmanlar: dropdown, popover, modal.
Orada da hafif: `0 4px 12px rgb(0 0 0 / 0.08)`.

Derinlik kenarlık ve arka plan tonuyla anlatılır, gölgeyle değil.

## Boyutlar

| Öğe | Yükseklik |
|---|---|
| Buton, input, select | 36px |
| Küçük buton | 28px |
| Tablo satırı | 44px |
| Üst başlık çubuğu | 56px |
| Kenar çubuğu genişliği | 240px (daraltılmış 56px) |

Tıklama hedefi asla 24px altına inmez; mobilde 44px.

## Hareket

| Durum | Süre | Eğri |
|---|---|---|
| Hover, renk | 120ms | ease-out |
| Giriş/çıkış (dropdown, modal) | 180ms | ease-out |
| Düzen değişimi | 200ms | ease-in-out |

`transition: all` **yasak** — her zaman özellik adı yazılır.

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
```

İskelet yükleyicide nabız animasyonu var, spinner yok. Spinner yalnızca
buton içi işlemlerde.

## Bileşen alışkanlıkları

**Tablolar** çizgili değil; satırlar ince alt kenarlıkla ayrılır. Sıralanabilir
sütunlar başlıkta ok gösterir. Sayfalama altta, sayfa boyutu seçicisiyle.

**Boş durumlar** üç parçalı: tek cümlelik açıklama, birincil buton, isteğe bağlı
ikincil bağlantı. İkon kullanılmaz.

**Rozetler** metin + ince kenarlık + açık dolgu. Yalnızca durum ve tip için.

**Formlar** tek sütun. Etiket üstte, yardım metni altta, hata metni alanın
hemen altında kırmızı. Alan kenarlığı hata durumunda kırmızıya döner.

**Modal** yalnızca onay ve tek adımlı işlem için. Çok alanlı form modala
konmaz, sayfaya veya yan panele açılır.

**Kod ve anahtarlar** monospace, `--bg-raised` üstünde, kopyala butonuyla.

## Yapılmayacaklar

- Degrade arka plan (özellikle mor-mavi "AI" degradesi)
- Derinlik için gölge
- Birden fazla vurgu rengi
- Arayüzde emoji
- 600/700 font ağırlığı
- `transition: all`
- Dekoratif illüstrasyon ve 3D görsel
- Büyük harfle yazılmış etiketler

## Doğrulama

Bu DNA'yı bir referansa karşı sınamak isterseniz:

```bash
git clone https://github.com/senlindesign/taste-skill ~/.claude/skills/taste
claude mcp add playwright -s user -- npx -y @playwright/mcp@latest --isolated
/taste https://linear.app
```

Çıkan tokenları yukarıdakilerle karşılaştırın, farklı olanları tartışın.
**Skill bir kerelik araçtır**; çıktı bu dosyaya işlendikten sonra
`rm -rf ~/.claude/skills/taste` ile kaldırılabilir. Bu dosya kalıcıdır.
