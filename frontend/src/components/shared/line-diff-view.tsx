import { useTranslation } from "react-i18next"
import { cn } from "cn"

import type { PromptLine } from "@/lib/line-diff"

/** Satır farkı görünümü (talimat, skill yönergesi): eklenen yeşil, çıkan kırmızı + üstü çizili; ekran okuyucuya söylenir. */
export function LineDiffView({ label, lines }: { label: string; lines: PromptLine[] }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-1">
      <span className="text-muted-foreground">{label}</span>
      <pre className="max-h-64 overflow-auto rounded-lg border bg-muted/30 p-2 font-mono text-xs leading-relaxed whitespace-pre-wrap">
        {lines.map((line, i) => (
          <span
            key={i}
            className={cn(
              "block px-1",
              line.kind === "added" && "bg-success/10 text-success",
              line.kind === "removed" && "bg-destructive/10 text-destructive line-through"
            )}
          >
            <span aria-hidden className="mr-2 select-none">
              {line.kind === "added" ? "+" : line.kind === "removed" ? "−" : " "}
            </span>
            <span className="sr-only">
              {line.kind === "added" ? t("eklendi") : line.kind === "removed" ? t("çıkarıldı") : ""}
            </span>
            {line.text || " "}
          </span>
        ))}
      </pre>
    </div>
  )
}
