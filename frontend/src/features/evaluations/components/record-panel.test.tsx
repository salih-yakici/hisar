/** Kayıt paneli (DAK): kayıt gerçek sistemden okur; bunu soru yazılmadan önce söyler. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { expect, it, vi } from "vitest"

import { RecordPanel } from "./record-panel"

it("okuma işlemlerinin gerçek sistemde çalıştığını söyler", () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RecordPanel assistantId="a1" onAdd={vi.fn()} />
    </QueryClientProvider>
  )
  expect(screen.getByRole("region", { name: "Bağlı sistemden kaydet" })).toHaveTextContent(
    "Okuma işlemleri gerçek sistemde çalışır."
  )
})
