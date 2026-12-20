/** Sohbette resim (GR): hedefin modeli görüyor mu ve kurum anahtarı → ek düğmesinin resim kararı. Asıl yaptırım
 * sunucuda (agent-service, harness); bu yalnızca seçici ve çipteki uyarı. */
import type { ChatImageBlock } from "@/components/shared/chat/conversation-types"

export type ChatImages = "allowed" | ChatImageBlock

/** Önce hedefin görmesi (kurum açsa da okuyamaz), sonra kurum anahtarı. Bilinmeyen (`null`, koleksiyon) görmez. */
export function chatImages(sees: boolean | null | undefined, tenantAllowed: boolean): ChatImages {
  if (!sees) return "image_input_unsupported"
  return tenantAllowed ? "allowed" : "image_input_not_allowed"
}
