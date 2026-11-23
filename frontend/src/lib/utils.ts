/**
 * Yapılandırılmış `cn` (DZ5 adım 0, K1-A). Her yer `import { cn } from "cn"` yazar; Vite `resolve.alias` ve
 * tsconfig `paths` yalnızca tam `"cn"` adını bu dosyaya çözer (shadcn `components/ui` dahil). Bu dosya yalnızca
 * `cn/config`'i içe aktarır, döngü yok.
 *
 * `index.css @theme`'deki her `--text-*` yazı tokeni `font-size` grubuna yazılır; yazılmazsa `text-label` renk
 * sınıfı sayılır ve birleştirmede düşer (`lib/utils.test.ts` tokenleri dosyadan okuyup denetler).
 */
import { createCn } from "cn/config"

export const cn = createCn({
  extend: { classGroups: { "font-size": [{ text: ["label", "card-title", "display", "2xs", "code"] }] } },
})
