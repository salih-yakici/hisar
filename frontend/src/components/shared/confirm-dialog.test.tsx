import { useState } from "react"
import { useMutation, QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api-error"

import { ConfirmDialog } from "./confirm-dialog"

function Harness({ run }: { run: () => Promise<void> }) {
  const remove = useMutation({ mutationFn: run })
  return (
    <ConfirmDialog
      title="Silinsin mi?"
      description="Geri alınamaz."
      confirmLabel="Sil"
      pendingLabel="Siliniyor…"
      mutation={remove}
      onConfirm={(close) => remove.mutate(undefined, { onSuccess: close })}
      trigger={<Button>Aç</Button>}
    />
  )
}

const renderHarness = (run: () => Promise<void>) =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { mutations: { retry: false } } })}>
      <Harness run={run} />
    </QueryClientProvider>
  )

describe("ConfirmDialog", () => {
  it("istek sürerken Esc kapatmaz; başarıda kapanır", async () => {
    let finish: () => void = () => {}
    renderHarness(() => new Promise<void>((r) => (finish = r)))
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Aç" }))
    await user.click(screen.getByRole("button", { name: "Sil" }))
    expect(await screen.findByRole("button", { name: "Siliniyor…" })).toBeDisabled()
    await user.keyboard("{Escape}")
    expect(screen.getByRole("alertdialog")).toBeInTheDocument()
    finish()
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument())
  })

  it("hata diyalogda görünür; yeniden açılınca temiz", async () => {
    renderHarness(() => Promise.reject(new ApiError(403, "forbidden", "x")))
    const user = userEvent.setup()
    await user.click(screen.getByRole("button", { name: "Aç" }))
    await user.click(screen.getByRole("button", { name: "Sil" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("yetkin yok")
    await user.click(screen.getByRole("button", { name: "Vazgeç" }))
    await user.click(screen.getByRole("button", { name: "Aç" }))
    expect(screen.getByRole("alertdialog")).toBeInTheDocument()
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })

  it("denetimli kullanımda (trigger yok) kapanınca odak açan düğmeye döner", async () => {
    function Controlled() {
      const [open, setOpen] = useState(false)
      return (
        <>
          <Button onClick={() => setOpen(true)}>Ayrıl</Button>
          <ConfirmDialog
            open={open}
            onOpenChange={setOpen}
            title="Ayrılsın mı?"
            confirmLabel="Evet"
            pendingLabel="…"
            onConfirm={(close) => close()}
          />
        </>
      )
    }
    render(<Controlled />)
    await userEvent.click(screen.getByRole("button", { name: "Ayrıl" }))
    expect(await screen.findByRole("button", { name: "Vazgeç" })).toHaveFocus()
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(screen.getByRole("button", { name: "Ayrıl" })).toHaveFocus())
  })

  it.each([true, false])("trigger'lı: kapanınca odak tetikleyicide (tıklama odak veriyor: %s)", async (focuses) => {
    renderHarness(() => Promise.resolve())
    const opener = screen.getByRole("button", { name: "Aç" })
    if (focuses) opener.focus()
    // Safari tıklanan düğmeye odak vermez: `fireEvent.click` odağı body'de bırakır
    else expect(document.body).toHaveFocus()
    fireEvent.click(opener)
    expect(await screen.findByRole("button", { name: "Vazgeç" })).toHaveFocus()
    await userEvent.keyboard("{Escape}")
    await waitFor(() => expect(opener).toHaveFocus())
  })
})
