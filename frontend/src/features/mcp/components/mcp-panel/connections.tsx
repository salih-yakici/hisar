/** Kurumun bağlantıları: liste, durum, araçlar, kimlik bilgisi, silme. */
import { useState } from "react"
import { FlaskConicalIcon, KeyRoundIcon, LinkIcon, PlusIcon, WrenchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent } from "@/components/ui/dialog"
import { startAccountLink } from "@/lib/account-link/api"
import { errorMessage } from "@/lib/errors"
import { formatDate } from "@/lib/format"
import { useConnectionImpact, useDeleteConnection, useMcpConnections, useRevokeAllLinks } from "../../hooks/use-mcp"
import type { McpConnection } from "../../types"
import { AffectedAssistants } from "../affected-assistants"
import { ApiCredentialsForm, ApiTryForm } from "@/features/mcp/components/api-connection/credentials-parts"
import { ConnectionAccessButton } from "@/features/mcp/components/mcp-panel/connection-access-button"
import { CredentialsForm } from "./credentials-form"
import { PROVISION, STATUS } from "@/features/mcp/connection-status"
import { ToolsForm } from "./tools-form"

export function Connections({ onAdd }: { onAdd: () => void }) {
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
                {c.provision_status === "ready" ? (
                  <StatusBadge tone={STATUS[c.status].tone}>{t(STATUS[c.status].label)}</StatusBadge>
                ) : (
                  <StatusBadge tone={PROVISION[c.provision_status].tone}>
                    {t(PROVISION[c.provision_status].label)}
                  </StatusBadge>
                )}
                {c.hosting === "cloud" && <StatusBadge tone="warning">{t("Bulut")}</StatusBadge>}
                {c.kind === "api" && <StatusBadge tone="neutral">{t("REST API")}</StatusBadge>}
                {c.identity_mode === "user" && <StatusBadge tone="neutral">{t("Kişisel hesap")}</StatusBadge>}
                {c.identity_mode === "mixed" && <StatusBadge tone="neutral">{t("Karma hesap")}</StatusBadge>}
              </span>
              <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
                {c.url}
              </span>
              {c.linked_users != null && (
                <span className="text-xs text-muted-foreground">
                  {t("{{count}} kişi kendi hesabını bağladı", { count: c.linked_users })}
                </span>
              )}
              <span className="text-xs text-muted-foreground">
                {c.allowed_groups?.length
                  ? t("Kullananlar: {{groups}}", { groups: c.allowed_groups.join(", ") })
                  : t("Kullananlar: kurumdaki herkes")}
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
            <div className="flex flex-wrap items-center gap-2">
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
              {c.identity_mode !== "tenant" && c.status !== "rejected" && <LinkButton connection={c} />}
              {!!c.linked_users && <RevokeAllButton connection={c} />}
              {c.status !== "rejected" && c.identity_mode !== "user" && (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setCredentialsFor(c)}
                  aria-label={t("{{name}} kimlik bilgisini güncelle", { name: c.name })}
                >
                  <KeyRoundIcon aria-hidden /> {t("Kimlik bilgisi")}
                </Button>
              )}
              {c.status !== "rejected" && <ConnectionAccessButton connection={c} />}
              <DeleteButton connection={c} />
            </div>
          </li>
        ))}
      </ul>
      <Dialog open={credentialsFor !== null} onOpenChange={(open) => !open && setCredentialsFor(null)}>
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto">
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
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
          {tryFor && <ApiTryForm key={tryFor.id} connection={tryFor} />}
        </DialogContent>
      </Dialog>
      <Dialog open={toolsFor !== null} onOpenChange={(open) => !open && setToolsFor(null)}>
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
          {toolsFor && <ToolsForm key={toolsFor.id} connection={toolsFor} onDone={() => setToolsFor(null)} />}
        </DialogContent>
      </Dialog>
    </>
  )
}
/** Kullanıcı / karma kip (ADR-072): yönetici de kendi hesabını bağlar (kullanıcı kipinde araç listesi onunla). */
function LinkButton({ connection }: { connection: McpConnection }) {
  const [busy, setBusy] = useState(false)
  const { t } = useTranslation()
  const go = async () => {
    setBusy(true)
    try {
      await startAccountLink({ connection_id: connection.id })
    } catch (e) {
      toast.error(errorMessage(e))
      setBusy(false)
    }
  }
  return (
    <Button
      size="sm"
      variant="outline"
      onClick={() => void go()}
      disabled={busy}
      aria-label={t("{{name}} için hesabımı bağla", { name: connection.name })}
    >
      <LinkIcon aria-hidden /> {busy ? t("Yönlendiriliyor…") : t("Hesabımı bağla")}
    </Button>
  )
}
/** Kurum genelinde kapat (KK3): bütün kullanıcıların bağlı hesapları kaldırılır, herkes yeniden bağlar. */
function RevokeAllButton({ connection }: { connection: McpConnection }) {
  const revoke = useRevokeAllLinks()
  const { t } = useTranslation()
  const confirm = () =>
    revoke.mutateAsync(connection.id).then((done) => {
      toast.success(t("{{count}} kişinin bağlı hesabı kaldırıldı.", { count: done.count }))
    })
  return (
    <ConfirmDialog
      title={t("“{{name}}” için bütün bağlı hesaplar kaldırılsın mı?", { name: connection.name })}
      description={t(
        "{{count}} kişinin belirteci model geçidinden silinir. Bu sistemi kullanmak için herkes hesabını yeniden bağlar. Bağlantı ve araçları kalır.",
        { count: connection.linked_users ?? 0 }
      )}
      confirmLabel={t("Hepsini kaldır")}
      pendingLabel={t("Kaldırılıyor…")}
      mutation={revoke}
      onConfirm={confirm}
      trigger={
        <Button
          size="sm"
          variant="ghost"
          aria-label={t("{{name}} için herkesin hesabını kaldır", { name: connection.name })}
        >
          {t("Herkesin hesabını kaldır")}
        </Button>
      }
    />
  )
}
function DeleteButton({ connection }: { connection: McpConnection }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteConnection()
  const impact = useConnectionImpact(connection.slug, open)
  const { t } = useTranslation()
  const confirm = () =>
    remove.mutateAsync(connection.id).then(() => {
      toast.success(t("“{{name}}” bağlantısı silindi.", { name: connection.name }))
    })
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={setOpen}
      title={t("“{{name}}” silinsin mi?", { name: connection.name })}
      description={t(
        "Bu bağlantıyı kullanan asistanlar o sistemin araçlarına erişemez; belirteç model geçidinden silinir. Bağlantının kuralları da silinir."
      )}
      confirmLabel={t("Bağlantıyı sil")}
      pendingLabel={t("Siliniyor…")}
      mutation={remove}
      onConfirm={confirm}
      trigger={
        <Button
          size="sm"
          variant="ghost"
          className="text-destructive hover:text-destructive"
          aria-label={t("{{name}} bağlantısını sil", { name: connection.name })}
        >
          {t("Sil")}
        </Button>
      }
    >
      <AffectedAssistants query={impact} />
    </ConfirmDialog>
  )
}
