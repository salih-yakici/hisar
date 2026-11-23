import { useEffect, useId, useMemo, useRef, useState } from "react"
import { CheckIcon, RotateCcwIcon, UploadIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { AssistantAvatar, PRESET_AVATARS } from "@/components/shared/assistant-avatar"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { k, translate } from "@/lib/i18n"
import { InlineError } from "@/components/shared/inline-error"
import { blobUrl } from "@/lib/download"
import { AVATAR_MAX_MB, AVATAR_MIN_SIDE } from "@/lib/avatar-limits"

const MAX_MB = AVATAR_MAX_MB
const MAX_BYTES = MAX_MB * 1024 * 1024
const MIN_SIDE = AVATAR_MIN_SIDE
const MAX_ASPECT = 1.25
const TYPES = ["image/png", "image/jpeg", "image/webp"]

/** Yükleme standartları (ADR-039) — sunucu da aynı kuralla denetler. */
const avatarRules = () =>
  translate(
    "PNG, JPEG ya da WebP · en fazla {{max}} MB · en az {{min}}×{{min}} piksel · kareye yakın. Görsel kare kırpılır.",
    {
      max: MAX_MB,
      min: MIN_SIDE,
    }
  )

/** Seçilen dosyayı sunucuya göndermeden denetler (hızlı geri bildirim); kabul edilirse null. */
export async function checkAvatarFile(file: File): Promise<string | null> {
  if (!TYPES.includes(file.type)) return k("Yalnızca PNG, JPEG ya da WebP görsel yüklenebilir.")
  if (file.size > MAX_BYTES) return translate("Görsel en fazla {{max}} MB olabilir.", { max: MAX_MB })
  const size = await new Promise<{ w: number; h: number } | null>((resolve) => {
    const url = blobUrl(file)
    const img = new Image()
    img.onload = () => {
      resolve({ w: img.naturalWidth, h: img.naturalHeight })
      URL.revokeObjectURL(url)
    }
    img.onerror = () => {
      resolve(null)
      URL.revokeObjectURL(url)
    }
    img.src = url
  })
  if (!size) return k("Görsel okunamadı.")
  if (Math.min(size.w, size.h) < MIN_SIDE)
    return translate("Görsel en az {{min}}×{{min}} piksel olmalı.", { min: MIN_SIDE })
  if (Math.max(size.w, size.h) / Math.min(size.w, size.h) > MAX_ASPECT) return k("Görsel kareye yakın olmalı.")
  return null
}

/**
 * Asistan avatarı seçici (ADR-039): 40 hazır YZ avatarı (radyo grubu, ok tuşlarıyla), kendi görselini yükle,
 * varsayılana dön. Kaydetme çağırandan: kayıtlı asistanda hemen uygulanır, yeni asistanda oluşturulunca.
 */
export function AvatarPicker({
  value,
  seed,
  name,
  assistantId,
  pendingFile,
  busy,
  error,
  onPreset,
  onUpload,
  onReset,
}: {
  /** `preset:…` | `upload:…` | null */
  value: string | null
  seed: string
  name: string
  assistantId?: string
  /** Yeni asistanda seçilmiş ama henüz yüklenmemiş dosya (önizleme) */
  pendingFile?: File | null
  busy?: boolean
  error?: unknown
  onPreset: (preset: string) => void
  onUpload: (file: File) => void
  onReset: () => void
}) {
  const { t } = useTranslation()
  const groupId = useId()
  const fileInput = useRef<HTMLInputElement>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const selected = value?.startsWith("preset:") ? value.slice(7) : null
  const preview = useMemo(() => (pendingFile ? blobUrl(pendingFile) : null), [pendingFile])
  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview])

  async function pick(file: File | undefined) {
    if (!file) return
    const problem = await checkAvatarFile(file)
    setFileError(problem)
    if (!problem) onUpload(file)
  }

  function onKey(e: React.KeyboardEvent<HTMLDivElement>, index: number) {
    const cols = 10
    const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }[e.key]
    if (move === undefined) return
    e.preventDefault()
    const next = (index + move + PRESET_AVATARS.length) % PRESET_AVATARS.length
    onPreset(PRESET_AVATARS[next])
    document.getElementById(`${groupId}-${next}`)?.focus()
  }

  return (
    <fieldset className="flex flex-col gap-3" disabled={busy}>
      <legend className="mb-1 text-sm font-medium">{t("Avatar")}</legend>
      <div className="flex flex-wrap items-center gap-4">
        {preview ? (
          <span className="relative inline-flex size-20 shrink-0">
            <img src={preview} alt="" className="size-full rounded-full object-cover ring-1 ring-border" />
          </span>
        ) : (
          <AssistantAvatar avatar={value} seed={seed} name={name || t("Asistan")} assistantId={assistantId} size="xl" />
        )}
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <p className="text-label text-muted-foreground">
            {t(
              "Sohbette asistanın cevaplarında ve kartında görünür. Hazır bir avatar seç ya da kendi görselini yükle."
            )}
          </p>
          <div className="flex flex-wrap gap-2">
            <input
              ref={fileInput}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(e) => {
                void pick(e.target.files?.[0])
                e.target.value = ""
              }}
            />
            <Button type="button" variant="outline" size="sm" onClick={() => fileInput.current?.click()}>
              <UploadIcon aria-hidden /> {t("Kendi görselini yükle")}
            </Button>
            {(value || pendingFile) && (
              <Button type="button" variant="ghost" size="sm" onClick={onReset}>
                <RotateCcwIcon aria-hidden /> {t("Varsayılana dön")}
              </Button>
            )}
          </div>
          <p className="text-xs text-muted-foreground">{avatarRules()}</p>
          {(fileError || error != null) && (
            <InlineError className="text-xs">{fileError ? t(fileError) : errorMessage(error)}</InlineError>
          )}
        </div>
      </div>
      <div
        role="radiogroup"
        aria-label={t("Hazır avatarlar")}
        className="grid grid-cols-5 gap-2 sm:grid-cols-8 lg:grid-cols-10"
      >
        {PRESET_AVATARS.map((preset, i) => {
          const active = preset === selected
          const focusable = active || (!selected && i === 0)
          return (
            <div
              key={preset}
              id={`${groupId}-${i}`}
              role="radio"
              aria-checked={active}
              aria-label={t("Hazır avatar {{n}}", { n: i + 1 })}
              tabIndex={focusable ? 0 : -1}
              onClick={() => onPreset(preset)}
              onKeyDown={(e) => {
                if (e.key === " " || e.key === "Enter") {
                  e.preventDefault()
                  onPreset(preset)
                } else onKey(e, i)
              }}
              className={cn(
                "relative flex aspect-square cursor-pointer items-center justify-center rounded-lg border outline-none hover:border-border-strong focus-visible:ring-3 focus-visible:ring-ring/50",
                active && "border-primary ring-1 ring-primary"
              )}
            >
              <AssistantAvatar avatar={`preset:${preset}`} seed={preset} name={name || t("Asistan")} size="md" />
              {active && (
                <CheckIcon
                  aria-hidden
                  className="absolute top-1 right-1 size-3.5 rounded-full bg-primary p-0.5 text-primary-foreground"
                />
              )}
            </div>
          )
        })}
      </div>
    </fieldset>
  )
}
