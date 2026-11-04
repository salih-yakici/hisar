import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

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
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { numberFormat } from "@/lib/format"
import { useResetTenantLimit, useSetTenantLimit } from "../hooks"
import type { OpsLimit } from "../types"
import { LABELS, show } from "./limit-labels"

/** Kısıtı değiştir ya da önerilene dön: tek seferde en çok iki katı, gerekçe zorunlu (denetim kaydı). */
export function LimitDialog({
  slug,
  row,
  reset = false,
  onClose,
}: {
  slug: string
  row: OpsLimit
  reset?: boolean
  onClose: () => void
}) {
  const { t } = useTranslation()
  const set = useSetTenantLimit()
  const back = useResetTenantLimit()
  const [value, setValue] = useState(String(row.effective))
  const [reason, setReason] = useState("")
  const mutation = reset ? back : set
  const parsed = Number(value)
  const invalid = !reset && (!Number.isInteger(parsed) || parsed < 0 || parsed > row.max_allowed)
  const short = reason.trim().length < 3
  const label = t(LABELS[row.key]?.[0] ?? row.key)
  const submit = () => {
    const done = () => {
      toast.success(t("{{label}} güncellendi.", { label }))
      onClose()
    }
    if (reset) back.mutate({ slug, key: row.key, reason }, { onSuccess: done })
    else set.mutate({ slug, key: row.key, value: parsed, reason }, { onSuccess: done })
  }
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (!invalid && !short) submit()
          }}
        >
          <DialogHeader>
            <DialogTitle>{reset ? t("{{label}}: varsayılana dön", { label }) : label}</DialogTitle>
            <DialogDescription>
              {reset
                ? t("Kurum platform varsayılanını ({{value}}) izler.", { value: show(row.key, row.default) })
                : t("Şu an {{current}}. Tek seferde en çok {{max}}.", {
                    current: show(row.key, row.effective),
                    max: show(row.key, row.max_allowed),
                  })}
            </DialogDescription>
          </DialogHeader>
          {!reset && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="limit-value">{t("Yeni değer")}</Label>
              <Input
                id="limit-value"
                inputMode="numeric"
                value={value}
                onChange={(e) => setValue(e.target.value.replace(/\D/g, ""))}
                aria-invalid={invalid}
              />
              {invalid && (
                <p className="text-[13px] text-destructive">
                  {t("0 ile {{max}} arasında tam sayı gir.", { max: numberFormat().format(row.max_allowed) })}
                </p>
              )}
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="limit-reason">{t("Gerekçe")}</Label>
            <Textarea
              id="limit-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={t("ör. kurum uzun sözleşmelerle çalışıyor, geçmiş kırpılıyor")}
            />
          </div>
          {mutation.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(mutation.error)}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={invalid || short || mutation.isPending}>
              {mutation.isPending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
