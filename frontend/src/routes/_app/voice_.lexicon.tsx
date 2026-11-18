import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { LexiconPanel } from "@/features/voice/components/lexicon-panel"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/voice_/lexicon")({ component: LexiconPage })

function LexiconPage() {
  const { t } = useTranslation()
  const me = useMe()
  // Arayüz kolaylığı; yetkiyi backend denetler (owner/admin yazar)
  const canManage = can(me, "voice.lexicon.manage")
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Ses sözlüğü")}
        description={t("Kurumunun kelimeleri bir kez tanımlanır; seslendirmede ve yazıya dökmede her yerde geçerli.")}
      />
      <LexiconPanel canManage={canManage} />
    </div>
  )
}
