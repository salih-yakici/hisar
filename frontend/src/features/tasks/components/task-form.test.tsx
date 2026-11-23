import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { Dialog, DialogContent } from "@/components/ui/dialog"
import { TaskForm } from "./task-form"

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
}

/** GET uçları sabit; kaydetme verilen yanıtla döner (gövde kaydedilir). */
function stubApi(write: () => Response) {
  const bodies: Record<string, unknown>[] = []
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (init?.method === "POST" || init?.method === "PUT") {
        bodies.push(JSON.parse(String(init.body)) as Record<string, unknown>)
        return Promise.resolve(write())
      }
      if (url.endsWith("/assistants"))
        return Promise.resolve(json(200, [{ id: "a-1", name: "Raporcu", published_version: 1 }]))
      if (url.endsWith("/tasks/limits")) return Promise.resolve(json(200, { limits: [] }))
      if (url.endsWith("/tenants/me")) return Promise.resolve(json(200, {}))
      return Promise.resolve(json(200, []))
    })
  )
  return bodies
}

function renderForm(onDone = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Dialog open>
        <DialogContent>
          <TaskForm onDone={onDone} />
        </DialogContent>
      </Dialog>
    </QueryClientProvider>
  )
  return onDone
}

async function fill() {
  await userEvent.type(screen.getByLabelText("Görev adı"), "Sabah özeti")
  await userEvent.selectOptions(
    screen.getByLabelText("Asistan"),
    await screen.findByRole("option", { name: "Raporcu" })
  )
  await userEvent.type(screen.getByLabelText("Görevin işi"), "Açık kartları özetle")
}

// Switch (Base UI) boyutu ResizeObserver ile izler; jsdom'da yok
beforeEach(() =>
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  )
)
afterEach(() => vi.unstubAllGlobals())

describe("TaskForm › form doğrulaması", () => {
  it("ad en az iki karakter, asistan ve görev metni dolu olmadan oluşturulmaz", async () => {
    const bodies = stubApi(() => json(201, {}))
    renderForm()
    const submit = screen.getByRole("button", { name: "Görevi oluştur" })
    expect(submit).toBeDisabled()
    await fill()
    expect(submit).toBeEnabled()
    fireEvent.change(screen.getByLabelText("Görev adı"), { target: { value: "S" } })
    expect(submit).toBeDisabled()
    fireEvent.change(screen.getByLabelText("Görev adı"), { target: { value: "x".repeat(81) } })
    expect(submit).toBeDisabled()
    expect(bodies).toHaveLength(0)
  })

  it("geçersiz cron'da sunucu hatası cron alanının altında; gövde formdan", async () => {
    const bodies = stubApi(() =>
      json(422, { error: { code: "task_schedule_invalid", message: "raw english", request_id: "r-1" } })
    )
    const onDone = renderForm()
    await fill()
    await userEvent.selectOptions(screen.getByLabelText("Ne zaman çalışsın"), "custom")
    const cron = screen.getByLabelText("Cron ifadesi")
    expect(cron).toHaveValue("30 8 * * 1-5")
    await userEvent.clear(cron)
    await userEvent.type(cron, "* * * * *")
    await userEvent.click(screen.getByRole("button", { name: "Görevi oluştur" }))
    expect(await screen.findByText(/Zamanlama geçersiz ya da saatte birden sık/)).toBeInTheDocument()
    expect(cron).toHaveAttribute("aria-invalid", "true")
    expect(bodies[0]).toMatchObject({
      name: "Sabah özeti",
      assistant_id: "a-1",
      instructions: "Açık kartları özetle",
      cron: "* * * * *",
      notify: "failure",
      level: 0,
      email_result: false,
    })
    expect(onDone).not.toHaveBeenCalled()
  })
})
