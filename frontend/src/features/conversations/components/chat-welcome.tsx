import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { GENERAL_ASSISTANT } from "@/lib/builtin-assistants"
import { useGeneralIdentity } from "@/lib/tenant-limits/hooks"

const HEADING = "text-2xl font-semibold md:text-display"

/** Boş sohbetin karşılaması: kurumun ad verdiği genel asistan kendini adıyla tanıtır (IKK), ötekilerde genel soru. */
export function ChatWelcome({ general }: { general: boolean }) {
  const { t } = useTranslation()
  const { given, avatar } = useGeneralIdentity()
  if (!general || !given) return <h2 className={HEADING}>{t("Merhaba, bugün ne yapalım?")}</h2>
  return (
    <div className="flex flex-col items-center gap-4">
      <AssistantAvatar avatar={avatar} seed={GENERAL_ASSISTANT} name={given} size="lg" className="size-16" />
      <div className="flex flex-col gap-1">
        <h2 className={HEADING}>{t("Merhaba, ben {{name}}", { name: given })}</h2>
        <p className="text-muted-foreground">{t("Sana nasıl yardım edebilirim?")}</p>
      </div>
    </div>
  )
}
