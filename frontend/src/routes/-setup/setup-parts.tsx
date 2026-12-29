import { useRef, useState, type ReactNode, type Ref } from "react"
import { UploadIcon } from "lucide-react"
import type { UseFormReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { Button } from "@/components/ui/button"
import { REVIEW, type SetupValues } from "./draft"

export interface StepProps {
  form: UseFormReturn<SetupValues>
  org: string
  onBack: () => void
  onSkip: () => void
}

const PILL = "h-12 rounded-full px-6 text-base max-md:h-12 max-sm:px-5"

/** Adımın başlığı; odak adım değişince başlığa gelir (ilk adımda ad alanına). */
export function StepHead({ step, title, lead }: { step: number; title: string; lead: string }) {
  const { t } = useTranslation()
  return (
    <div>
      <p className="text-label text-(--lp-label) tabular-nums">
        {step === REVIEW
          ? t("Son bakış")
          : step === 0
            ? t("Adım {{step}} / {{total}}", { step: step + 1, total: REVIEW })
            : t("Adım {{step}} / {{total}}, isteğe bağlı", { step: step + 1, total: REVIEW })}
      </p>
      <div aria-hidden className="setup-bars">
        {Array.from({ length: REVIEW }, (_, n) => (
          <i key={n} data-on={n <= step || undefined} />
        ))}
      </div>
      <h1 tabIndex={-1} className="setup-heading mt-2 outline-none">
        {title}
      </h1>
      <p className="mt-2.5 max-w-prose text-muted-foreground">{lead}</p>
    </div>
  )
}

export function StepActions({
  next,
  disabled,
  onBack,
  onSkip,
}: {
  next: string
  disabled?: boolean
  onBack?: () => void
  onSkip?: () => void
}) {
  const { t } = useTranslation()
  return (
    <div className="setup-actions">
      {onBack && (
        <Button type="button" variant="secondary" className={PILL} disabled={disabled} onClick={onBack}>
          {t("Geri")}
        </Button>
      )}
      <span className="flex-1" />
      {onSkip && (
        <Button
          type="button"
          variant="ghost"
          className={cn(PILL, "px-4 text-muted-foreground max-sm:px-2")}
          onClick={onSkip}
        >
          {t("Şimdilik geç")}
        </Button>
      )}
      <Button type="submit" className={PILL} disabled={disabled}>
        {next}
      </Button>
    </div>
  )
}

/** Dosya seçme düğmesi; dosya üstüne bırakılabilir. */
export function FileDrop({
  title,
  hint,
  accept,
  multiple,
  disabled,
  onFiles,
  ref,
}: {
  title: ReactNode
  hint: string
  accept: string
  multiple?: boolean
  disabled?: boolean
  onFiles: (files: File[]) => void
  ref?: Ref<HTMLButtonElement>
}) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  return (
    <>
      <button
        ref={ref}
        type="button"
        className="setup-drop"
        data-over={over || undefined}
        disabled={disabled}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          onFiles([...e.dataTransfer.files])
        }}
      >
        <UploadIcon aria-hidden className="size-6 shrink-0 text-(--iris-1)" />
        <span>
          {title}
          <span className="block text-label text-(--text-subtle)">{hint}</span>
        </span>
      </button>
      <input
        ref={input}
        type="file"
        multiple={multiple}
        accept={accept}
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          onFiles([...(e.target.files ?? [])])
          e.target.value = ""
        }}
      />
    </>
  )
}
