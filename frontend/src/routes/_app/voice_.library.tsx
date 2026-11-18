import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { VoiceLibraryPanel } from "@/features/voice/components/voice-library-panel"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/voice_/library")({ component: LibraryPage })

function LibraryPage() {
  const { t } = useTranslation()
  const me = useMe()
  // Arayüz kolaylığı; yetkiyi backend denetler (owner/admin yazar, onaylayan oluşturandan farklı)
  const canManage = can(me, "voice.library.manage")
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Ses kütüphanesi")}
        description={t("Kurumunun kendi sesleri: sahibinin rızası ve iki yönetici onayıyla.")}
      />
      <VoiceLibraryPanel canManage={canManage} />
    </div>
  )
}
