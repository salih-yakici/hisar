import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, describe, expect, it, vi } from "vitest"

import { apiError, stubApi } from "@/test/app-router"
import { SttPanel } from "./stt-panel"
import { TtsPanel } from "./tts-panel"

const MODELS = [
  { role: "tts", name: "hisar-voxcpm2", kind: "speech" },
  { role: "stt", name: "hisar-whisper-large-v3-turbo", kind: "transcription" },
]

async function openCode(panel: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}>{panel}</QueryClientProvider>)
  await userEvent.click(screen.getByRole("button", { name: "Kodu göster" }))
  return screen.findByRole("dialog")
}

afterEach(() => vi.unstubAllGlobals())

describe("Ses stüdyosu › Kodu göster (MH)", () => {
  it("seslendirmede sunucunun verdiği gerçek ad, üç dil sekmesi", async () => {
    stubApi({ "/playground/models": MODELS })
    await openCode(<TtsPanel voices={[]} />)
    expect(await screen.findByText(/"model": "hisar-voxcpm2"/)).toBeInTheDocument()
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["curl", "Python", "TypeScript"])
    expect(document.querySelector('pre[aria-label="Terminal"]')).not.toHaveTextContent('"tts"')
  })

  it("ses tanımada gerçek ad", async () => {
    stubApi({ "/playground/models": MODELS })
    await openCode(<SttPanel />)
    expect(await screen.findByText(/-F model='hisar-whisper-large-v3-turbo'/)).toBeInTheDocument()
  })

  it("ad görülemiyorsa (izin yok) yer tutucu", async () => {
    stubApi({ "/playground/models": apiError(403, "forbidden") })
    await openCode(<TtsPanel voices={[]} />)
    expect(document.querySelector('pre[aria-label="Terminal"]')).toHaveTextContent('"model": "<model>"')
  })
})
