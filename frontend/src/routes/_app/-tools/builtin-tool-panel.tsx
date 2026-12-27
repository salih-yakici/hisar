/** Yerleşik aracın ayrıntı paneli: durum ve nerede değiştirildiği, işlemler, kullanan asistanlar. */
import type { ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { BuiltinState } from "./builtin-state"
import type { BuiltinAvailability, BuiltinTool } from "./builtin-tools"

export function BuiltinToolPanel({
  tool,
  state,
  usedBy,
  onClose,
}: {
  tool: BuiltinTool
  state: BuiltinAvailability | null
  usedBy: ReactNode
  onClose: () => void
}) {
  const { t } = useTranslation()
  return (
    <SidePanel
      plain
      open
      onOpenChange={(o) => !o && onClose()}
      className="gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-xl"
    >
      <SidePanelHeader className="border-b pr-12">
        <SidePanelTitle>{t(tool.name)}</SidePanelTitle>
        <SidePanelDescription>
          {t("Yerleşik")}
          {" · "}
          {t(tool.description)}
        </SidePanelDescription>
      </SidePanelHeader>
      <div className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto overscroll-contain p-4">
        <div className="flex flex-col items-start gap-2">
          <BuiltinState state={state} />
          <Note tool={tool} state={state} />
        </div>
        <section className="flex flex-col gap-1">
          <h3 className="text-sm font-medium">{t("İşlemler")}</h3>
          <ul className="flex flex-col divide-y">
            {tool.operations.map((op) => (
              <li key={op.label} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <span className="text-label">{t(op.label)}</span>
                <StatusBadge tone={op.write ? "warning" : "success"}>
                  {op.write ? t("Yazma · onaylı") : t("Okuma")}
                </StatusBadge>
              </li>
            ))}
          </ul>
        </section>
        {usedBy}
      </div>
    </SidePanel>
  )
}

const NOTE = "text-label text-muted-foreground"
const LINK = "text-primary underline underline-offset-2"

/** Aracın nerede seçildiği ya da açıldığı; kurulumda kapalıysa yalnızca bunu söyler. */
function Note({ tool, state }: { tool: BuiltinTool; state: BuiltinAvailability | null }) {
  const { t } = useTranslation()
  if (state === "not_installed")
    return <p className={NOTE}>{t("Bu kurulumda açık değil; açmak platform operatörünün işi.")}</p>
  if (tool.id === "documents")
    return <p className={NOTE}>{t("Koleksiyon seçimi asistanın Bilgi tabanı adımında yapılır.")}</p>
  if (tool.id === "web_search")
    return (
      <p className={NOTE}>
        {t("Kurum genelinde açılıp kapandığı yer:")}{" "}
        <Link to="/guardrails" className={LINK}>
          {t("Koruma")}
        </Link>
      </p>
    )
  if (tool.id === "browser")
    return (
      <p className={NOTE}>
        {state === "tenant_off" ? t("İzinli site eklenmediği için kapalı.") : t("Yalnızca izinli sitelerde çalışır.")}{" "}
        <Link to="/guardrails" className={LINK}>
          {t("İnternet erişimi")}
        </Link>
      </p>
    )
  if (tool.id === "presentation")
    return (
      <p className={NOTE}>
        {t("Kurum genelinde açılıp kapandığı yer:")}{" "}
        <Link to="/settings" search={{ section: "org" }} hash="presentation-templates" className={LINK}>
          {t("Ayarlar › Sunum şablonları")}
        </Link>
      </p>
    )
  return null
}
