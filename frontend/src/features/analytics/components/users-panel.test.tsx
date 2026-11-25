import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { roleValues } from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { ROLE_INFO } from "@/lib/roles"
import type { UserUsage, UsersUsage } from "../types"
import { UsersPanel } from "./users-panel"

const ROLES = nonNullValues(roleValues)

const user = (role: string, i: number): UserUsage => ({
  user_id: `00000000-0000-0000-0000-00000000000${i}`,
  email: `${role}@kurum.test`,
  role,
  runs: 1,
  prompt_tokens: 10,
  completion_tokens: 10,
  tokens: 20,
  spend: 0,
  errors: 0,
  assistants: 1,
  month_tokens: 20,
  last_at: null,
})

const USAGE: UsersUsage = {
  start: "2026-11-01",
  end: "2026-11-25",
  users: ROLES.map(user),
  members: ROLES.length,
  monthly_tokens: 0,
  warn_pct: 80,
}

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

afterEach(() => vi.unstubAllGlobals())

describe("Analitik › Kullanıcılar", () => {
  it("rol rozeti lib/roles.ts'ten: kullanıcılar sayfasıyla aynı etiket (ROLE_INFO)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(url.includes("/usage/users") ? json(200, USAGE) : new Promise<Response>(() => undefined))
      )
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <UsersPanel range="30d" />
      </QueryClientProvider>
    )
    for (const role of ROLES) {
      const row = (await screen.findByText(`${role}@kurum.test`)).closest("li")
      expect(row).toHaveTextContent(ROLE_INFO[role].label)
    }
  })
})
