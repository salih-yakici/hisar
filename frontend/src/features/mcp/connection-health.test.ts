import { describe, expect, it } from "vitest"

import type { McpConnection } from "@/features/mcp/types"
import { type Health, healthCounts, measuredText, reasonText } from "./connection-health"

const health = (status: Health["status"], more: Partial<Health> = {}): Health => ({
  status,
  reason: null,
  latency_ms: null,
  checked_at: null,
  source: null,
  ...more,
})
const connection = (h: Health | null, more: Partial<McpConnection> = {}): McpConnection => ({
  id: "c",
  slug: "c",
  name: "C",
  url: "https://a.example.test",
  kind: "mcp",
  catalog_slug: null,
  hosting: "on-prem",
  identity_mode: "tenant",
  status: "approved",
  provision_status: "ready",
  enabled_tools: [],
  created_at: "2026-12-20T09:00:00Z",
  review_note: null,
  reviewed_at: null,
  health: h,
  ...more,
})

describe("sağlık özeti", () => {
  it("onaylı ve kurum hesaplı bağlantıları sayar; bildirilmeyen durum denenmemiş", () => {
    expect(
      Object.fromEntries(
        healthCounts([
          connection(health("ok")),
          connection(health("unreachable")),
          connection(null),
          connection(health("ok"), { identity_mode: "user" }),
          connection(health("ok"), { status: "pending" }),
          connection(health("ok"), { provision_status: "failed" }),
        ])
      )
    ).toEqual({ ok: 1, unreachable: 1, unknown: 1 })
  })
})

describe("ölçüm ve neden metni", () => {
  it("ne zaman ve ne kadar sürede; ölçülmediyse boş", () => {
    const recent = new Date(Date.now() - 125_000).toISOString()
    expect(measuredText(health("ok", { checked_at: recent, latency_ms: 240 }))).toBe("2 dk. önce, 240 ms")
    expect(measuredText(health("slow", { checked_at: recent, latency_ms: 6100 }))).toBe("2 dk. önce, 6,1 sn")
    expect(measuredText(health("unknown"))).toBeNull()
  })

  it("bilinmeyen neden kodu ham gösterilmez", () => {
    expect(reasonText("timeout")).toBe("Sistem zamanında yanıt vermedi.")
    expect(reasonText("yeni_kod")).toBeNull()
  })
})
