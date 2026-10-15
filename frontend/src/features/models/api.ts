/** Model playground'u (docs/03 › Playground): düz model çağrısı — doküman ve araç yok. Model kataloğu ortak
 * katmanda (`lib/models`). */
import { api } from "@/lib/api-client"
import { streamChat } from "@/lib/chat/api"
import type { ChatMessageIn, ChatProgress, ChatReply } from "@/lib/chat/types"
import type { PlaygroundModel } from "@/lib/models/api"

type Progress = { onProgress?: (p: ChatProgress) => void }

/** Playground'da düz model: doküman ve araç yok (docs/03 › Playground). */
export const playgroundChat = ({
  onProgress,
  ...body
}: {
  model: PlaygroundModel
  system_prompt?: string
  temperature: number
  messages: ChatMessageIn[]
} & Progress) =>
  onProgress ? streamChat("/playground/chat/stream", body, onProgress) : api.post<ChatReply>("/playground/chat", body)
