/** Doküman yükleme alanı: dosyalar sırayla, satır başına durum; başarılı satır kalkar, hatalı satır kalır. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, expect, it, vi } from "vitest"

import { ApiError } from "@/lib/api-error"
import { UploadArea } from "./upload-area"

const upload = vi.hoisted(() => vi.fn())
vi.mock("@/lib/api-client", async (original) => ({ ...(await original<object>()), apiUpload: upload }))

afterEach(() => {
  vi.useRealTimers()
  vi.clearAllMocks()
})

it("sırayla yükler; biten satır süre dolunca kalkar, türü ya da yanıtı hatalı olan kalır", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const settle: { ok: (v: unknown) => void; fail: (e: unknown) => void }[] = []
  upload.mockImplementation(() => new Promise((ok, fail) => settle.push({ ok, fail })))
  const { container } = render(
    <QueryClientProvider client={new QueryClient()}>
      <UploadArea collectionId="c1" />
    </QueryClientProvider>
  )
  const input = container.querySelector("input")
  if (!input) throw new Error("dosya alanı yok")
  fireEvent.change(input, { target: { files: ["bir.pdf", "iki.pdf", "resim.exe"].map((n) => new File(["x"], n)) } })

  expect(await screen.findByText("Yükleniyor…")).toBeInTheDocument()
  expect(screen.getByText("Bekliyor")).toBeInTheDocument()
  expect(screen.getByText("Yüklenemedi")).toBeInTheDocument()
  expect(upload.mock.calls.map((c) => [c[0], c[1].name])).toEqual([["/collections/c1/documents", "bir.pdf"]])

  await act(async () => settle[0].ok({ document: { id: "d1" }, unchanged: false, replaced: false }))
  await waitFor(() => expect(upload).toHaveBeenCalledTimes(2))
  expect(screen.getByText("Yüklendi")).toBeInTheDocument()
  await act(async () => settle[1].fail(new ApiError(429, "rate_limited", null)))
  await waitFor(() => expect(screen.getAllByText("Yüklenemedi")).toHaveLength(2))

  await act(() => vi.advanceTimersByTimeAsync(4000))
  expect(screen.queryByText("bir.pdf")).toBeNull()
  expect(screen.getByText("iki.pdf")).toBeInTheDocument()
  expect(screen.getByText("resim.exe")).toBeInTheDocument()
})
