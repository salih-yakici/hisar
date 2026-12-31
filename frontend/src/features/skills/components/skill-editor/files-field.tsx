/** Skill'in ek dosyaları (ADR-045, DYS): sürükle-bırak, dosya seçme, boş dosya; satırda yol, boyut, içerik, değiştir. */
import { useId, useRef, useState } from "react"
import { useFieldArray, useWatch, type UseFormReturn } from "react-hook-form"
import { FileCodeIcon, FileTextIcon, UploadIcon, XIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { cn } from "cn"

import { DropZone } from "@/components/shared/drop-zone"
import { InlineError } from "@/components/shared/inline-error"
import { WarningNote } from "@/components/shared/warning-note"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { isScript, missingFiles } from "@/features/skills/files"
import { useSkillFiles } from "@/features/skills/hooks/use-skill-files"
import { FILE_EXTENSIONS, bytesOf, plainText, type SkillValues } from "@/features/skills/schemas"
import { formatBytes, formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"

type Form = UseFormReturn<SkillValues>
const ACCEPT = FILE_EXTENSIONS.map((e) => `.${e}`).join(",")
/** Ekranda .yaml yeter; .yml da kabul edilir. */
const SHOWN_TYPES = FILE_EXTENSIONS.filter((e) => e !== "yml")
  .map((e) => `.${e}`)
  .join(" ")

export function FilesField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const pickRef = useRef<HTMLButtonElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const hintId = useId()
  const rows = useFieldArray({ control: form.control, name: "files" })
  const [kind, body, slug, files] = useWatch({ control: form.control, name: ["kind", "body", "slug", "files"] })
  const { rejected, isReplaced, take, addBlank } = useSkillFiles(form, rows, limits)
  const errors = form.formState.errors.files
  const listError = errors?.root?.message ?? errors?.message
  if (kind === "format" && rows.fields.length === 0) return null
  const disabled = kind === "format" || form.formState.isSubmitting
  const missing = kind === "format" ? [] : missingFiles(body, slug, files)
  return (
    <section className="flex flex-col gap-3" aria-labelledby="sk-files">
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <div className="max-w-prose">
          <h2 id="sk-files" className="text-sm font-medium">
            {t("Ek dosyalar")} <span className="font-normal text-muted-foreground">{t("isteğe bağlı")}</span>
          </h2>
          <p className="text-xs text-muted-foreground">
            {t(
              "Şablon, kontrol listesi, örnek ya da betik. Asistan gerektiğinde okur; betikler, kod çalıştırması açık asistanda çalışır."
            )}
          </p>
        </div>
        {files.length > 0 && (
          <span className="text-xs text-muted-foreground tabular-nums">
            {t("{{n}} / {{max}} dosya · {{size}}", {
              n: formatNumber(files.length),
              max: formatNumber(limits.skill_files_max),
              size: formatBytes(files.reduce((sum, f) => sum + bytesOf(f.text), 0)),
            })}
          </span>
        )}
      </div>
      {missing.length > 0 && (
        <div role="status" className="flex flex-col gap-2">
          {missing.map((path) => (
            <WarningNote key={path}>
              <Trans
                i18nKey="Yönergede <code>{{path}}</code> geçiyor ama bu dosya ekli değil. Asistan onu bulamaz."
                values={{ path }}
                components={{ code: <span className="font-mono" /> }}
              />
            </WarningNote>
          ))}
        </div>
      )}
      <DropZone
        inputRef={inputRef}
        accept={ACCEPT}
        onFiles={(list) => void (!disabled && take(list))}
        className="flex-wrap items-center gap-x-4 gap-y-3 p-4"
      >
        <UploadIcon aria-hidden className="size-5 shrink-0 text-primary" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{t("Dosyaları buraya bırak")}</p>
          <p id={hintId} className="text-xs text-muted-foreground">
            {t("Metin dosyaları: {{types}} · en çok {{max}} dosya, toplam {{size}}", {
              types: SHOWN_TYPES,
              max: formatNumber(limits.skill_files_max),
              size: formatBytes(limits.skill_total_max_bytes),
            })}
          </p>
        </div>
        <div className="flex w-full flex-wrap gap-2 sm:w-auto">
          <Button
            ref={pickRef}
            type="button"
            className="max-sm:h-11"
            disabled={disabled}
            onClick={() => inputRef.current?.click()}
            aria-describedby={hintId}
          >
            {t("Dosya seç")}
          </Button>
          <Button
            type="button"
            variant="outline"
            className="max-sm:h-11"
            disabled={disabled || files.length >= limits.skill_files_max}
            onClick={addBlank}
          >
            {t("Boş dosya yaz")}
          </Button>
        </div>
      </DropZone>
      {listError && <InlineError className="text-xs">{t(listError)}</InlineError>}
      {rejected.length > 0 && (
        <InlineError as="div" className="flex flex-col gap-1 text-label break-words">
          {rejected.map((r, i) => (
            <p key={i}>
              {r.name}: {r.reason}
            </p>
          ))}
        </InlineError>
      )}
      {rows.fields.length > 0 && (
        <ul className="flex flex-col divide-y rounded-lg border" aria-labelledby="sk-files">
          {rows.fields.map((field, i) => (
            <FileRow
              key={field.id}
              form={form}
              index={i}
              file={files[i] ?? field}
              replaced={isReplaced(field.id)}
              disabled={disabled}
              onReplace={(file) => void take([file], field.id)}
              onRemove={() => {
                rows.remove(i)
                pickRef.current?.focus()
              }}
            />
          ))}
        </ul>
      )}
    </section>
  )
}

function FileRow({
  form,
  index,
  file,
  replaced,
  disabled,
  onReplace,
  onRemove,
}: {
  form: Form
  index: number
  file: SkillValues["files"][number]
  replaced: boolean
  disabled: boolean
  onReplace: (file: File) => void
  onRemove: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [open, setOpen] = useState(file.text === "")
  const { path, text } = file
  const errors = form.formState.errors.files?.[index]
  const error = errors?.path?.message
  const textError = errors?.text?.message
  const Icon = isScript(path) ? FileCodeIcon : FileTextIcon
  const toggle = open ? t("Kapat") : t("İçerik")
  return (
    <li className="flex flex-col gap-3 p-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <span
          aria-hidden
          className={cn(
            "flex size-9 shrink-0 items-center justify-center rounded-md",
            isScript(path) ? "bg-accent-soft text-primary" : "bg-secondary text-muted-foreground"
          )}
        >
          <Icon className="size-4" />
        </span>
        <div className="flex min-w-0 flex-1 basis-48 flex-col gap-0.5">
          <Input
            aria-label={t("Dosya yolu")}
            aria-invalid={!!error}
            aria-describedby={error ? `${id}-meta ${id}-error` : `${id}-meta`}
            className="h-7 border-transparent bg-transparent px-1.5 font-mono text-label shadow-none hover:border-input dark:bg-transparent"
            {...form.register(`files.${index}.path`)}
          />
          <span id={`${id}-meta`} className="px-1.5 text-xs text-muted-foreground tabular-nums">
            {[
              formatBytes(bytesOf(text)),
              t("{{count}} satır", { count: text ? plainText(text).split("\n").length : 0 }),
              replaced && t("Yeni içerikle değişti"),
            ]
              .filter(Boolean)
              .join(" · ")}
          </span>
          {error && (
            <span id={`${id}-error`} className="px-1.5 text-xs text-destructive">
              {t(error)}
            </span>
          )}
          {/* İçerik hatası satırda: içerik kapalıyken de görünür (TPD) */}
          {textError && (
            <span id={`${id}-text-error`} className="px-1.5 text-xs text-destructive">
              {t(textError)}
            </span>
          )}
        </div>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="max-sm:h-11"
            aria-expanded={open}
            aria-label={`${path}: ${toggle}`}
            aria-describedby={textError ? `${id}-text-error` : undefined}
            onClick={() => setOpen(!open)}
          >
            {toggle}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="max-sm:h-11"
            disabled={disabled}
            aria-label={`${path}: ${t("Değiştir")}`}
            onClick={() => inputRef.current?.click()}
          >
            {t("Değiştir")}
          </Button>
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT}
            className="sr-only"
            tabIndex={-1}
            aria-hidden
            onChange={(e) => {
              const picked = e.target.files?.[0]
              e.target.value = ""
              if (picked) onReplace(picked)
            }}
          />
          <Button
            type="button"
            variant="outline"
            size="icon-sm"
            className="max-sm:size-11"
            aria-label={t("{{path}}: kaldır", { path })}
            onClick={onRemove}
          >
            <XIcon aria-hidden />
          </Button>
        </div>
      </div>
      {open && (
        <Textarea
          rows={9}
          aria-label={t("{{path}} içeriği", { path })}
          aria-invalid={!!textError}
          aria-describedby={textError ? `${id}-text-error` : undefined}
          className="field-sizing-fixed font-mono text-label"
          {...form.register(`files.${index}.text`, { deps: "files" })} // toplam boyut hatası da yenilenir
        />
      )}
    </li>
  )
}
