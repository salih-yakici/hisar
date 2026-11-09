/** Pipecat çerçeveleri: voice-agent'ın protobuf'uyla (pipecat frames_pb2) bayt bayt uyum. Örnekler Python'da üretildi. */
import { describe, expect, it } from "vitest"

import { decodeFrame, encodeAudio, encodeMessage } from "./frames"

const hex = (h: string) => Uint8Array.from(h.match(/../g)!.map((b) => parseInt(b, 16)))
const toHex = (b: Uint8Array) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("")

describe("Pipecat çerçeveleri", () => {
  it("sunucunun ses, ileti ve araya girme çerçevelerini çözer", () => {
    expect(decodeFrame(hex("120c1a040100ff7f2080f7022801"))).toEqual({
      kind: "audio",
      pcm: hex("0100ff7f"),
      sampleRate: 48000,
      channels: 1,
    })
    const msg = decodeFrame(
      hex(
        "224c0a4a7b226c6162656c223a22727476692d6169222c2274797065223a22626f742d7265616479222c226964223a2231222c2264617461223a7b2276657273696f6e223a22322e322e30227d7d"
      )
    )
    expect(msg).toEqual({
      kind: "message",
      message: { label: "rtvi-ai", type: "bot-ready", id: "1", data: { version: "2.2.0" } },
    })
    expect(decodeFrame(hex("2a050807120178"))).toEqual({ kind: "interruption" })
  })

  it("mikrofon parçasını ve RTVI iletisini Python'un okuduğu biçimde yazar", () => {
    // Python: Frame(audio=AudioRawFrame(audio=b"\x01\x00\xff\x7f", sample_rate=16000, num_channels=1))
    expect(toHex(encodeAudio(hex("0100ff7f").buffer as ArrayBuffer, 16000))).toBe("120b1a040100ff7f20807d2801")
    expect(decodeFrame(encodeMessage({ label: "rtvi-ai", type: "client-ready" }))).toEqual({
      kind: "message",
      message: { label: "rtvi-ai", type: "client-ready" },
    })
  })

  it("bozuk JSON görüşmeyi kesmez", () => {
    expect(decodeFrame(hex("22030a017b"))).toEqual({ kind: "other" })
  })
})
