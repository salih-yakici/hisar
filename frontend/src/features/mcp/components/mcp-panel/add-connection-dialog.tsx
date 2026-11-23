/** Bağlantı ekleme penceresi (ADR-021, ADR-051): tür seçimi, katalog, özel MCP, REST API. */
import { useState } from "react"
import { ArrowLeftIcon, BracesIcon, ChevronRightIcon, LayoutGridIcon, ServerIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { SidePanel } from "@/components/shared/side-panel"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { useMcpCatalog } from "@/features/mcp/hooks/use-mcp"
import type { McpCard } from "@/features/mcp/types"
import { ApiConnectForm } from "@/features/mcp/components/api-connect-form"
import { ConnectForm } from "@/features/mcp/components/mcp-panel/connect-form"
import { OWN_SERVER } from "@/features/mcp/connection-status"

export type AddStep = "type" | { card: McpCard | "ozel" } | "api"
/** Bağlantı ekle: önce kaynak türü (hazır sistemler katalog sekmesinde), sonra tek ortak form. Katalogdan gelince
 * doğrudan o kartın formu (`initial`). */
export function AddConnectionDialog({
  open,
  initial = "type",
  onClose,
  onDone,
  onCatalog,
}: {
  open: boolean
  initial?: AddStep
  onClose: () => void
  onDone: () => void
  /** "Hazır sistemler": katalog sekmesine geçer */
  onCatalog: () => void
}) {
  const [step, setStep] = useState<AddStep>(initial)
  const catalog = useMcpCatalog()
  const own = catalog.data?.find((c) => c.slug === OWN_SERVER && c.connectable)
  const { t } = useTranslation()
  const back = (to: AddStep, label: string) => (
    <button
      type="button"
      onClick={() => setStep(to)}
      className="inline-flex w-fit items-center gap-1 rounded-md text-label text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <ArrowLeftIcon aria-hidden className="size-3.5" /> {label}
    </button>
  )
  return (
    <SidePanel
      open={open}
      wide={step === "api"}
      onOpenChange={(o) => {
        if (!o) {
          onClose()
          setStep(initial)
        }
      }}
    >
      {step === "type" ? (
        <div className="flex flex-col gap-4">
          <DialogHeader>
            <DialogTitle>{t("Bağlantı ekle")}</DialogTitle>
            <DialogDescription>{t("Asistanlarının kullanacağı sistemi nasıl bağlamak istiyorsun?")}</DialogDescription>
          </DialogHeader>
          <ul className="flex flex-col gap-2" aria-label={t("Kaynak türü")}>
            {(
              [
                [
                  "catalog",
                  LayoutGridIcon,
                  t("Hazır sistemler"),
                  t(
                    "Jira, Confluence, GitLab, GitHub… Adres ve ayarlar hazır gelir; çoğunda yalnızca belirteci girersin."
                  ),
                ],
                [
                  { card: own ?? "ozel" },
                  ServerIcon,
                  t("Kendi MCP sunucun"),
                  t("HTTPS üzerinden çalışan herhangi bir MCP sunucusu: adresini ve belirtecini gir."),
                ],
                [
                  "api",
                  BracesIcon,
                  t("REST API"),
                  t("MCP sunucun yoksa: OpenAPI (Swagger) belgesini ver ya da uçlarını elle tanımla."),
                ],
              ] as const
            ).map(([to, Icon, title, body]) => (
              <li key={title}>
                <button
                  type="button"
                  onClick={() => (to === "catalog" ? onCatalog() : setStep(to))}
                  className="flex w-full items-start gap-3 rounded-xl border bg-card p-4 text-left transition-[border-color,background-color] duration-150 outline-none hover:border-primary/50 hover:bg-primary/5 focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon aria-hidden className="size-5" />
                  </span>
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span className="font-medium">{title}</span>
                    <span className="text-label text-muted-foreground">{body}</span>
                  </span>
                  <ChevronRightIcon aria-hidden className="ml-auto size-4 shrink-0 self-center text-muted-foreground" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : step === "api" ? (
        <div className="flex flex-col gap-4">
          {back("type", t("Kaynak türü"))}
          <ApiConnectForm onDone={onDone} />
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          {step.card !== "ozel" && step.card.slug !== OWN_SERVER ? (
            <button
              type="button"
              onClick={onCatalog}
              className="inline-flex w-fit items-center gap-1 rounded-md text-label text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Hazır sistemler")}
            </button>
          ) : (
            back("type", t("Kaynak türü"))
          )}
          <ConnectForm
            key={step.card === "ozel" ? "ozel" : step.card.slug}
            target={step.card}
            onDone={() => {
              onDone()
              setStep("type")
            }}
          />
        </div>
      )}
    </SidePanel>
  )
}
