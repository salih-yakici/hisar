/** Kayıt paneli (DAK): kayıt gerçek sistemden okur; bunu soru yazılmadan önce söyler. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, cleanup, render, screen } from "@testing-library/react"
import { expect, it, vi } from "vitest"

import { setLanguage } from "@/lib/i18n"
import { RecordPanel } from "./record-panel"

const panel = (browser?: boolean) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RecordPanel assistantId="a1" onAdd={vi.fn()} browser={browser} />
    </QueryClientProvider>
  )
const BROWSER = "Tarayıcı kullanan soruların yanıtını elle yazman gerekir."

it("okuma işlemlerinin gerçek sistemde çalıştığını söyler", () => {
  panel()
  expect(screen.getByRole("region", { name: "Bağlı sistemden kaydet" })).toHaveTextContent(
    "Okuma işlemleri gerçek sistemde çalışır."
  )
})

it("tarayıcı kullanan asistanda yanıtın elle yazılacağını söyler; kullanmayanda söylemez (IAK)", async () => {
  panel()
  expect(screen.queryByText(BROWSER)).toBeNull()
  cleanup()
  panel(true)
  expect(screen.getByText(BROWSER)).toBeInTheDocument()
  await act(() => setLanguage("en"))
  expect(
    screen.getByText("For questions that use the browser, you need to write the reply by hand.")
  ).toBeInTheDocument()
  await act(() => setLanguage("tr"))
})
