/** Sohbet akışı: portal-api SSE olaylarını arayüzün ChatProgress'ine çevirir. Akış sunucuda kapalıysa
 * (CHAT_STREAMING ya da asistanın `stream` ayarı) aynı uç tek parça döner — arayüz değişmez. */
import { apiStream, type StreamEvent } from "@/lib/api-client"
import type { ChatProgress, ChatReply } from "@/lib/chat"

export function streamChat(path: string, body: unknown, onProgress: (p: ChatProgress) => void): Promise<ChatReply> {
  return apiStream<ChatReply>(path, body, (e: StreamEvent) => {
    if (e.type === "delta") onProgress({ kind: "delta", text: e.text })
    else if (e.type === "step")
      onProgress({
        kind: "step",
        step: {
          tool: e.tool,
          ok: e.ok,
          arguments: e.arguments,
          error: e.error ?? null,
          pending: e.pending ?? false,
          message: e.message ?? null,
          count: e.count ?? null,
          empty: e.empty ?? false,
          dry_run: e.dry_run ?? false,
        },
      })
  })
}
