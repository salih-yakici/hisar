import { useEffect } from "react"
import { useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { useMe } from "@/features/auth/hooks/use-me"
import { sessionOwnerOf } from "@/features/auth/session-owner"
import { useSetupState } from "@/features/tenant/hooks/use-tenant"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { SessionOwnerProvider } from "@/lib/session-state"
import { canSetUp } from "./access"
import { SetupFlow } from "./setup-flow"
import { SetupStage } from "./setup-stage"

export function SetupPage() {
  const { t } = useTranslation()
  const me = useMe()
  useDocumentTitle(t("Kurulum"))
  return (
    <SessionOwnerProvider owner={sessionOwnerOf(me)}>
      {canSetUp(me) ? <SetupFlow org={me.tenant?.name ?? ""} /> : <WaitingScreen />}
    </SessionOwnerProvider>
  )
}

/** Kurulumu yapamayan üye: yönetici bitirince Sohbet kendiliğinden açılır. */
function WaitingScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const state = useSetupState().data
  const finished = state !== undefined && state !== "pending"
  useEffect(() => {
    if (finished) void navigate({ to: "/chat", replace: true })
  }, [finished, navigate])
  return (
    <SetupStage view="waiting">
      <main id="content" className="setup-waiting">
        <h1 className="setup-heading">{t("Kurulum tamamlanmadı")}</h1>
        <p>{t("Kurum yöneticin asistanınızı hazırlıyor. Bitince sohbet bu ekranda kendiliğinden açılır.")}</p>
      </main>
    </SetupStage>
  )
}
