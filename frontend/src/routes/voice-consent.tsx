import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useState } from "react"
import { useTranslation } from "react-i18next"

import { ConsentPage } from "@/features/voice/components/consent-page"
import { useDocumentTitle } from "@/hooks/use-document-title"

/** Ses sahibinin rıza sayfası (SES S4a): GİRİŞSİZ; bağlantının sırrı adresin # kısmında (sunucuya ve loglara gitmez). */
export const Route = createFileRoute("/voice-consent")({ component: VoiceConsentRoute })

function VoiceConsentRoute() {
  const { t } = useTranslation()
  useDocumentTitle(t("Ses kaydı rızası"))
  const [token, setToken] = useState(() => window.location.hash.slice(1))
  useEffect(() => {
    const read = () => setToken(window.location.hash.slice(1))
    window.addEventListener("hashchange", read)
    return () => window.removeEventListener("hashchange", read)
  }, [])
  return <ConsentPage token={token} />
}
