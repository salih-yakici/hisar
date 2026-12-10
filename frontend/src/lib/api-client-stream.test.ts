import { afterEach, describe, expect, it, vi } from "vitest"

import { apiStream, type StreamEvent } from "./api-client"
import { ApiError } from "./api-error"

function sseResponse(blocks: string[], init: ResponseInit = {}) {
  const stream = new ReadableStream({
    start(controller) {
      for (const b of blocks) controller.enqueue(new TextEncoder().encode(b))
      controller.close()
    },
  })
  return new Response(stream, { status: 200, headers: { "content-type": "text/event-stream" }, ...init })
}

afterEach(() => vi.restoreAllMocks())

describe("apiStream", () => {
  it("parçalanmış SSE bloklarını birleştirir, olayları sırayla iletir ve done gövdesini döner", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      sseResponse([
        'data: {"type":"step","tool":"search_documents","ok":true,"arguments":{}}\n\ndata: {"type":"del',
        'ta","text":"Mer"}\n\n',
        'data: {"type":"delta","text":"haba"}\n\ndata: {"type":"done","answer":"Merhaba","sources":[],"steps":[]}\n\n',
      ])
    )
    const seen: StreamEvent[] = []
    const reply = await apiStream<{ answer: string }>("/x/stream", {}, (e) => seen.push(e))
    expect(seen.map((e) => e.type)).toEqual(["step", "delta", "delta", "done"])
    expect(reply.answer).toBe("Merhaba")
    const [, init] = vi.mocked(fetch).mock.calls[0]
    expect((init?.headers as Record<string, string>)["X-Hisar-CSRF"]).toBe("1")
  })

  it("akış öncesi HTTP hatası ve akış ortası error olayı ApiError olur", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ error: { code: "rate_limited", message: "", request_id: "r1" } }), { status: 429 })
    )
    await expect(apiStream("/x", {}, () => {})).rejects.toMatchObject({ code: "rate_limited", status: 429 })
    vi.mocked(fetch).mockResolvedValueOnce(
      sseResponse([
        'data: {"type":"delta","text":"a"}\n\ndata: {"type":"error","code":"content_blocked","message":"x"}\n\n',
      ])
    )
    await expect(apiStream("/x", {}, () => {})).rejects.toBeInstanceOf(ApiError)
  })

  it("akış ortası error olayının iletisi ve ayrıntısı taşınır (KYR kurum metni)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      sseResponse([
        'data: {"type":"error","code":"content_blocked","message":"Yardımcı olamıyorum.","details":[{"field":"message","issue":"tenant"}]}\n\n',
      ])
    )
    await expect(apiStream("/x", {}, () => {})).rejects.toMatchObject({
      code: "content_blocked",
      serverMessage: "Yardımcı olamıyorum.",
      details: [{ field: "message", issue: "tenant" }],
    })
  })
})
