/** Bağlantı ekleme penceresi (ADR-021, ADR-051): tür seçimi, katalog, özel MCP, REST API. */
import { useState } from "react"
import {
  ArrowLeftIcon,
  BracesIcon,
  ChevronRightIcon,
  LayoutGridIcon,
  SearchIcon,
  ServerIcon,
  TriangleAlertIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { SidePanel } from "@/components/shared/side-panel"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { useMcpCatalog } from "../../hooks/use-mcp"
import type { McpCard } from "../../types"
import { ApiConnectForm } from "../api-connection"
import { ConnectForm } from "./connect-form"
import { OWN_SERVER } from "./status"

type AddStep = "tur" | "katalog" | { card: McpCard | "ozel" } | "api"
/** Bağlantı ekle: önce kaynak türü, hazır sistemde aranabilir liste, sonra tek ortak form. */
export function AddConnectionDialog({
  open,
  onClose,
  onDone,
}: {
  open: boolean
  onClose: () => void
  onDone: () => void
}) {
  const [step, setStep] = useState<AddStep>("tur")
  const catalog = useMcpCatalog()
  const own = catalog.data?.find((c) => c.slug === OWN_SERVER && c.connectable)
  const { t } = useTranslation()
  const back = (to: AddStep, label: string) => (
    <button
      type="button"
      onClick={() => setStep(to)}
      className="inline-flex w-fit items-center gap-1 rounded-md text-[13px] text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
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
          setStep("tur")
        }
      }}
    >
      {step === "tur" ? (
        <div className="flex flex-col gap-4">
          <DialogHeader>
            <DialogTitle>{t("Bağlantı ekle")}</DialogTitle>
            <DialogDescription>{t("Asistanlarının kullanacağı sistemi nasıl bağlamak istiyorsun?")}</DialogDescription>
          </DialogHeader>
          <ul className="flex flex-col gap-2" aria-label={t("Kaynak türü")}>
            {(
              [
                [
                  "katalog",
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
                  onClick={() => setStep(to)}
                  className="flex w-full items-start gap-3 rounded-xl border bg-card p-4 text-left transition-[border-color,background-color] duration-150 outline-none hover:border-primary/50 hover:bg-primary/5 focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon aria-hidden className="size-5" />
                  </span>
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span className="font-medium">{title}</span>
                    <span className="text-[13px] text-muted-foreground">{body}</span>
                  </span>
                  <ChevronRightIcon aria-hidden className="ml-auto size-4 shrink-0 self-center text-muted-foreground" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : step === "katalog" ? (
        <div className="flex flex-col gap-4">
          {back("tur", t("Kaynak türü"))}
          <DialogHeader>
            <DialogTitle>{t("Hazır sistemler")}</DialogTitle>
            <DialogDescription>
              {t("Kurum içi sistemlerde veri binadan çıkmaz; bulut servislerinde soru ve sonuç o hizmete gider.")}
            </DialogDescription>
          </DialogHeader>
          <CatalogList
            catalog={catalog}
            onPick={(card) => setStep({ card })}
            onOwn={() => setStep({ card: own ?? "ozel" })}
            onApi={() => setStep("api")}
          />
        </div>
      ) : step === "api" ? (
        <div className="flex flex-col gap-4">
          {back("tur", t("Kaynak türü"))}
          <ApiConnectForm onDone={onDone} />
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          {step.card !== "ozel" && step.card.slug !== OWN_SERVER
            ? back("katalog", t("Hazır sistemler"))
            : back("tur", t("Kaynak türü"))}
          <ConnectForm
            key={step.card === "ozel" ? "ozel" : step.card.slug}
            target={step.card}
            onDone={() => {
              onDone()
              setStep("tur")
            }}
          />
        </div>
      )}
    </SidePanel>
  )
}
type HostingFilter = "hepsi" | "kurum-ici" | "bulut"
/** Hazır sistemler: arama + barındırma süzgeci, kompakt satırlar; bulut satırında veri çıkışı uyarısı. */
function CatalogList({
  catalog,
  onPick,
  onOwn,
  onApi,
}: {
  catalog: ReturnType<typeof useMcpCatalog>
  onPick: (card: McpCard) => void
  onOwn: () => void
  onApi: () => void
}) {
  const { t } = useTranslation()
  const [query, setQuery] = useState("")
  const [hosting, setHosting] = useState<HostingFilter>("hepsi")
  if (catalog.isPending) return <LoadingSkeleton rows={4} />
  if (catalog.isError) return <ErrorState error={catalog.error} onRetry={() => catalog.refetch()} />
  const q = query.trim().toLocaleLowerCase("tr-TR")
  const cards = catalog.data
    .filter((c) => c.slug !== OWN_SERVER)
    .filter((c) => hosting === "hepsi" || c.hosting === hosting)
    .filter((c) => !q || `${c.name} ${c.vendor} ${c.category}`.toLocaleLowerCase("tr-TR").includes(q))
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <SearchIcon
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            aria-label={t("Sistem ara")}
            placeholder={t("Sistem ara (ör. Jira)")}
            className="pl-8"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <div
          role="radiogroup"
          aria-label={t("Barındırma")}
          className="flex gap-1 self-start rounded-lg bg-secondary p-1"
        >
          {(
            [
              ["hepsi", t("Tümü")],
              ["kurum-ici", t("Kurum içi")],
              ["bulut", t("Bulut")],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={hosting === value}
              onClick={() => setHosting(value)}
              className={cn(
                "h-8 rounded-md px-3 text-[13px] transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                hosting === value ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {cards.length === 0 ? (
        <div className="flex flex-col items-start gap-2 rounded-lg border border-dashed p-4 text-[13px] text-muted-foreground">
          <p>{t("Bu aramayla eşleşen hazır sistem yok. Kendi MCP sunucunla ya da REST API ile bağlayabilirsin.")}</p>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onClick={onOwn}>
              <ServerIcon aria-hidden /> {t("Kendi MCP sunucun")}
            </Button>
            <Button size="sm" variant="outline" onClick={onApi}>
              <BracesIcon aria-hidden /> {t("REST API")}
            </Button>
          </div>
        </div>
      ) : (
        <ul className="flex flex-col divide-y rounded-xl border" aria-label={t("Hazır sistemler")}>
          {cards.map((c) => (
            <li key={c.slug}>
              <button
                type="button"
                disabled={!c.connectable}
                onClick={() => onPick(c)}
                aria-label={c.connectable ? t("{{name}} bağla", { name: c.name }) : undefined}
                className="flex w-full items-start gap-3 p-3 text-left transition-[background-color] duration-150 outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:bg-transparent"
              >
                <VendorMark card={c} />
                <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="text-sm font-medium">{c.name}</span>
                  <span className="text-xs text-muted-foreground">
                    {c.vendor} · {c.category}
                  </span>
                  {c.data_leaves && (
                    <span className="flex items-start gap-1 text-xs text-warning">
                      <TriangleAlertIcon aria-hidden className="mt-px size-3.5 shrink-0" />
                      {t("Veri dışarı çıkar: sorular ve araç sonuçları {{vendor}} hizmetine gider.", {
                        vendor: c.vendor,
                      })}
                    </span>
                  )}
                </span>
                {c.connectable ? (
                  <StatusBadge tone={c.hosting === "bulut" ? "warning" : "success"}>
                    {c.hosting === "bulut" ? t("Bulut") : t("Kurum içi")}
                  </StatusBadge>
                ) : (
                  <StatusBadge tone="neutral">{t("Yakında")}</StatusBadge>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** Kart logosu (portalın kendi /mcp-logos klasöründen; CSP img-src 'self'). Logo yoksa sağlayıcının baş harfi.
 * Koyu logolar (GitHub, Notion) koyu temada kaybolmasın diye beyaz zemin. */
function VendorMark({ card }: { card: { vendor: string; logo?: string | null } }) {
  if (!card.logo)
    return (
      <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-secondary font-semibold">
        {card.vendor.slice(0, 1)}
      </span>
    )
  return (
    <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-white p-1.5 ring-1 ring-border">
      <img
        src={`/mcp-logos/${card.logo}`}
        alt=""
        width={24}
        height={24}
        className="size-6 object-contain"
        loading="lazy"
      />
    </span>
  )
}
