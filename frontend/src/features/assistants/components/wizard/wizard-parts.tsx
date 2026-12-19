/** Sihirbazın ortak parçaları: adım başlığı, açma kartı, yetenek bölümü, anahtarlı yetenek, özet satırı. */
import { useState } from "react"
import type { ReactNode } from "react"
import type { UseFormReturn } from "react-hook-form"
import { ChevronDownIcon } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { Switch } from "@/components/ui/switch"
import type { WizardValues } from "@/features/assistants/schemas"

export type Form = UseFormReturn<WizardValues>
export function StepHead({ title, body }: { title: string; body: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-sm text-muted-foreground">{body}</p>
    </div>
  )
}
export function ToggleCard({
  checked,
  onChange,
  title,
  body,
  badges,
  disabled,
}: {
  checked: boolean
  onChange: (on: boolean) => void
  title: string
  body: string
  badges?: ReactNode
  /** Pasif anahtar (ör. plan kapalıyken plan onayı): seçilemez, soluk görünür */
  disabled?: boolean
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150 has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-60 has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
        checked ? "border-primary/50 bg-primary/5" : !disabled && "hover:border-border-strong"
      )}
    >
      <input
        type="checkbox"
        className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="flex flex-col gap-0.5">
        <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
          {title}
          {badges}
        </span>
        <span className="text-xs text-muted-foreground">{body}</span>
      </span>
    </label>
  )
}
/**
 * Sihirbazda açılır kapanır bölüm (Yetenekler grupları, Davranış katları): başlıkta ad ve özet (seçili sayısı ya da
 * `summary`), tıklanınca içerik. Kapalı başlar (`defaultOpen` ilk çizimde açar); hata gelince açılır ve hata
 * düzelince de açık kalır (odak gizlenen alanda kalmasın); hata varken de kullanıcı kapatabilir (hata başlığın altında
 * her zaman görünür).
 */
export function CapabilitySection({
  id,
  icon: Icon,
  title,
  selected = 0,
  total,
  summary,
  defaultOpen = false,
  error,
  children,
}: {
  id: string
  icon: LucideIcon
  title: string
  selected?: number
  total?: number
  /** Başlık altındaki özet (verilirse seçili sayısının yerine; ör. Gelişmiş'in güncel değerleri) */
  summary?: string
  defaultOpen?: boolean
  error?: string
  children: ReactNode
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(defaultOpen || !!error)
  // Türetilmiş durum: yeni hata katı açar (bir kez); hata kalkınca açıklık korunur
  const [seenError, setSeenError] = useState(error)
  if (error !== seenError) {
    setSeenError(error)
    if (error) setOpen(true)
  }
  const expanded = open
  return (
    <section className={cn("rounded-xl border bg-card", error && "border-destructive/50")}>
      <button
        type="button"
        id={`${id}-title`}
        aria-expanded={expanded}
        aria-controls={id}
        onClick={() => setOpen(!expanded)}
        className="flex w-full items-center gap-3 rounded-xl px-4 py-3 text-left outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon aria-hidden className="size-4" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-sm font-medium">{title}</span>
          <span className="text-xs text-muted-foreground">
            {summary ??
              (selected > 0
                ? total != null
                  ? t("{{count}} / {{total}} seçili", { count: selected, total })
                  : t("{{count}} seçili", { count: selected })
                : t("Seçili yok"))}
          </span>
        </span>
        <ChevronDownIcon
          aria-hidden
          className={cn("size-4 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")}
        />
      </button>
      {error && <p className="px-4 pb-2 text-xs text-destructive">{t(error)}</p>}
      <fieldset id={id} hidden={!expanded} className="border-t px-4 py-4">
        <legend className="sr-only">{title}</legend>
        {children}
      </fieldset>
    </section>
  )
}
/**
 * Yetenekler adımında anahtarlı tek yetenek (kod çalıştırma, tarayıcı, ses kanalı, görüşme sonucu): kapalıyken tek
 * satır (ikon, ad, kısa açıklama, anahtar); açıkken uzun açıklama (`detail`) ve altında yeteneğin kendi ayarları
 * (`children`; kapalıyken de görünmesi gereken uyarıyı çağıran koşullar). Anahtarın erişilebilir adı `label`,
 * açıklamaları `aria-describedby` ile bağlı.
 */
export function CapabilityToggle({
  id,
  icon: Icon,
  tone = "primary",
  title,
  summary,
  detail,
  checked,
  onChange,
  disabled,
  className,
  children,
}: {
  id: string
  icon: LucideIcon
  tone?: "primary" | "voice"
  title: string
  summary: string
  detail?: string
  checked: boolean
  onChange: (on: boolean) => void
  disabled?: boolean
  className?: string
  children?: ReactNode
}) {
  const open = checked && !!detail
  return (
    <div className={cn("flex flex-col gap-2 rounded-lg border p-4", className)}>
      {/* Kapalıyken tek satır: ikon, metin ve anahtar ortada hizalı; açıkken uzun metin yukarıdan akar */}
      <div className={cn("flex justify-between gap-4", open ? "items-start" : "items-center")}>
        <div className={cn("flex min-w-0 gap-3", open ? "items-start" : "items-center")}>
          <span
            className={cn(
              "flex size-9 shrink-0 items-center justify-center rounded-lg",
              tone === "voice" ? "bg-voice/10 text-voice" : "bg-primary/10 text-primary"
            )}
          >
            <Icon aria-hidden className="size-4" />
          </span>
          <div className="flex min-w-0 flex-col gap-0.5">
            <label htmlFor={id} className="text-sm font-medium">
              {title}
            </label>
            <p id={`${id}-description`} className="text-label break-words text-muted-foreground">
              {summary}
            </p>
            {open && (
              <p id={`${id}-detail`} className="text-label break-words text-muted-foreground">
                {detail}
              </p>
            )}
          </div>
        </div>
        <Switch
          id={id}
          aria-describedby={open ? `${id}-description ${id}-detail` : `${id}-description`}
          checked={checked}
          onCheckedChange={onChange}
          disabled={disabled}
        />
      </div>
      {children}
    </div>
  )
}
export function SummaryRow({ label, value, children }: { label: string; value: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="font-medium">{value}</span>
      {children && <span className="truncate text-xs text-muted-foreground">{children}</span>}
    </div>
  )
}
