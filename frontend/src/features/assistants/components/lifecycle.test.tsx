import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import type { ComponentProps } from "react"
import { afterEach, describe, expect, it, vi } from "vitest"

import type { Assistant } from "../types"
import { LifecycleStrip } from "@/features/assistants/components/lifecycle-strip"

const ASSISTANT = {
  id: "a1",
  slug: "ik",
  name: "İK",
  published_version: 2,
  published_at: "2026-11-01T10:00:00Z",
  test_version: 3,
  has_unpublished_changes: true,
} as unknown as Assistant

type StripProps = ComponentProps<typeof LifecycleStrip>

function wrap(props: Pick<StripProps, "canManage" | "canPublish"> & Partial<StripProps>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify({ has_changes: true, can_publish: true, rules: [], skill_updates: [] }), {
          status: 200,
          headers: { "content-type": "application/json" },
        })
      )
    )
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <LifecycleStrip assistant={ASSISTANT} formDirty={false} saving={false} onSave={() => {}} {...props} />
    </QueryClientProvider>
  )
}

afterEach(() => vi.unstubAllGlobals())

const button = (name: string) => screen.queryByRole("button", { name })
const KEEP = "Taslağı kaydet"
const PUBLISHING = ["Yayınla", "Teste yayınla", "Üretime al"]

describe("yaşam döngüsü şeridi › kim hangi düğmeyi görür (YT3 K8, TPD)", () => {
  it.each([
    { who: "düzenler ve yayınlar", canManage: true, canPublish: true },
    { who: "yalnız düzenler", canManage: true, canPublish: false },
    { who: "yalnız yayınlar", canManage: false, canPublish: true },
    { who: "yalnız görür", canManage: false, canPublish: false },
  ])("$who", ({ canManage, canPublish }) => {
    wrap({ canManage, canPublish })
    expect(screen.getByText("Yayında: v2")).toBeInTheDocument()
    expect(button(KEEP) !== null).toBe(canManage)
    for (const name of PUBLISHING) expect(button(name) !== null).toBe(canPublish)
  })
})

describe("yaşam döngüsü şeridi › kaydet ve yayınla (TPD)", () => {
  const both = { canManage: true, canPublish: true }

  it("temizken kaydet kapalı, yayın açık", () => {
    wrap(both)
    expect(button(KEEP)).toBeDisabled()
    expect(button("Yayınla")).toBeEnabled()
    expect(button("Teste yayınla")).toBeEnabled()
    expect(screen.getByText("Taslak kayıtlı.")).toBeInTheDocument()
    expect(screen.getByText("Yayınlanmamış değişiklik var")).toBeInTheDocument()
  })

  it("kirliyken kaydet açık, yayın kapalı; değişiklik duyurulur", async () => {
    const onSave = vi.fn()
    wrap({ ...both, formDirty: true, onSave })
    expect(button("Yayınla")).toBeDisabled()
    expect(button("Teste yayınla")).toBeDisabled()
    expect(screen.getByText("Kaydedilmemiş değişiklik var.").closest("[aria-live=polite]")).not.toBeNull()
    await userEvent.click(screen.getByRole("button", { name: KEEP }))
    expect(onSave).toHaveBeenCalledTimes(1)
  })

  it("kaydederken düğme kapalı ve “Kaydediliyor…”; hata şeritte", () => {
    wrap({ ...both, formDirty: true, saving: true, saveError: "Kaydedilemedi." })
    expect(button("Kaydediliyor…")).toBeDisabled()
    expect(screen.getByRole("alert")).toHaveTextContent("Kaydedilemedi.")
  })

  it("değişiklik geri alınınca (form temiz) eski kayıt hatası görünmez", () => {
    wrap({ ...both, saveError: "Kaydedilemedi." })
    expect(screen.queryByRole("alert")).toBeNull()
  })
})
