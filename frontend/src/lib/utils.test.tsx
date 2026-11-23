import { readFileSync } from "node:fs"
import { join } from "node:path"

import { render, screen } from "@testing-library/react"
import { cn } from "cn"
import { describe, expect, it } from "vitest"

import { Button } from "@/components/ui/button"

/** `index.css @theme` bloğundaki yazı tokenleri (`--text-<ad>:`; `--text-<ad>--line-height` eşi değil). */
function themeTextTokens(): string[] {
  const css = readFileSync(join(import.meta.dirname, "../index.css"), "utf8")
  const theme = css.match(/@theme[^{]*\{([\s\S]*?)\n\}/)?.[1] ?? ""
  return [...theme.matchAll(/--text-([a-z0-9-]+?):/g)].map((m) => m[1]).filter((n) => !n.includes("--"))
}

describe('yapılandırılmış cn ("cn" takma adı, DZ5 adım 0)', () => {
  it("yazı tokeni renk sınıfıyla birlikte kalır", () => {
    expect(cn("text-label", "text-muted-foreground")).toBe("text-label text-muted-foreground")
  })

  it("yazı tokeni başka boyut sınıfıyla çakışınca sonraki kazanır", () => {
    expect(cn("text-sm", "text-label")).toBe("text-label")
    expect(cn("text-[13px]", "text-card-title")).toBe("text-card-title")
  })

  it("ui bileşenindeki keyfi boyut çağıranın tokeniyle düşer", () => {
    render(
      <Button size="sm" className="text-label">
        Kaydet
      </Button>
    )
    const cls = screen.getByRole("button", { name: "Kaydet" }).className
    expect(cls).toContain("text-label")
    expect(cls).not.toContain("text-[13px]")
  })

  it("index.css @theme'deki her yazı tokeni font-size grubunda", () => {
    const missing = themeTextTokens().filter((name) => cn("text-sm", `text-${name}`) !== `text-${name}`)
    expect(missing).toEqual([])
  })
})
