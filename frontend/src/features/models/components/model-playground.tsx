/** Model playground'u (docs/03 › Playground): düz model, dokümansız ve araçsız. */
import { useState } from "react"
import type { ReactNode } from "react"
import { CpuIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { ChatConversation } from "@/components/shared/chat/chat-conversation"
import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Textarea } from "@/components/ui/textarea"
import type { ChatMessageIn, ChatProgress } from "@/lib/chat/types"
import { k } from "@/lib/i18n"
import type { PlaygroundModel } from "@/lib/models/api"
import { usePlaygroundChat } from "@/features/models/hooks"
import { useModelLabel } from "@/lib/models/hooks"
import { ModelSelect, TemperatureRange, CodeDialog } from "@/components/shared/playground/controls"
import { PlaygroundLayout } from "@/components/shared/playground/layout"

const MODEL_EXAMPLES = [
  k("Bir müşteri şikâyetine nazik bir yanıt taslağı yaz."),
  k("KVKK'yı iki cümleyle anlat."),
  k("Toplantı notlarını üç maddede özetlemek için bir şablon öner."),
] as const
export function ModelPlayground({ switcher }: { switcher: ReactNode }) {
  const modelLabel = useModelLabel()
  const [model, setModel] = useState<PlaygroundModel>("strong")
  const [temperature, setTemperature] = useState(0.7)
  const [system, setSystem] = useState("")
  const chat = usePlaygroundChat()
  const { t } = useTranslation()
  const send = (messages: ChatMessageIn[], onProgress?: (p: ChatProgress) => void) =>
    chat.mutateAsync({ model, temperature, messages, onProgress, ...(system.trim() ? { system_prompt: system } : {}) })
  return (
    <PlaygroundLayout
      settings={
        <>
          {switcher}
          <ModelSelect id="pg-m-model" value={model} onChange={setModel} />
          <TemperatureRange id="pg-m-temp" value={temperature} onChange={setTemperature} />
          <FormField
            id="pg-m-system"
            label={t("Talimat (isteğe bağlı)")}
            help={t("Sistem iletisi: modelin rolünü ve üslubunu belirler.")}
          >
            {(aria) => (
              <Textarea
                id="pg-m-system"
                {...aria}
                rows={5}
                maxLength={8000}
                value={system}
                onChange={(e) => setSystem(e.target.value)}
                placeholder={t("Örn. Sen kurumun müşteri hizmetleri asistanısın; kısa ve nazik yaz.")}
              />
            )}
          </FormField>
          <p className="border-t pt-4 text-xs text-muted-foreground">
            {t("Düz model dokümanlarına erişmez. Dokümanlara dayalı cevap için asistan seç.")}
          </p>
        </>
      }
      title={modelLabel(model)}
      art={
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <CpuIcon aria-hidden className="size-5" />
        </span>
      }
      badges={<StatusBadge tone="neutral">{t("Dokümansız")}</StatusBadge>}
      code={<CodeDialog target={{ kind: "model", model: modelLabel(model), temperature, systemPrompt: system }} />}
    >
      <ChatConversation
        label={t("Modeli dene")}
        send={send}
        showMeta
        pendingLabel={t("Model yazıyor…")}
        examples={MODEL_EXAMPLES.map((e) => t(e))}
        intro={t("Modelle doğrudan konuş. Talimat ve yaratıcılık ayarları bir sonraki iletiden itibaren geçerli.")}
      />
    </PlaygroundLayout>
  )
}
