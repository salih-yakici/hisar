/** Sesli görüşme küresi: görüşme durumundan küre durumu; görüşme başlamadan küre yok, başlayınca var. */
import { render } from "@testing-library/react"
import { createRef } from "react"
import { describe, expect, it, vi } from "vitest"

import type { VoiceCall, VoiceLevels } from "./use-voice-call"
import { VoiceCallView } from "./voice-call-view"
import { orbState } from "./voice-orb"

function call(over: Partial<VoiceCall>): VoiceCall {
  const levels = createRef<VoiceLevels>() as { current: VoiceLevels }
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
    ...over,
  }
}

describe("sesli görüşme küresi", () => {
  it("durum: bağlanıyor, bekliyor, dinliyor, konuşuyor, bitti", () => {
    expect(orbState({ phase: "idle", speaker: "none" })).toBe("idle")
    expect(orbState({ phase: "connecting", speaker: "none" })).toBe("connecting")
    expect(orbState({ phase: "live", speaker: "none" })).toBe("waiting")
    expect(orbState({ phase: "live", speaker: "user" })).toBe("listening")
    expect(orbState({ phase: "live", speaker: "bot" })).toBe("speaking")
    expect(orbState({ phase: "ended", speaker: "none" })).toBe("ended")
  })

  it("görüşme başlamadan küre yok; başlayınca durumuyla görünür", () => {
    const { container, rerender } = render(<VoiceCallView call={call({})} />)
    expect(container.querySelector(".voice-orb")).toBeNull()
    rerender(<VoiceCallView call={call({ phase: "live", speaker: "bot" })} />)
    expect(container.querySelector(".voice-orb")?.getAttribute("data-state")).toBe("speaking")
  })
})
