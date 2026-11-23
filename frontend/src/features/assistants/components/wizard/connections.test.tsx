import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useForm } from "react-hook-form"
import { describe, expect, it, vi } from "vitest"

import { ApiError } from "@/lib/api-error"

import { McpPicker } from "@/features/assistants/components/wizard/mcp-picker"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

vi.mock("../../hooks/use-assistants", () => ({
  useMcpConnections: () => ({
    isPending: false,
    isError: true,
    error: new ApiError(403, "forbidden", null),
    data: undefined,
  }),
}))

function Harness() {
  const form = useForm({ defaultValues: { mcp: [] as string[] } }) as unknown as Form
  return <McpPicker form={form} />
}

describe("sihirbaz bağlantı listesi", () => {
  it("sorgu hatasında 'bağlantın yok' metni değil hata görünür (hata ≠ boş)", async () => {
    render(<Harness />)
    await userEvent.setup().click(screen.getByRole("button", { name: /Bağlı sistemler/ }))
    expect(screen.getByRole("alert")).toHaveTextContent("Bu işlem için yetkin yok")
    expect(screen.queryByText(/Onaylı bir MCP bağlantın yok/)).not.toBeInTheDocument()
  })
})
