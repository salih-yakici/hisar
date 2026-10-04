/** Portal sohbet yanıtının biçimi (portal-api ChatOut ile aynı; özellikler arası ortak tip). */
export interface ChatSourceRef {
  n: number
  document_id: string
  filename: string
  heading_path: string[]
  page_from: number | null
}

export interface ChatStepRef {
  tool: string
  arguments: Record<string, unknown>
  ok: boolean
}

export interface ChatReply {
  answer: string
  sources: ChatSourceRef[]
  steps: ChatStepRef[]
}

export interface ChatMessageIn {
  role: "user" | "assistant"
  content: string
}
