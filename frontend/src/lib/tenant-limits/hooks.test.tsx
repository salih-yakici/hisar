import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { renderHook, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { TENANT_LIMITS_DEFAULT } from "./defaults"
import { useGroupLimits, useTenantLimits } from "./hooks"

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    {children}
  </QueryClientProvider>
)

describe("useTenantLimits (DZ5 adım 1)", () => {
  afterEach(() => vi.unstubAllGlobals())

  it("yüklenmeden önerilen varsayılan, yüklenince kurumun değeri", async () => {
    const limits = { ...TENANT_LIMITS_DEFAULT, tools_per_assistant: 2, group_depth_max: 3 }
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ limits }), { status: 200, headers: { "Content-Type": "application/json" } })
        )
      )
    )
    const { result } = renderHook(() => ({ all: useTenantLimits(), groups: useGroupLimits() }), { wrapper })
    expect(result.current.all).toBe(TENANT_LIMITS_DEFAULT)
    await waitFor(() => expect(result.current.all.tools_per_assistant).toBe(2))
    expect(result.current.groups).toEqual({ resourceGroupsMax: 20, groupDepthMax: 3 })
  })
})
