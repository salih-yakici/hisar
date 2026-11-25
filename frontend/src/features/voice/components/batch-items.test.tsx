import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { stubApi } from "@/test/app-router"
import { BatchItems } from "./batch-items"
import type { BatchItem, BatchTranscript } from "../types"

const ITEM: BatchItem = {
  id: "i-1",
  filename: "gorusme.wav",
  status: "done",
  size: 1000,
  duration_s: 75,
  error_code: null,
  processed_at: null,
  sentiment: null,
  summary: "Müşteri faturasını sordu.",
  topics: [],
  answers: [],
  truncated: false,
}

const TRANSCRIPT_PATH = "/voice/batches/b-1/items/i-1/transcript"

async function openTranscript(transcript: BatchTranscript) {
  stubApi({ [TRANSCRIPT_PATH]: transcript })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <BatchItems batchId="b-1" items={[ITEM]} />
    </QueryClientProvider>
  )
  await userEvent.click(screen.getByRole("button", { name: "Cevaplar ve transkript" }))
}

afterEach(() => vi.unstubAllGlobals())

describe("BatchItems › transkript (BK adım 18)", () => {
  it("süre ve bölümler null iken düz metin çizilir", async () => {
    await openTranscript({ text: "Merhaba, faturamı soracaktım.", duration: null, segments: null })
    const text = await screen.findByText("Merhaba, faturamı soracaktım.")
    expect(text.tagName).toBe("P") // zamanlı liste değil, düz paragraf
  })

  it("anahtarlar hiç yokken de düz metin çizilir", async () => {
    await openTranscript({ text: "Kısa kayıt." })
    expect(await screen.findByText("Kısa kayıt.")).toBeInTheDocument()
  })

  it("boş metin ve null bölümlerde konuşma yok iletisi", async () => {
    await openTranscript({ text: "", duration: null, segments: null })
    expect(await screen.findByText("Konuşma algılanmadı.")).toBeInTheDocument()
  })

  it("bölümler varsa zamanlı liste çizilir", async () => {
    await openTranscript({
      text: "Merhaba. Faturam yüksek.",
      duration: 70,
      segments: [
        { id: 0, start: 0, end: 2, text: " Merhaba." },
        { id: 1, start: 65, end: 70, text: " Faturam yüksek." },
      ],
    })
    const second = (await screen.findByText("Faturam yüksek.")).closest("li")
    if (!second) throw new Error("bölüm satırı yok")
    expect(within(second).getByText("1:05")).toBeInTheDocument()
  })
})
