import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { BrandOrb } from "@/components/shared/brand-orb"
import { FabreonMark } from "@/components/shared/fabreon-mark"
import { Button } from "@/components/ui/button"
import { useLogout } from "@/features/auth/hooks/use-logout"

import "@/brand-theme.css"
import "./setup-stage.css"

/** Kurulumun koyu sahnesi: marka, çıkış ve küre. Kürenin yeri ve ölçüsü `view`'a göre CSS'te; `leaving`: küre büyüyüp
 * portala açılır. */
export function SetupStage({
  view,
  leaving = false,
  children,
}: {
  view: "intro" | "wizard" | "outro" | "waiting"
  leaving?: boolean
  children: ReactNode
}) {
  const { t } = useTranslation()
  const logout = useLogout()
  return (
    <div
      className="dark landing-theme setup-stage text-foreground"
      data-view={view}
      data-leaving={leaving || undefined}
    >
      <div className="setup-brand" translate="no">
        <FabreonMark size={26} /> Fabreon
      </div>
      <Button
        variant="ghost"
        className="setup-exit text-muted-foreground"
        disabled={logout.isPending}
        onClick={() => logout.mutate()}
      >
        {t("Çıkış yap")}
      </Button>
      <div aria-hidden className="setup-orb">
        <div className="setup-orb-birth">
          <BrandOrb />
        </div>
      </div>
      {children}
    </div>
  )
}
