import { useRef, useState } from "react"
import type { DragEvent } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { cn } from "cn"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { useIdempotencyKey } from "@/hooks/use-idempotency-key"
import { formatBytes, formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useUploadTemplate } from "../hooks"
import { TEMPLATE_ACCEPT, isTemplateFile } from "../schemas"

/**
 * Şablon yükleme (maket: sürükle-bırak alanı ve hata kutusu). Tür ve boyut burada ön denetimdir; asıl denetim
 * docgen-service'te (makro, dış bağlantı, slayt, yerleşim) ve red nedeni hata kutusunda Türkçe görünür.
 * `zone`: dolu listede sürükle-bırak alanı; boş durumda yalnızca düğme. `disabledBy`: yükleme pasif (sunum motoru
 * kapalı); değeri nedeni açıklayan öğenin kimliği, düğmenin açıklaması olur.
 */
export function TemplateUpload({
  count,
  zone = false,
  disabledBy,
}: {
  count: number
  zone?: boolean
  disabledBy?: string
}) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const maxBytes = limits.presentation_template_max_bytes
  const maxCount = limits.presentation_templates_per_tenant
  const upload = useUploadTemplate()
  const idempotency = useIdempotencyKey()
  const input = useRef<HTMLInputElement>(null)
  // Sonucu belirsiz kalan dosya: yeniden seçilirse aynı anahtarla gider
  const unsettled = useRef<string | null>(null)
  const [local, setLocal] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const full = maxCount > 0 && count >= maxCount
  const off = disabledBy !== undefined

  const send = (file: File | undefined) => {
    if (!file || off || upload.isPending) return
    upload.reset()
    setLocal(null)
    if (!isTemplateFile(file)) return setLocal(t("Yalnızca .pptx ya da .potx şablon dosyası yüklenir."))
    if (file.size > maxBytes)
      return setLocal(
        t("Dosya {{max}} sınırını aşıyor. Görselleri sıkıştırıp yeniden dene.", { max: formatBytes(maxBytes) })
      )
    const id = `${file.name}:${file.size}:${file.lastModified}`
    const idempotencyKey = unsettled.current === id ? idempotency.key : idempotency.renew()
    unsettled.current = id
    upload.mutate(
      { file, idempotencyKey },
      {
        onSuccess: (tpl) => {
          unsettled.current = null
          toast.success(t("“{{name}}” yüklendi.", { name: tpl.name }))
        },
        onError: idempotency.afterError,
      }
    )
  }
  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    if (!full && !off) send(e.dataTransfer.files[0])
  }

  const button = (
    <Button
      onClick={() => input.current?.click()}
      disabled={full || off || upload.isPending}
      aria-describedby={disabledBy}
    >
      {upload.isPending ? t("Yükleniyor…") : count === 0 ? t("İlk şablonunu yükle") : t("Şablon yükle")}
    </Button>
  )
  return (
    <div className="flex flex-col gap-3">
      <input
        ref={input}
        type="file"
        accept={TEMPLATE_ACCEPT}
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          send(e.target.files?.[0])
          e.target.value = ""
        }}
      />
      {zone ? (
        <div
          onDragOver={(e) => {
            e.preventDefault()
            if (!off) setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            "flex flex-col items-center gap-2 rounded-xl border-2 border-dashed p-5 text-center text-sm text-muted-foreground transition-colors",
            dragging && "border-primary bg-primary/5",
            off && "opacity-60"
          )}
        >
          <span className="font-medium text-foreground">{t(".pptx ya da .potx dosyasını sürükle ya da seç")}</span>
          <span>
            {t("Yalnızca yerleşimleri olan şablon · en çok {{max}} · makro ve dış bağlantı kabul edilmez", {
              max: formatBytes(maxBytes),
            })}
          </span>
          {button}
        </div>
      ) : (
        <div>{button}</div>
      )}
      {full && (
        <p className="text-label text-muted-foreground">
          {t("En çok {{max}} şablon yüklenebilir. Yenisi için kullanmadığın bir şablonu sil.", {
            max: formatNumber(maxCount),
          })}
        </p>
      )}
      <InlineError className="rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2" error={upload.error}>
        {local ?? undefined}
      </InlineError>
    </div>
  )
}
