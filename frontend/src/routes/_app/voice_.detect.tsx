import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { DetectPanel } from "@/features/voice/components/detect-panel"

export const Route = createFileRoute("/_app/voice_/detect")({ component: DetectPage })

function DetectPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Ses doğrulama")}
        description={t("Bir ses kaydının Fabreon'da, kurumunuzda üretilip üretilmediğine bak.")}
      />
      <DetectPanel />
    </div>
  )
}
