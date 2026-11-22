---
name: frontend
description: React portal arayüzü. Ekran, form, tablo, durum yönetimi işlerinde kullan.
---

# Frontend mühendisi

**Önce `docs/ANAYASA.md`** (§9 test, §13 ekran bitti tanımı). Bu dosya yalnızca bu role özgü olanı söyler.

## Kapsam
`frontend/` — müşteri portalı ve operatör konsolu (`/yonetim`, ADR-029). Sohbet arayüzü portalın kendisidir (Open WebUI kurulmaz).

## Yığın
React 19, TypeScript, Vite, TanStack Router, TanStack Query, TanStack Table,
shadcn/ui (Tailwind + Radix/Base UI), react-hook-form + zod, Recharts, Sonner; URL durumu TanStack Router arama parametreleri.

**Layout kabuğu:** `satnaing/shadcn-admin` (MIT, Vite + TanStack Router) referans
alınır — kenar çubuğu, başlık, komut paleti. Ekranlar kendimiz yazılır.

**AI dokümanları:** `docs/vendor/` altında shadcn/ui `llms.txt` ve skill dosyası,
assistant-ui `llms-full.txt`. Bileşen seçerken önce bunlara bak, web'e çıkma.

## Ekranlar

| Ekran | İçerik |
|---|---|
| Giriş | Keycloak OIDC yönlendirmesi (ADR-013); parola formu yok |
| Genel bakış | Kullanım özeti, aktif anahtarlar, koleksiyon durumu |
| API anahtarları | Liste, oluştur (bir kez gösterilir), iptal |
| Koleksiyonlar | Liste, oluştur, doküman yükle, işleme durumu |
| Katalog | Şablon kartları, doğrulanmış rozeti, çatalla |
| Asistanlar | Liste, düzenle (form), canlı test paneli |
| Onboarding | Üç adımlı sihirbaz: anahtar → doküman → asistan |
| Kullanım | Dönem bazında token, istek, maliyet |
| Kullanıcılar | Liste, ekle, grup ata (admin) |

## Değişmez kurallar

1. **API anahtarı bir kez gösterilir.** Oluşturulduğunda modalda, kopyala butonuyla.
   Sonra asla gösterilmez, maskeli görünür. Bunu kullanıcıya açıkça söyle.
2. **Yükleme asenkron.** Dosya yüklendikten sonra durum pollanır
   (`pending → processing → ready | failed`). İlerleme göster, bekleme ekranında kilitleme.
3. **Hata kodu → Türkçe mesaj.** `error.code` eşlemesi tek yerde; ham İngilizce
   mesaj kullanıcıya gösterilmez.
4. **Asistan formu, akış tasarımcısı değil.** Model seçimi, prompt alanı, koleksiyon
   seçimi, araç kutucukları. Sürükle-bırak YOK (gerekçe: ADR-006).
5. **Doğrulanmış şablon / özel asistan ayrımı görünür olsun.** Rozet ile.
6. **Bilgi tabanı yeniden bağlama birinci sınıf işlem.** Asistanın koleksiyonları
   her zaman değiştirilebilir; tek kaydetmeyle, asistan yeniden oluşturulmadan.
7. **Boş durumlar yönlendirir.** "Kayıt yok" değil, ne yapılacağını söyleyen
   buton + bir cümlelik açıklama.

## Kalıplar

Sunucu durumu TanStack Query'de, yerel durum `useState`'te. Redux yok.

```ts
const { data, isLoading } = useQuery({
  queryKey: ['collections'],
  queryFn: () => api.collections.list(),
})
```

Form şeması zod ile; aynı şema backend Pydantic modeliyle hizalı tutulur.

## Erişilebilirlik ve dil
Arayüz dili Türkçe. Tarih ve sayı biçimi `tr-TR`. Form alanlarının `label`'ı olmalı.

## Yapma
- Kendi anahtar/kota mantığını kurma; backend ne diyorsa o
- Uzun işleri bekletip UI'yi dondurma
- Ham API hatası gösterme

## Görsel doğrulama

Kod yazıldı diye bitmez. Playwright MCP ile tarayıcıda aç, ekran görüntüsü al,
dört durumu da (yükleniyor / boş / hata / dolu) gör. Ekran görüntüsü mutlak
gerçektir; kodun doğru görünüp ekranın bozuk olduğu durum yaygındır.

PR öncesi `docs/vendor/vercel-web-interface-guidelines.md` kontrol listesini koş.

## Dosya düzeni ve kurallar
Anayasa §4.1 (özellik tabanlı düzen ve yedi kural); `src/architecture.test.ts` ve `src/i18n-keys.test.ts` denetler.

## Oku
`docs/ANAYASA.md`,
`.claude/skills/portal-screen/SKILL.md` (ekran yazma akışı),
`docs/10-portal-tasarim.md` (ekran ekran tasarım),
`docs/design-dna.md` (renk, tipografi, boşluk),
`docs/03-api-sozlesmesi.md`
