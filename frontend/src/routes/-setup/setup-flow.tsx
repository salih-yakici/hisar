import { useEffect, useRef, useState } from "react"
import { useNavigate, useRouter } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { useGeneralAssistant } from "@/features/tenant/hooks/use-tenant"
import { messageForCode } from "@/lib/errors"
import { readSession, useSessionOwner } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import { SetupStage } from "./setup-stage"
import { SetupWizard } from "./setup-wizard"

/** Açılış ve kapanışın süreleri; hareketi azalt açıksa kısa. */
const INTRO_MS = { full: 4300, calm: 1800 } as const
const OUTRO_MS = { full: 2300, calm: 1500 } as const
const PORTAL_MS = { full: 3700, calm: 1600 } as const

/** Yöneticinin kurulumu: açılış → dört adım ve son bakış → kapanış → Sohbet. Yarıda kalan taslak varsa açılış geçilir. */
export function SetupFlow({ org }: { org: string }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const router = useRouter()
  const [pace] = useState<"full" | "calm">(() =>
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "calm" : "full"
  )
  const owner = useSessionOwner()
  const [view, setView] = useState<"intro" | "wizard" | "outro">(() =>
    readSession(STORAGE_KEYS.setupDraft, false, owner, () => true) ? "wizard" : "intro"
  )
  const [leaving, setLeaving] = useState(false)
  const [name, setName] = useState("")
  const general = useGeneralAssistant()
  const closing = useRef<HTMLParagraphElement>(null)

  useEffect(() => {
    if (view !== "intro") return
    const timer = setTimeout(() => setView("wizard"), INTRO_MS[pace])
    return () => clearTimeout(timer)
  }, [view, pace])

  useEffect(() => {
    if (view !== "outro") return
    const chat = { to: "/chat", search: { assistant: GENERAL_VALUE } } as const
    closing.current?.focus()
    void router.preloadRoute(chat)
    const grow = setTimeout(() => setLeaving(true), OUTRO_MS[pace])
    const open = setTimeout(() => void navigate({ ...chat, replace: true }), PORTAL_MS[pace])
    return () => {
      clearTimeout(grow)
      clearTimeout(open)
    }
  }, [view, pace, navigate, router])

  /** Kurulumu başkası (ya da yanıtı kaybolan önceki deneme) bitirmiş: yazılmaz, söylenir, portala geçilir */
  const alreadyDone = () => {
    toast.info(messageForCode("general_setup_done"))
    void navigate({ to: "/", replace: true })
  }

  return (
    <SetupStage view={view} leaving={leaving}>
      {view === "wizard" ? (
        // Arka planda yeniden okuma hata alsa da veri durdukça sihirbaz sökülmez: süren yüklemeler kaybolmasın
        general.data ? (
          <SetupWizard
            org={org}
            general={general.data}
            onDone={(given) => {
              setName(given)
              setView("outro")
            }}
            onAlreadyDone={alreadyDone}
          />
        ) : (
          <main id="content" className="setup-panel">
            <div className="setup-step">
              {general.isPending ? (
                <LoadingSkeleton rows={4} />
              ) : (
                <ErrorState error={general.error} onRetry={() => void general.refetch()} />
              )}
            </div>
          </main>
        )
      ) : (
        <main id="content" className="setup-hello">
          <p ref={closing} tabIndex={-1}>
            {view === "intro" ? t("Hoş geldin") : t("Kurulum tamam")}
          </p>
          <h1>{view === "intro" ? org : t("{{name}} seni bekliyor", { name })}</h1>
        </main>
      )}
      {view === "intro" && (
        <Button variant="ghost" className="setup-skip text-muted-foreground" onClick={() => setView("wizard")}>
          {t("Geç")}
        </Button>
      )}
    </SetupStage>
  )
}
