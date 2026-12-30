/** Kişi başına bütçe satırları (KK): düzenlenebilir ve salt okunur görünüm, kayıttan sonra kutu, varsayılana dönüş. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { UserBudget } from "@/features/analytics/components/user-budget"
import { apiError, stubApi, type Routes } from "@/test/app-router"

const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
vi.mock("sonner", () => ({ toast }))

const TOKENS = "user_monthly_tokens"
const row = (key: string, value: number, over: object = {}) => ({
  key,
  value,
  default: 0,
  min: 0,
  max: 1000000,
  editable: true,
  set_by: null,
  ...over,
})

function renderBudget(routes: Routes) {
  const fetch = stubApi(routes)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <UserBudget />
    </QueryClientProvider>
  )
  return { ...view, fetch }
}
const tokensBox = () => screen.findByRole("spinbutton", { name: /^Kişi başına aylık token/ })

beforeEach(() => vi.clearAllMocks())
afterEach(() => vi.unstubAllGlobals())

describe("kişi başına bütçe", () => {
  it("satırda aralık yerine ipucu var; geçersiz ya da değişmemiş değer kaydedilmez", async () => {
    renderBudget({
      "/usage/limits": [row(TOKENS, 5000), row("user_budget_warn_pct", 80, { default: 80, min: 1, max: 100 })],
    })
    const box = await tokensBox()
    expect(box).toHaveAccessibleDescription(/Dolunca kişi yeni soru soramaz/)
    expect(screen.getByRole("spinbutton", { name: "Uyarı eşiği (%)" })).toHaveValue(80)
    expect(screen.queryByText(/aralık|varsayılan \d/)).toBeNull()

    const save = screen.getAllByRole("button", { name: "Kaydet" })[0]
    expect(save).toBeDisabled()
    await userEvent.clear(box)
    await userEvent.type(box, "1000001")
    expect(box).toBeInvalid()
    expect(save).toBeDisabled()
    await userEvent.clear(box)
    await userEvent.type(box, "0")
    expect(save).toBeEnabled()
  })

  it("salt okunur: token 0 iken Sınırsız, öteki satırda sayı; kutu ve düğme yok", async () => {
    renderBudget({
      "/usage/limits": [row(TOKENS, 0, { editable: false }), row("user_budget_warn_pct", 0, { editable: false })],
    })
    const [tokens, warn] = within(await screen.findByRole("list", { name: "Kişi başına bütçe" })).getAllByRole(
      "listitem"
    )
    expect(tokens).toHaveTextContent(/Sınırsız$/)
    expect(warn).toHaveTextContent(/0$/)
    expect(screen.queryByRole("spinbutton")).toBeNull()
    expect(screen.queryByRole("button")).toBeNull()
  })

  it("kaydedince bildirim çıkar, kutu sunucudan gelen değeri gösterir; varsayılana dönüş de öyle", async () => {
    let served = row(TOKENS, 5000)
    const { fetch } = renderBudget({
      "/usage/limits": () => [served],
      [`/usage/limits/${TOKENS}`]: () => ((served = row(TOKENS, 12000, { set_by: "tenant" })), {}),
      [`/usage/limits/${TOKENS}/reset`]: () => ((served = row(TOKENS, 0)), {}),
    })
    const box = await tokensBox()
    expect(screen.queryByRole("button", { name: "Varsayılana dön" })).toBeNull()
    await userEvent.clear(box)
    await userEvent.type(box, "12500")
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith("“Kişi başına aylık token” 12.500 oldu."))
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining(`/usage/limits/${TOKENS}`),
      expect.objectContaining({ method: "PUT", body: JSON.stringify({ value: 12500 }) })
    )
    expect(await tokensBox()).toHaveValue(12000)
    expect(screen.getByText("Kurum değiştirdi")).toBeInTheDocument()

    await userEvent.click(screen.getByRole("button", { name: "Varsayılana dön" }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith("“Kişi başına aylık token” varsayılana döndü."))
    expect(await tokensBox()).toHaveValue(0)
    expect(screen.queryByText("Kurum değiştirdi")).toBeNull()
  })

  it("kayıt hatası bildirilir, yazılan değer kutuda kalır; operatörün değerinde geri dönüş yok", async () => {
    renderBudget({
      "/usage/limits": [row(TOKENS, 5000, { set_by: "operator" })],
      [`/usage/limits/${TOKENS}`]: apiError(403, "forbidden"),
    })
    const box = await tokensBox()
    expect(screen.getByText("Operatör ayarladı")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Varsayılana dön" })).toBeNull()
    await userEvent.clear(box)
    await userEvent.type(box, "7000")
    await userEvent.click(screen.getByRole("button", { name: "Kaydet" }))
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(expect.stringContaining("yetkin yok")))
    expect(await tokensBox()).toHaveValue(7000)
  })

  it("yüklenirken ve okunamazsa bütçe satırları görünmez", async () => {
    const { container, fetch } = renderBudget({ "/usage/limits": apiError(403, "forbidden") })
    expect(container).toBeEmptyDOMElement()
    await waitFor(() => expect(fetch).toHaveBeenCalled())
    await new Promise((r) => setTimeout(r))
    expect(container).toBeEmptyDOMElement()
  })
})
