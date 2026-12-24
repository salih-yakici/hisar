import { useRef, useState } from "react"
import { MoreHorizontalIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { errorMessage } from "@/lib/errors"
import { formatBytes } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { PresentationTemplate } from "../api"
import { useDeleteTemplate, useRemoveTemplateLogo, useSetTemplateLogo, useUpdateTemplate } from "../hooks"
import { LOGO_ACCEPT, isLogoFile } from "../schemas"
import { RenameTemplateDialog } from "./rename-template-dialog"

/** Satır işlemleri: varsayılan, ad, logo (PNG / JPEG, kapak ve kapanış slaytında), silme (onaylı, geri alınamaz). */
export function TemplateActions({ template }: { template: PresentationTemplate }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const update = useUpdateTemplate()
  const remove = useDeleteTemplate()
  const setLogo = useSetTemplateLogo()
  const removeLogo = useRemoveTemplateLogo()
  const [dialog, setDialog] = useState<"rename" | "delete" | null>(null)
  const logoInput = useRef<HTMLInputElement>(null)
  const fail = (error: unknown) => toast.error(errorMessage(error))

  const toggleDefault = () =>
    update.mutate(
      { id: template.id, body: { is_default: !template.is_default } },
      {
        onSuccess: (tpl) =>
          toast.success(
            tpl.is_default
              ? t("“{{name}}” varsayılan şablon oldu.", { name: tpl.name })
              : t("Varsayılan kaldırıldı; sunumlar Hisar şablonuyla çizilir.")
          ),
        onError: fail,
      }
    )
  const uploadLogo = (file: File | undefined) => {
    if (!file) return
    const max = limits.presentation_logo_max_bytes
    if (!isLogoFile(file)) return void toast.error(t("Logo PNG ya da JPEG olmalı."))
    if (file.size > max) return void toast.error(t("Logo {{max}} sınırını aşıyor.", { max: formatBytes(max) }))
    setLogo.mutate({ id: template.id, file }, { onSuccess: () => toast.success(t("Logo kaydedildi.")), onError: fail })
  }

  return (
    <>
      <input
        ref={logoInput}
        type="file"
        accept={LOGO_ACCEPT}
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          uploadLogo(e.target.files?.[0])
          e.target.value = ""
        }}
      />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" aria-label={t("{{name}} işlemleri", { name: template.name })}>
            <MoreHorizontalIcon aria-hidden className="size-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={toggleDefault}>
            {template.is_default ? t("Varsayılanı kaldır") : t("Varsayılan yap")}
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => setDialog("rename")}>{t("Yeniden adlandır")}</DropdownMenuItem>
          <DropdownMenuItem onSelect={() => logoInput.current?.click()}>
            {template.has_logo ? t("Logoyu değiştir") : t("Logo yükle")}
          </DropdownMenuItem>
          {template.has_logo && (
            <DropdownMenuItem
              onSelect={() =>
                removeLogo.mutate(template.id, {
                  onSuccess: () => toast.success(t("Logo kaldırıldı.")),
                  onError: fail,
                })
              }
            >
              {t("Logoyu kaldır")}
            </DropdownMenuItem>
          )}
          <DropdownMenuSeparator />
          <DropdownMenuItem variant="destructive" onSelect={() => setDialog("delete")}>
            {t("Sil")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <RenameTemplateDialog
        template={template}
        open={dialog === "rename"}
        onOpenChange={(open) => setDialog(open ? "rename" : null)}
      />
      <ConfirmDialog
        open={dialog === "delete"}
        onOpenChange={(open) => setDialog(open ? "delete" : null)}
        title={t("“{{name}}” silinsin mi?", { name: template.name })}
        description={
          template.is_default
            ? t("Bu varsayılan şablon. Silinince sunumlar Hisar şablonuyla çizilir. İşlem geri alınamaz.")
            : t("Şablon ve logosu silinir. İşlem geri alınamaz.")
        }
        confirmLabel={t("Şablonu sil")}
        pendingLabel={t("Siliniyor…")}
        destructive
        mutation={remove}
        onConfirm={(close) =>
          remove.mutate(template.id, {
            onSuccess: () => {
              close()
              toast.success(t("“{{name}}” silindi.", { name: template.name }))
            },
          })
        }
      />
    </>
  )
}
