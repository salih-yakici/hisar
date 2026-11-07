import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { VoiceStudio } from "@/features/voice/components/voice-studio"

export const Route = createFileRoute("/_app/voice")({ component: VoicePage })

function VoicePage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Ses Stüdyosu")}
        description={t("Metni seslendir, kaydı yazıya dök; aynı ayarlarla API'ye geç.")}
      />
      <VoiceStudio />
    </div>
  )
}
