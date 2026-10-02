# Vendor dokümanları

Dış kaynaklardan indirilen referans dosyaları. **Sürüm sabitlensin diye burada
tutuluyorlar** — her çalıştırmada uzaktan çekmek iki sorun yaratır: sürüm kayar
ve uzaktan gelen talimat doğrulanmadan uygulanır (dolaylı prompt enjeksiyonu).

## İndirme

```bash
curl -o shadcn-llms.txt           https://ui.shadcn.com/llms.txt
curl -o shadcn-SKILL.md           https://raw.githubusercontent.com/shadcn-ui/ui/main/skills/shadcn/SKILL.md
curl -o assistant-ui-llms-full.txt https://assistant-ui.com/llms-full.txt
curl -o vercel-web-interface-guidelines.md \
  https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/AGENTS.md
```

## İçerik

| Dosya | Kaynak | Kullanım |
|---|---|---|
| `shadcn-llms.txt` | ui.shadcn.com | Bileşen indeksi; hangi bileşen ne işe yarar |
| `shadcn-SKILL.md` | shadcn-ui/ui | Kurulum ve kullanım kalıpları |
| `assistant-ui-llms-full.txt` | assistant-ui.com | Sohbet ve test paneli bileşenleri — **henüz indirilmedi** (4,9 MB; 1.5/1.6 test paneliyle birlikte) |
| `vercel-web-interface-guidelines.md` | vercel-labs | MUST/SHOULD/NEVER kuralları, PR kapısı |

shadcn/ui'nin `llms-full.txt` dosyası yok. Bileşen detayı için
`npx shadcn@latest docs <component>` çalıştırılır.

Son indirme: 2026-10-02 (shadcn-llms.txt, shadcn-SKILL.md, vercel-web-interface-guidelines.md).

## Güncelleme

Çeyrekte bir yeniden indir, farkı gözden geçir, commit et. Otomatik güncelleme
yok — gelen değişikliğin ne olduğunu görmeden uygulama.
