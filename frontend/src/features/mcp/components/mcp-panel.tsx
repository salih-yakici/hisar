import { useState, type FormEvent, type ReactNode } from "react"
import {
  ArrowLeftIcon,
  BracesIcon,
  ChevronRightIcon,
  FlaskConicalIcon,
  KeyRoundIcon,
  LayoutGridIcon,
  LockIcon,
  PencilLineIcon,
  PlusIcon,
  SearchIcon,
  ServerIcon,
  TriangleAlertIcon,
  WrenchIcon,
} from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { cn } from "cn"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { formatDate, numberFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import {
  useConnect,
  useConnectionImpact,
  useDeleteConnection,
  useMcpCatalog,
  useMcpConnections,
  useMcpTools,
  useSaveContext,
  useSaveCredentials,
  useSaveTools,
} from "../hooks/use-mcp"
import type { McpCard, McpConnection } from "../types"
import { AffectedAssistants } from "./affected-assistants"
import { ApiConnectForm, ApiCredentialsForm, ApiTryForm } from "./api-connection"
import { ToolRulesPanel } from "./tool-rules"

export type McpTab = "baglantilar" | "kurallar"

/** Katalogdaki "kendi MCP sunucun" kartı: ayrı seçenek olarak sunulur, hazır sistem listesinde tekrar edilmez. */
const OWN_SERVER = "kurum-api"

const STATUS: Record<McpConnection["status"], { label: string; tone: "warning" | "success" | "danger" }> = {
  pending: { label: k("Onay bekliyor"), tone: "warning" },
  approved: { label: k("Onaylandı"), tone: "success" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
}

/** MCP (docs/10, ADR-021): kurumun bağlantıları ve araçları; "Bağlantı ekle" tek akış (hazır sistem, kendi MCP
 * sunucun, REST API). */
export function McpPanel({ tab, onTab }: { tab: McpTab; onTab: (t: McpTab) => void }) {
  const [adding, setAdding] = useState(false)
  const connections = useMcpConnections()
  const { t } = useTranslation()
  const pending = (connections.data ?? []).filter((c) => c.status === "pending").length
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="MCP" className="flex gap-1 rounded-lg bg-secondary p-1">
          {(
            [
              ["baglantilar", `${t("Bağlantılarım")}${connections.data ? ` (${connections.data.length})` : ""}`],
              ["kurallar", t("Kurallar")],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              role="tab"
              type="button"
              aria-selected={tab === value}
              onClick={() => onTab(value)}
              className={cn(
                "h-9 rounded-md px-4 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                tab === value ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <Button onClick={() => setAdding(true)}>
          <PlusIcon aria-hidden /> {t("Bağlantı ekle")}
        </Button>
      </div>

      <div className="flex items-start gap-3 rounded-xl border bg-card p-4 text-sm shadow-xs">
        <LockIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
        <p className="text-muted-foreground">
          <Trans
            i18nKey="Riskli bağlantılar platform operatörünce onaylanır; hepsi yalnızca dışarıdaki genel adreslere, çıkış vekili üzerinden bağlanır. Asistanlar senin açtığın <b>okuma</b> araçlarını kullanır; <b>yazma</b> araçlarını ayrıca açarsan her işlemden önce sohbette kullanıcının onayını alır."
            components={{ b: <strong className="font-medium text-foreground" /> }}
          />
          {pending > 0 && " " + t("{{count}} bağlantın onay bekliyor.", { count: pending })}
        </p>
      </div>

      {tab === "kurallar" ? <ToolRulesPanel /> : <Connections onAdd={() => setAdding(true)} />}

      <AddConnectionDialog
        open={adding}
        onClose={() => setAdding(false)}
        onDone={() => {
          setAdding(false)
          onTab("baglantilar")
        }}
      />
    </div>
  )
}

type AddStep = "tur" | "katalog" | { card: McpCard | "ozel" } | "api"

/** Bağlantı ekle: önce kaynak türü, hazır sistemde aranabilir liste, sonra tek ortak form. */
function AddConnectionDialog({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => void }) {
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
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          onClose()
          setStep("tur")
        }
      }}
    >
      <DialogContent className={cn("max-h-[90svh] overflow-y-auto", step === "api" ? "sm:max-w-2xl" : "sm:max-w-xl")}>
        {step === "tur" ? (
          <div className="flex flex-col gap-4">
            <DialogHeader>
              <DialogTitle>{t("Bağlantı ekle")}</DialogTitle>
              <DialogDescription>
                {t("Asistanlarının kullanacağı sistemi nasıl bağlamak istiyorsun?")}
              </DialogDescription>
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
                    <ChevronRightIcon
                      aria-hidden
                      className="ml-auto size-4 shrink-0 self-center text-muted-foreground"
                    />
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
      </DialogContent>
    </Dialog>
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
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-secondary font-semibold">
                  {c.vendor.slice(0, 1)}
                </span>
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

function ConnectForm({ target, onDone }: { target: McpCard | "ozel"; onDone: () => void }) {
  const card = target === "ozel" ? null : target
  const [name, setName] = useState(card?.name ?? "")
  const [url, setUrl] = useState(card?.url ?? "")
  const [auth, setAuth] = useState<"none" | "bearer" | "api_key" | "basic">(
    card && card.auth !== "oauth" ? card.auth : "bearer"
  )
  const [secret, setSecret] = useState("")
  const [user, setUser] = useState("") // basic: kullanıcı adı (Atlassian'da e-posta)
  const [context, setContext] = useState("")
  const [accepted, setAccepted] = useState(false)
  const connect = useConnect()
  const { t } = useTranslation()
  const needsAck = card?.data_leaves ?? false

  async function submit(e: FormEvent) {
    e.preventDefault()
    let created
    try {
      created = await connect.mutateAsync({
        name,
        catalog_slug: card?.slug ?? null,
        url: card?.url ? null : url,
        auth,
        secret: auth === "none" ? null : auth === "basic" ? `${user.trim()}:${secret.trim()}` : secret.trim(),
        context: context.trim() || null,
      })
    } catch {
      return
    }
    toast.success(
      created.status === "approved"
        ? t("Bağlandı. Şimdi asistanın kullanacağı araçları seçebilirsin.")
        : t("Başvuru alındı. Operatör onayından sonra araçları seçebilirsin.")
    )
    onDone()
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{card ? t("{{name}} bağla", { name: card.name }) : t("Özel MCP sunucusu")}</DialogTitle>
        <DialogDescription>
          {t("Belirteç yalnızca model geçidinde şifreli saklanır; portal ve asistanlar görmez.")}
        </DialogDescription>
      </DialogHeader>
      <FormField id="mcp-ad" label={t("Bağlantı adı")} help={t("Asistan formunda ve cevaplarda bu adla görünür.")}>
        {(aria) => (
          <Input id="mcp-ad" {...aria} value={name} maxLength={60} onChange={(e) => setName(e.target.value)} />
        )}
      </FormField>
      {card?.url ? (
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium">{t("Adres")}</span>
          <code className="rounded-md bg-secondary px-2 py-1.5 font-mono text-[13px] break-all" translate="no">
            {card.url}
          </code>
        </div>
      ) : (
        <FormField
          id="mcp-adres"
          label={t("MCP adresi")}
          help={t("https ile, genel internetten erişilebilir (ör. https://mcp.firma.com.tr/mcp).")}
        >
          {(aria) => (
            <Input
              id="mcp-adres"
              {...aria}
              value={url}
              maxLength={300}
              className="font-mono text-[13px]"
              placeholder="https://"
              onChange={(e) => setUrl(e.target.value)}
            />
          )}
        </FormField>
      )}
      {!card && (
        <FormField id="mcp-kimlik" label={t("Kimlik doğrulama")}>
          {(aria) => (
            <NativeSelect
              id="mcp-kimlik"
              {...aria}
              value={auth}
              onChange={(e) => setAuth(e.target.value as typeof auth)}
            >
              <NativeSelectOption value="bearer">{t("Bearer belirteci")}</NativeSelectOption>
              <NativeSelectOption value="api_key">{t("API anahtarı (X-API-Key)")}</NativeSelectOption>
              <NativeSelectOption value="none">{t("Yok")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      )}
      {auth === "basic" && (
        <FormField
          id="mcp-kullanici"
          label={t("E-posta (kullanıcı adı)")}
          help={t("Anahtarı oluşturan hesabın e-postası; araçlar bu hesabın yetkileriyle çalışır.")}
        >
          {(aria) => (
            <Input
              id="mcp-kullanici"
              {...aria}
              type="email"
              autoComplete="off"
              spellCheck={false}
              value={user}
              maxLength={200}
              onChange={(e) => setUser(e.target.value)}
            />
          )}
        </FormField>
      )}
      {auth !== "none" && (
        <FormField id="mcp-belirtec" label={auth === "api_key" || auth === "basic" ? t("API anahtarı") : t("Belirteç")}>
          {(aria) => (
            <Input
              id="mcp-belirtec"
              {...aria}
              type="password"
              autoComplete="off"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
            />
          )}
        </FormField>
      )}
      <ContextField card={card} value={context} onChange={setContext} />
      {needsAck && card && (
        <label className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-[13px]">
          <input
            type="checkbox"
            className="mt-0.5 size-4 accent-[var(--primary)]"
            checked={accepted}
            onChange={(e) => setAccepted(e.target.checked)}
          />
          <span>
            <Trans
              i18nKey="Bu araçları kullanan sorularda soru ve sonuçların <b>{{vendor}}</b> hizmetine gideceğini, verinin veri merkezimizden çıkacağını anladım."
              values={{ vendor: card.vendor }}
              components={{ b: <strong className="font-medium" /> }}
            />
          </span>
        </label>
      )}
      {connect.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(connect.error)}
        </p>
      )}
      <Button
        type="submit"
        disabled={
          connect.isPending ||
          name.trim().length < 3 ||
          (!card?.url && !url.trim()) ||
          (auth !== "none" && !secret) ||
          (auth === "basic" && !/^[^:\s]+$/.test(user.trim())) ||
          (!!card?.context_required && !context.trim()) ||
          (needsAck && !accepted)
        }
      >
        {connect.isPending ? t("Gönderiliyor…") : t("Bağlantı başvurusu yap")}
      </Button>
    </form>
  )
}

function Connections({ onAdd }: { onAdd: () => void }) {
  const connections = useMcpConnections()
  const [toolsFor, setToolsFor] = useState<McpConnection | null>(null)
  const [credentialsFor, setCredentialsFor] = useState<McpConnection | null>(null)
  const [tryFor, setTryFor] = useState<McpConnection | null>(null)
  const { t } = useTranslation()
  if (connections.isPending) return <LoadingSkeleton rows={3} />
  if (connections.isError) return <ErrorState error={connections.error} onRetry={() => connections.refetch()} />
  if (connections.data.length === 0) {
    return (
      <EmptyState
        description={t(
          "Henüz bağlantın yok. Jira, Confluence gibi hazır bir sistemi, kendi MCP sunucunu ya da bir REST API'yi bağla."
        )}
        action={
          <Button onClick={onAdd}>
            <PlusIcon aria-hidden /> {t("Bağlantı ekle")}
          </Button>
        }
      />
    )
  }
  return (
    <>
      <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Bağlantılar")}>
        {connections.data.map((c) => (
          <li key={c.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
            <div className="flex min-w-0 flex-1 basis-60 flex-col gap-1">
              <span className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{c.name}</span>
                <StatusBadge tone={STATUS[c.status].tone}>{t(STATUS[c.status].label)}</StatusBadge>
                {c.hosting === "bulut" && <StatusBadge tone="warning">{t("Bulut")}</StatusBadge>}
                {c.kind === "api" && <StatusBadge tone="neutral">{t("REST API")}</StatusBadge>}
              </span>
              <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
                {c.url}
              </span>
              {c.context && (
                <span className="text-xs break-words whitespace-pre-line text-muted-foreground">
                  {t("Bağlam: {{context}}", { context: c.context })}
                </span>
              )}
              <span className="text-xs text-muted-foreground">
                {c.status === "approved"
                  ? c.enabled_tools.length || c.write_tools?.length
                    ? [
                        c.enabled_tools.length && t("Açık araçlar: {{tools}}", { tools: c.enabled_tools.join(", ") }),
                        c.write_tools?.length && t("Onaylı yazma: {{tools}}", { tools: c.write_tools.join(", ") }),
                      ]
                        .filter(Boolean)
                        .join(" · ")
                    : t("Henüz araç açılmadı")
                  : c.status === "rejected"
                    ? t("Gerekçe: {{note}}", { note: c.review_note ?? "—" })
                    : c.review_note
                      ? t("Başvuru: {{date}} · {{note}}", { date: formatDate(c.created_at), note: c.review_note })
                      : t("Başvuru: {{date}}", { date: formatDate(c.created_at) })}
              </span>
            </div>
            <div className="flex items-center gap-2">
              {c.status === "approved" && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setToolsFor(c)}
                  aria-label={t("{{name}} araçları", { name: c.name })}
                >
                  <WrenchIcon aria-hidden /> {t("Araçlar")}
                </Button>
              )}
              {c.kind === "api" && c.status === "approved" && (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setTryFor(c)}
                  aria-label={t("{{name}} bağlantısını dene", { name: c.name })}
                >
                  <FlaskConicalIcon aria-hidden /> {t("Dene")}
                </Button>
              )}
              {c.status !== "rejected" && (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setCredentialsFor(c)}
                  aria-label={t("{{name}} kimlik bilgisini güncelle", { name: c.name })}
                >
                  <KeyRoundIcon aria-hidden /> {t("Kimlik bilgisi")}
                </Button>
              )}
              <DeleteButton connection={c} />
            </div>
          </li>
        ))}
      </ul>
      <Dialog open={credentialsFor !== null} onOpenChange={(open) => !open && setCredentialsFor(null)}>
        <DialogContent className="max-h-[90svh] overflow-y-auto">
          {credentialsFor &&
            (credentialsFor.kind === "api" ? (
              <ApiCredentialsForm
                key={credentialsFor.id}
                connection={credentialsFor}
                onDone={() => setCredentialsFor(null)}
              />
            ) : (
              <CredentialsForm
                key={credentialsFor.id}
                connection={credentialsFor}
                onDone={() => setCredentialsFor(null)}
              />
            ))}
        </DialogContent>
      </Dialog>
      <Dialog open={tryFor !== null} onOpenChange={(open) => !open && setTryFor(null)}>
        <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-xl">
          {tryFor && <ApiTryForm key={tryFor.id} connection={tryFor} />}
        </DialogContent>
      </Dialog>
      <Dialog open={toolsFor !== null} onOpenChange={(open) => !open && setToolsFor(null)}>
        <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-xl">
          {toolsFor && <ToolsForm key={toolsFor.id} connection={toolsFor} onDone={() => setToolsFor(null)} />}
        </DialogContent>
      </Dialog>
    </>
  )
}

function ToolsForm({ connection, onDone }: { connection: McpConnection; onDone: () => void }) {
  const tools = useMcpTools(connection.id)
  const save = useSaveTools()
  const { t } = useTranslation()
  const [selected, setSelected] = useState<string[]>(connection.enabled_tools)
  const [writes, setWrites] = useState<string[]>(connection.write_tools ?? [])
  const [context, setContext] = useState(connection.context ?? "")
  const saveContext = useSaveContext()
  const catalog = useMcpCatalog()
  const card = catalog.data?.find((c) => c.slug === connection.catalog_slug) ?? null
  const closing = [...connection.enabled_tools, ...(connection.write_tools ?? [])].some(
    (x) => !selected.includes(x) && !writes.includes(x)
  )
  const impact = useConnectionImpact(connection.slug, closing)

  async function onSave() {
    try {
      if ((context.trim() || null) !== (connection.context ?? null)) {
        await saveContext.mutateAsync({ id: connection.id, context: context.trim() || null })
      }
      const out = await save.mutateAsync({ id: connection.id, tools: selected, write_tools: writes })
      if (isPendingApproval(out)) {
        toast.info(pendingApprovalMessage())
        onDone()
        return
      }
    } catch {
      return
    }
    toast.success(t("Araçlar güncellendi."))
    onDone()
  }

  const toggle = (set: typeof setSelected, name: string, on: boolean) =>
    set((cur) => (on ? [...cur, name] : cur.filter((x) => x !== name)))
  const readTools = tools.data?.tools.filter((x) => x.read_only) ?? []
  const writeTools = tools.data?.tools.filter((x) => !x.read_only) ?? []

  return (
    <div className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("{{name}} araçları", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t(
            "Açtığın araçları bu bağlantıyı seçen asistanlar kullanır. Okuma araçları doğrudan çalışır; yazma araçları yalnızca kullanıcı sohbette onayladıktan sonra."
          )}
        </DialogDescription>
      </DialogHeader>
      <ContextField card={card} value={context} onChange={setContext} />
      {tools.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : tools.isError ? (
        <ErrorState error={tools.error} onRetry={() => tools.refetch()} />
      ) : tools.data.tools.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Sunucu araç bildirmedi.")}</p>
      ) : (
        <>
          <ToolGroup
            title={t("Okuma araçları")}
            empty={t("Sunucu salt okunur araç bildirmedi.")}
            items={readTools.map((tool) => ({
              name: tool.name,
              description: tool.description,
              tokens: tool.schema_tokens,
              checked: selected.includes(tool.name),
              onChange: (on: boolean) => toggle(setSelected, tool.name, on),
            }))}
            badge={<StatusBadge tone="success">{t("Okuma")}</StatusBadge>}
          />
          {writeTools.length > 0 && (
            <ToolGroup
              title={t("Onaylı yazma araçları")}
              note={
                <p className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3 text-[13px]">
                  <PencilLineIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
                  {t(
                    "Asistan bu araçları kendiliğinden çalıştırmaz: önce sohbette ne yapacağını gösterir, kullanıcı onaylarsa çalıştırır. Yalnızca portal sohbetinde ve asistanda “Onaylı yazma” açıksa; API ve gömülü pencerede kapalı."
                  )}
                </p>
              }
              items={writeTools.map((tool) => ({
                name: tool.name,
                tokens: tool.schema_tokens,
                description: tool.destructive
                  ? t("{{description}} — silme gibi geri alınamaz işlem; açılamaz.", { description: tool.description })
                  : tool.description,
                disabled: tool.destructive,
                checked: writes.includes(tool.name),
                onChange: (on: boolean) => toggle(setWrites, tool.name, on),
              }))}
              badge={<StatusBadge tone="warning">{t("Yazma · onaylı")}</StatusBadge>}
            />
          )}
        </>
      )}
      {tools.data && tools.data.tools.length > 0 && (
        <p className="text-[13px] text-muted-foreground" aria-live="polite">
          {t(
            "Seçili araçların tanımı her soruda modele gider: yaklaşık {{tokens}} token. Çok araç açmak modelin bağlamını doldurur; sığmayan araçlar o soruda kullanılmaz. Yalnızca gerekenleri aç.",
            {
              tokens: numberFormat().format(
                tools.data.tools
                  .filter((x) => selected.includes(x.name) || writes.includes(x.name))
                  .reduce((n, x) => n + (x.schema_tokens ?? 0), 0)
              ),
            }
          )}
        </p>
      )}
      {closing && <AffectedAssistants query={impact} />}
      {(save.isError || saveContext.isError) && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(saveContext.error ?? save.error)}
        </p>
      )}
      <Button
        onClick={() => void onSave()}
        disabled={
          save.isPending || saveContext.isPending || tools.isPending || (!!card?.context_required && !context.trim())
        }
      >
        {save.isPending ? t("Kaydediliyor…") : t("Araçları kaydet")}
      </Button>
    </div>
  )
}

/** Kimlik bilgisini yenile (anahtar yanlış girildi ya da süresi doldu): bağlantı ve ayarları korunur. */
function CredentialsForm({ connection, onDone }: { connection: McpConnection; onDone: () => void }) {
  const { t } = useTranslation()
  const catalog = useMcpCatalog()
  const card = catalog.data?.find((c) => c.slug === connection.catalog_slug) ?? null
  const [auth, setAuth] = useState<"none" | "bearer" | "api_key" | "basic">("bearer")
  const kind = card && card.auth !== "oauth" ? card.auth : auth
  const [user, setUser] = useState("")
  const [secret, setSecret] = useState("")
  const save = useSaveCredentials()

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await save.mutateAsync({
        id: connection.id,
        auth: card ? undefined : auth,
        secret: kind === "none" ? null : kind === "basic" ? `${user.trim()}:${secret.trim()}` : secret.trim(),
      })
    } catch {
      return
    }
    toast.success(t("Kimlik bilgisi güncellendi."))
    onDone()
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("{{name}} kimlik bilgisi", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t("Yeni anahtar yalnızca model geçidinde şifreli saklanır; bağlantı, araçlar ve asistan ayarları korunur.")}
        </DialogDescription>
      </DialogHeader>
      {!card && (
        <FormField id="mcp-k-tur" label={t("Kimlik doğrulama")}>
          {(aria) => (
            <NativeSelect
              id="mcp-k-tur"
              {...aria}
              value={auth}
              onChange={(e) => setAuth(e.target.value as typeof auth)}
            >
              <NativeSelectOption value="bearer">{t("Bearer belirteci")}</NativeSelectOption>
              <NativeSelectOption value="api_key">{t("API anahtarı (X-API-Key)")}</NativeSelectOption>
              <NativeSelectOption value="none">{t("Yok")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      )}
      {kind === "basic" && (
        <FormField id="mcp-k-kullanici" label={t("E-posta (kullanıcı adı)")}>
          {(aria) => (
            <Input
              id="mcp-k-kullanici"
              {...aria}
              type="email"
              autoComplete="off"
              spellCheck={false}
              value={user}
              maxLength={200}
              onChange={(e) => setUser(e.target.value)}
            />
          )}
        </FormField>
      )}
      {kind !== "none" && (
        <FormField
          id="mcp-k-belirtec"
          label={kind === "api_key" || kind === "basic" ? t("API anahtarı") : t("Belirteç")}
        >
          {(aria) => (
            <Input
              id="mcp-k-belirtec"
              {...aria}
              type="password"
              autoComplete="off"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
            />
          )}
        </FormField>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      <Button
        type="submit"
        disabled={
          save.isPending || (kind !== "none" && !secret.trim()) || (kind === "basic" && !/^[^:\s]+$/.test(user.trim()))
        }
      >
        {save.isPending ? t("Kaydediliyor…") : t("Kimlik bilgisini kaydet")}
      </Button>
    </form>
  )
}

/** Bağlantı bilgisi (site adresi, varsayılan proje…): bu bağlantıyı kullanan asistanların talimatına eklenir. */
function ContextField({
  card,
  value,
  onChange,
}: {
  card: McpCard | null
  value: string
  onChange: (v: string) => void
}) {
  const { t } = useTranslation()
  const label = card?.context_label ?? t("Bağlam (isteğe bağlı)")
  return (
    <FormField
      id="mcp-baglam"
      label={label}
      help={t(
        "Bu bağlantıyı kullanan her asistana verilir (ör. site adresi, varsayılan proje). Asistan talimatına ayrıca yazman gerekmez."
      )}
    >
      {(aria) => (
        <Textarea
          id="mcp-baglam"
          {...aria}
          rows={2}
          maxLength={1000}
          value={value}
          placeholder={card?.context_placeholder ?? undefined}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </FormField>
  )
}

function ToolGroup({
  title,
  note,
  empty,
  items,
  badge,
}: {
  title: string
  note?: ReactNode
  empty?: string
  items: {
    name: string
    description: string
    tokens?: number
    checked: boolean
    disabled?: boolean
    onChange: (on: boolean) => void
  }[]
  badge: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium">{title}</legend>
      {note}
      {items.length === 0 && empty ? (
        <p className="text-sm text-muted-foreground">{empty}</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((tool) => (
            <li key={tool.name}>
              <label
                className={cn(
                  "flex items-start gap-3 rounded-lg border p-3",
                  tool.disabled ? "cursor-not-allowed bg-secondary/40 opacity-80" : "cursor-pointer"
                )}
              >
                <input
                  type="checkbox"
                  className="mt-0.5 size-4 accent-[var(--primary)]"
                  disabled={tool.disabled}
                  checked={tool.checked}
                  onChange={(e) => tool.onChange(e.target.checked)}
                />
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
                    <span className="font-mono break-all" translate="no">
                      {tool.name}
                    </span>
                    {badge}
                    {tool.tokens ? (
                      <span className="text-xs font-normal text-muted-foreground tabular-nums">
                        {t("~{{tokens}} token", { tokens: numberFormat().format(tool.tokens) })}
                      </span>
                    ) : null}
                  </span>
                  <span className="text-xs break-words text-muted-foreground">{tool.description}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
    </fieldset>
  )
}

function DeleteButton({ connection }: { connection: McpConnection }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteConnection()
  const impact = useConnectionImpact(connection.slug, open)
  const { t } = useTranslation()
  const confirm = async () => {
    try {
      await remove.mutateAsync(connection.id)
    } catch {
      return
    }
    toast.success(t("“{{name}}” bağlantısı silindi.", { name: connection.name }))
    setOpen(false)
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !remove.isPending && setOpen(next)}>
      <AlertDialogTrigger asChild>
        <Button
          size="sm"
          variant="ghost"
          className="text-destructive hover:text-destructive"
          aria-label={t("{{name}} bağlantısını sil", { name: connection.name })}
        >
          {t("Sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: connection.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Bu bağlantıyı kullanan asistanlar o sistemin araçlarına erişemez; belirteç model geçidinden silinir. Bağlantının kuralları da silinir."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AffectedAssistants query={impact} />
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={() => void confirm()} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Bağlantıyı sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
