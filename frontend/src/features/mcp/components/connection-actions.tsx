/** Bir bağlantının eylem düğmeleri ve açtıkları pencereler. */
import { useState } from "react"
import { FlaskConicalIcon, KeyRoundIcon, LinkIcon, WrenchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent } from "@/components/ui/dialog"
import { startAccountLink } from "@/lib/account-link/api"
import { errorMessage } from "@/lib/errors"
import { AffectedAssistants } from "@/features/mcp/components/affected-assistants"
import { ApiCredentialsForm, ApiTryForm } from "@/features/mcp/components/api-connection/credentials-parts"
import { ConnectionAccessButton } from "@/features/mcp/components/mcp-panel/connection-access-button"
import { CredentialsForm } from "@/features/mcp/components/mcp-panel/credentials-form"
import { ToolsForm } from "@/features/mcp/components/mcp-panel/tools-form"
import { useConnectionImpact, useDeleteConnection, useRevokeAllLinks } from "@/features/mcp/hooks/use-mcp"
import type { McpConnection } from "@/features/mcp/types"

/** Bir bağlantıda bugün yapılabilenler; koşullar bağlantının durumuna, türüne ve hesap kipine göre. */
export function ConnectionActions({ connection }: { connection: McpConnection }) {
  const [open, setOpen] = useState<"tools" | "credentials" | "try" | null>(null)
  const { t } = useTranslation()
  const close = () => setOpen(null)
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        {connection.status === "approved" && (
          <Button
            size="sm"
            variant="outline"
            onClick={() => setOpen("tools")}
            aria-label={t("{{name}} araçları", { name: connection.name })}
          >
            <WrenchIcon aria-hidden /> {t("Araçlar")}
          </Button>
        )}
        {connection.kind === "api" && connection.status === "approved" && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setOpen("try")}
            aria-label={t("{{name}} bağlantısını dene", { name: connection.name })}
          >
            <FlaskConicalIcon aria-hidden /> {t("Dene")}
          </Button>
        )}
        {connection.identity_mode !== "tenant" && connection.status !== "rejected" && (
          <LinkButton connection={connection} />
        )}
        {!!connection.linked_users && <RevokeAllButton connection={connection} />}
        {connection.status !== "rejected" && connection.identity_mode !== "user" && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setOpen("credentials")}
            aria-label={t("{{name}} kimlik bilgisini güncelle", { name: connection.name })}
          >
            <KeyRoundIcon aria-hidden /> {t("Kimlik bilgisi")}
          </Button>
        )}
        {connection.status !== "rejected" && <ConnectionAccessButton connection={connection} />}
        <DeleteButton connection={connection} />
      </div>
      <Dialog open={open === "credentials"} onOpenChange={(o) => !o && close()}>
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto">
          {connection.kind === "api" ? (
            <ApiCredentialsForm connection={connection} onDone={close} />
          ) : (
            <CredentialsForm connection={connection} onDone={close} />
          )}
        </DialogContent>
      </Dialog>
      <Dialog open={open === "try"} onOpenChange={(o) => !o && close()}>
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
          <ApiTryForm connection={connection} />
        </DialogContent>
      </Dialog>
      <Dialog open={open === "tools"} onOpenChange={(o) => !o && close()}>
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
          <ToolsForm connection={connection} onDone={close} />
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
