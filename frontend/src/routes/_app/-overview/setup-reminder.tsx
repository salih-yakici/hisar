import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { BrandOrb } from "@/components/shared/brand-orb"
import { Button } from "@/components/ui/button"
import type { Me } from "@/features/auth/types"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { needsReminder } from "@/routes/-setup/access"
import { useSessionState } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"

import "./setup-reminder.css"

/** Metni yazılmamış var olan kurumun yöneticisine ilk kurulum hatırlatması (IKK); "Sonra" bu oturumda gizler. */
export function SetupReminder({ me }: { me: Me }) {
  const { t } = useTranslation()
  const tenant = useTenant().data
  const [later, setLater] = useSessionState(STORAGE_KEYS.setupLater, false, (raw) =>
    typeof raw === "boolean" ? raw : undefined
  )
  if (later || !needsReminder(me, tenant)) return null
  return (
    <section
      aria-labelledby="setup-reminder-title"
      className="flex flex-wrap items-center gap-4 rounded-lg border border-primary/25 bg-accent-soft p-5"
    >
      <div aria-hidden className="setup-reminder-orb">
        <BrandOrb />
      </div>
      <div className="min-w-0 flex-1 basis-60">
        <h2 id="setup-reminder-title" className="text-card-title font-medium">
          {t("Asistanına kurumunun kimliğini ver")}
        </h2>
        <p className="mt-1 text-muted-foreground">
          {t("Adı ve görevi henüz yazılmamış. Sohbet çalışmaya devam eder.")}
        </p>
      </div>
      <div className="flex gap-2">
        <Button variant="ghost" onClick={() => setLater(true)}>
          {t("Sonra", { context: "button" })}
        </Button>
        <Button asChild>
          <Link to="/setup">{t("Kurulumu aç")}</Link>
        </Button>
      </div>
    </section>
  )
}
