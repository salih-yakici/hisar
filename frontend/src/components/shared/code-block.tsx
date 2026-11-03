import { cn } from "cn"

import { CopyButton } from "@/components/shared/copy-button"

/**
 * DNA › Kod ve anahtarlar: monospace, bg-raised üstünde, kopyala butonuyla.
 * Buton kodun ÜSTÜNDE değil, başlık satırında: dar ekranda yatay kayan kodu örtmez.
 */
export function CodeBlock({ code, label, className }: { code: string; label?: string; className?: string }) {
  return (
    <div className="overflow-hidden rounded-md border bg-secondary">
      <div className="flex items-center justify-between gap-2 border-b py-1 pr-1 pl-3">
        <span className="text-xs text-muted-foreground">{label}</span>
        <CopyButton value={code} />
      </div>
      <pre
        className={cn("overflow-x-auto p-3 font-mono text-[13px] leading-[1.5]", className)}
        translate="no"
        aria-label={label}
        tabIndex={0}
      >
        <code>{code}</code>
      </pre>
    </div>
  )
}
