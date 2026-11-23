import type { ComponentProps, ReactNode } from "react"
import { cn } from "cn"

import { errorMessage } from "@/lib/errors"

type Tag = "p" | "div" | "span"

/**
 * Satır içi hata (docs/10 › Tasarım kuralları; S4: `role="alert"` yalnızca components/shared). `error` verilirse
 * kod çeviriyle (`errorMessage`), yoksa `children`; ikisi de yoksa hiçbir şey çizmez.
 */
export function InlineError({
  error,
  children,
  as: Tag = "p",
  className,
  ...props
}: { error?: unknown; children?: ReactNode; as?: Tag } & Omit<ComponentProps<"p">, "children">) {
  const content = children ?? (error ? errorMessage(error) : null)
  if (content === null || content === undefined || content === false) return null
  return (
    <Tag role="alert" className={cn("text-sm text-destructive", className)} {...props}>
      {content}
    </Tag>
  )
}
