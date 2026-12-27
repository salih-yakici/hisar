/** Sesli görüşme küresi: görüşme durumundan küre durumu; görüşme başlamadan küre yok, başlayınca var. */
import { render } from "@testing-library/react"
import { createRef } from "react"
import { describe, expect, it, vi } from "vitest"

import type { VoiceCall } from "./use-voice-call"
import { VoiceCallView } from "./voice-call-view"
import { VoiceOrb } from "./voice-orb"

type Levels = VoiceCall["levels"]["current"]

function call(over: Partial<VoiceCall>): VoiceCall {
  const levels = createRef<Levels>() as { current: Levels }
  levels.current = { user: 0, bot: 0 }
  return {
    phase: "idle",
    speaker: "none",
    lines: [],
    metrics: {},
    interruptions: 0,
    error: null,
    levels,
    start: vi.fn(),
    end: vi.fn(),
    reset: vi.fn(),
    ...over,
  }
}

describe("sesli görüşme küresi", () => {
  it("durum: bağlanıyor, bekliyor, dinliyor, konuşuyor, bitti", () => {
    const state = (over: Pick<VoiceCall, "phase" | "speaker">) => {
      const { container, unmount } = render(<VoiceOrb call={call(over)} />)
      const value = container.querySelector(".voice-orb")?.getAttribute("data-state")
      unmount()
      return value
    }
    expect(state({ phase: "idle", speaker: "none" })).toBe("idle")
    expect(state({ phase: "connecting", speaker: "none" })).toBe("connecting")
    expect(state({ phase: "live", speaker: "none" })).toBe("waiting")
    expect(state({ phase: "live", speaker: "user" })).toBe("listening")
    expect(state({ phase: "live", speaker: "bot" })).toBe("speaking")
    expect(state({ phase: "ended", speaker: "none" })).toBe("ended")
  })

  it("görüşme başlamadan küre yok; başlayınca durumuyla görünür", () => {
    const { container, rerender } = render(<VoiceCallView call={call({})} />)
    expect(container.querySelector(".voice-orb")).toBeNull()
    rerender(<VoiceCallView call={call({ phase: "live", speaker: "bot" })} />)
    expect(container.querySelector(".voice-orb")?.getAttribute("data-state")).toBe("speaking")
  })
})
