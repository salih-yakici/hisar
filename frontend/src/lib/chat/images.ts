/** Sohbette resim (GR): hedefin modeli görüyor mu ve kurum anahtarı → ek düğmesinin resim kararı. Asıl yaptırım
 * sunucuda (agent-service, harness); bu yalnızca seçici ve çipteki uyarı. */
import type { ChatImageBlock } from "@/components/shared/chat/conversation-types"
import type { PlaygroundModel } from "@/lib/models/api"
import { useAvailableModels } from "@/lib/models/hooks"
import { useImageInputAllowed } from "@/lib/tenant-limits/hooks"

export type ChatImages = "allowed" | ChatImageBlock

/** Önce hedefin görmesi (kurum açsa da okuyamaz), sonra kurum anahtarı. Bilinmeyen (`null`, koleksiyon) görmez. */
export function chatImages(sees: boolean | null | undefined, tenantAllowed: boolean): ChatImages {
  if (!sees) return "image_input_unsupported"
  return tenantAllowed ? "allowed" : "image_input_not_allowed"
}

/** Denenen modelle (Playground denemesi): görmesi `GET /models` `vision`, kurum anahtarı
 * `limits.image_input_allowed` (`useImageInputAllowed`). Model listesi yüklenene kadar görmez. */
export function useModelChatImages(model: PlaygroundModel): ChatImages {
  const sees = !!useAvailableModels().find((m) => m.role === model)?.vision
  return chatImages(sees, useImageInputAllowed())
}
