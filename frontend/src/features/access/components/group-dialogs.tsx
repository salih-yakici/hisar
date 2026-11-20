import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { useCreateGroup, useDeleteGroup } from "../hooks/use-access"
import { groupSchema, type GroupFormValues } from "../schemas"
import type { TenantGroup } from "../types"

/**
 * Grup aç: kök grup ya da `parent`'ın alt grubu (YT3 K4); ad tek segment, yol üst grubun yolu + ad. Derinlik sınırı
 * sunucuda (`group_depth_max`, aşılırsa `group_too_deep`). Form diyalog içeriğinde: her açılışta temiz başlar.
 */
export function CreateGroupDialog({
  open,
  parent = null,
  onOpenChange,
}: {
  open: boolean
  parent?: string | null
  onOpenChange: (open: boolean) => void
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <CreateGroupForm parent={parent} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

function CreateGroupForm({ parent, onDone }: { parent: string | null; onDone: () => void }) {
  const { t } = useTranslation()
  const create = useCreateGroup()
  const form = useForm<GroupFormValues>({
    resolver: zodResolver(groupSchema),
    defaultValues: { name: "" },
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const onSubmit = form.handleSubmit(({ name }) => {
    if (create.isPending) return
    create.mutate(
      { name, parent },
      {
        onSuccess: (g) => (toast.success(t("“{{name}}” grubu açıldı.", { name: g.name })), onDone()),
        onError: (error) =>
          applyServerError(form, error, { group_exists: "name", group_limit_reached: "name", group_too_deep: "name" }, [
            "name",
          ]),
      }
    )
  })
  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle className="break-all">
          {parent ? t("“{{parent}}” altında grup aç", { parent }) : t("Grup aç")}
        </DialogTitle>
        <DialogDescription>
          {parent
            ? t("Alt grup üst grubun rollerini ve asistan / koleksiyon erişimini devralır; üyeleri ayrıca eklenir.")
            : t("Gruba kişi ekleyip rol verirsin; asistan ve koleksiyon erişimi de grupla açılır.")}
        </DialogDescription>
      </DialogHeader>
      <FormField
        id="group-name"
        label={t("Ad")}
        error={errors.name?.message}
        help={
          parent
            ? t("Yolu “{{parent}}/ad” olur. Grup sonradan yeniden adlandırılamaz ve taşınamaz.", { parent })
            : t("Küçük harf, rakam, - ve _ (örnek: finans, departman). Sonradan yeniden adlandırılamaz.")
        }
      >
        {(aria) => (
          <Input
            id="group-name"
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            maxLength={41}
            {...aria}
            {...form.register("name")}
          />
        )}
      </FormField>
      {errors.root && (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? t("Açılıyor…") : t("Grubu aç")}
        </Button>
      </DialogFooter>
    </form>
  )
}

const detail = (error: unknown, field: string) =>
  error instanceof ApiError ? Number(error.details.find((d) => d.field === field)?.issue ?? 0) : 0

/** Sunucunun döndürdüğü kullanım sayıları (YT3: ağaçtaki üye, rol, alt grup ve kaynak türleri). */
const USAGE: { field: string; label: string }[] = [
  { field: "members", label: k("{{count}} üye") },
  { field: "roles", label: k("{{count}} rol") },
  { field: "subgroups", label: k("{{count}} alt grup") },
  { field: "assistants", label: k("{{count}} asistan") },
  { field: "collections", label: k("{{count}} koleksiyon") },
  { field: "connections", label: k("{{count}} bağlantı") },
  { field: "installations", label: k("{{count}} kurulu ajan") },
  { field: "voices", label: k("{{count}} ses") },
]

function UsageList({ error }: { error: unknown }) {
  const { t } = useTranslation()
  const items = USAGE.filter((u) => detail(error, u.field) > 0)
  if (!items.length) return null
  return (
    <ul className="flex list-disc flex-col gap-0.5 pl-5 text-sm" aria-label={t("Grubun kullanımı")}>
      {items.map((u) => (
        <li key={u.field}>{t(u.label, { count: detail(error, u.field) })}</li>
      ))}
    </ul>
  )
}

/**
 * K8: önce onaysız silinir; ağaçta üye, rol, alt grup ya da kaynak kullanımı varsa sunucu sayıları döner
 * (`group_in_use`) ve ekran onay ister (`force`): kaynakların erişim listelerinden yol ve alt yolları çıkar. Bir
 * kaynağın tek kullanır grubu hiç silinmez (`group_sole_access`, YT3: silinse kaynak kurumdaki herkese açılırdı):
 * ne yapılacağı sayılarla söylenir.
 */
export function DeleteGroupDialog({
  group,
  onOpenChange,
}: {
  group: TenantGroup | null
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const remove = useDeleteGroup()
  const code = remove.error instanceof ApiError ? remove.error.code : null
  const inUse = code === "group_in_use"
  const sole = code === "group_sole_access"

  const confirm = () => {
    if (!group) return
    remove.mutate(
      { name: group.name, force: inUse },
      {
        onSuccess: () => {
          toast.success(t("“{{name}}” grubu silindi.", { name: group.name }))
          onOpenChange(false)
        },
      }
    )
  }

  return (
    <AlertDialog
      open={!!group}
      onOpenChange={(next) => {
        if (remove.isPending) return
        onOpenChange(next)
        if (!next) remove.reset()
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-all">
            {t("“{{name}}” grubu silinsin mi?", { name: group?.name ?? "" })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Grup alt gruplarıyla birlikte Keycloak'tan silinir; üyeler bu gruplardan gelen izinleri en geç 5 dakikada kaybeder."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {inUse && (
          <div role="alert" className="flex flex-col gap-2 text-sm text-warning">
            <p>{t("Grup ağacı kullanılıyor:")}</p>
            <UsageList error={remove.error} />
            <p>
              {t(
                "Onaylarsan grup ve alt grupları asistan, koleksiyon, bağlantı ve seslerin erişim listelerinden de çıkar."
              )}
            </p>
          </div>
        )}
        {sole && (
          <div role="alert" className="flex flex-col gap-2 text-sm text-destructive">
            <p>
              {t(
                "Bu grup (ya da alt grubu) bazı kaynakların tek “Kullananlar” grubu. Silinirse liste boşalır ve kaynak kurumdaki herkese açılır; bu yüzden silinmez."
              )}
            </p>
            <UsageList error={remove.error} />
            <p>
              {t(
                "Önce bu kaynakların erişimini değiştir (başka bir grup ekle ya da kaynağı arşivle), sonra yeniden dene."
              )}
            </p>
            <p className="flex flex-wrap gap-x-3">
              {detail(remove.error, "assistants") > 0 && (
                <Link to="/assistants" className="font-medium text-primary underline-offset-4 hover:underline">
                  {t("Asistanlara git")}
                </Link>
              )}
              {detail(remove.error, "collections") > 0 && (
                <Link to="/collections" className="font-medium text-primary underline-offset-4 hover:underline">
                  {t("Koleksiyonlara git")}
                </Link>
              )}
              {detail(remove.error, "connections") > 0 && (
                <Link
                  to="/mcp"
                  search={{ tab: "connections" }}
                  className="font-medium text-primary underline-offset-4 hover:underline"
                >
                  {t("Bağlantılara git")}
                </Link>
              )}
              {detail(remove.error, "voices") > 0 && (
                <Link to="/voice/library" className="font-medium text-primary underline-offset-4 hover:underline">
                  {t("Ses kütüphanesine git")}
                </Link>
              )}
            </p>
          </div>
        )}
        {remove.isError && !inUse && !sole && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{sole ? t("Kapat") : t("Vazgeç")}</AlertDialogCancel>
          {!sole && (
            <Button variant="destructive" onClick={confirm} disabled={remove.isPending}>
              {remove.isPending ? t("Siliniyor…") : inUse ? t("Yine de sil") : t("Grubu sil")}
            </Button>
          )}
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
