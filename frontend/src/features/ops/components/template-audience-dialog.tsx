import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { cn } from "cn"
import type { TemplateAudience } from "../types"

/** Hedef seçimi (SK): bütün kurumlar ya da kısa adla seçili kurumlar. Katalog editörü kurum listesini göremez;
 * kısa adı kurumdan / operatörden alır, bilinmeyen kısa ad backend'de reddedilir (template_audience_invalid). */
export function TemplateAudienceDialog({
  trigger,
  title,
  description,
  confirmLabel,
  initial,
  pending,
  error,
  onConfirm,
  onReset,
}: {
  trigger: ReactNode
  title: string
  description: string
  confirmLabel: string
  initial: { audience: TemplateAudience; tenants: string[] }
  pending: boolean
  error: unknown
  onConfirm: (value: { audience: TemplateAudience; tenants: string[] }, close: () => void) => void
  onReset: () => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [audience, setAudience] = useState(initial.audience)
  const [tenants, setTenants] = useState(initial.tenants.join(", "))
  const [shown, setShown] = useState({ title, description }) // kapanış animasyonunda sürüm numarası değişmesin
  const list = [...new Set(tenants.split(/[\s,]+/).map((s) => s.trim().toLowerCase()))].filter(Boolean)
  const invalid = audience === "selected" && list.length === 0
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (pending) return
        setOpen(next)
        if (next) {
          setShown({ title, description })
          setAudience(initial.audience)
          setTenants(initial.tenants.join(", "))
        } else onReset()
      }}
    >
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{shown.title}</DialogTitle>
          <DialogDescription>{shown.description}</DialogDescription>
        </DialogHeader>
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-1 text-sm font-medium">{t("Hedef")}</legend>
          {(
            [
              ["all", t("Bütün kurumlar"), t("Yeni kurumlar da görür.")],
              ["selected", t("Seçili kurumlar"), t("Yalnızca aşağıdaki kısa adlar.")],
            ] as const
          ).map(([value, label, hint]) => (
            <label
              key={value}
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150 has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                audience === value ? "border-primary bg-primary/5" : "hover:bg-accent/50"
              )}
            >
              <input
                type="radio"
                name="sablon-hedef"
                value={value}
                checked={audience === value}
                onChange={() => setAudience(value)}
                className="mt-1 accent-primary"
              />
              <span className="flex flex-col">
                <span className="text-sm font-medium">{label}</span>
                <span className="text-xs text-muted-foreground">{hint}</span>
              </span>
            </label>
          ))}
        </fieldset>
        {audience === "selected" && (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="sablon-kurumlar">{t("Kurum kısa adları")}</Label>
            <Textarea
              id="sablon-kurumlar"
              value={tenants}
              onChange={(e) => setTenants(e.target.value)}
              spellCheck={false}
              translate="no"
              aria-invalid={invalid}
              aria-describedby="sablon-kurumlar-yardim"
              placeholder="yazgan, acme"
              className="font-mono text-[13px]"
            />
            <p
              id="sablon-kurumlar-yardim"
              className={invalid ? "text-xs text-destructive" : "text-xs text-muted-foreground"}
            >
              {t("Virgülle ya da satırla ayır. En az bir kurum.")}
            </p>
          </div>
        )}
        {error != null && (
          <p role="alert" className="text-sm break-words text-destructive">
            {errorMessage(error)}
          </p>
        )}
        <DialogFooter>
          <Button variant="outline" disabled={pending} onClick={() => setOpen(false)}>
            {t("Vazgeç")}
          </Button>
          <Button
            disabled={pending || invalid}
            onClick={() => onConfirm({ audience, tenants: audience === "all" ? [] : list }, () => setOpen(false))}
          >
            {pending ? t("Kaydediliyor…") : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
