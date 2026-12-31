/** Sihirbazın ortak parçaları: adım başlığı, açma kartı, yetenek bölümü, anahtarlı yetenek, özet satırı. */
import { useState } from "react"
import type { ReactNode } from "react"
import type { UseFormReturn } from "react-hook-form"
import { ChevronDownIcon } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { lowerTr } from "@/lib/format"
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
/** `invalid` bölümün hata anahtarı (metinsiz hata da katı bir kez açar). */
const INVALID = "\u0000invalid"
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
  count,
  defaultOpen = false,
  error,
  invalid = false,
  attention = false,
  children,
}: {
  id: string
  icon: LucideIcon
  title: string
  selected?: number
  total?: number
  /** Başlık altındaki özet (verilirse seçili sayısının yerine; ör. Gelişmiş'in güncel değerleri) */
  summary?: string
  /** Başlığın sağındaki sayaç (ör. "2/5"; Yetenekler bölümleri) */
  count?: string
  defaultOpen?: boolean
  error?: string
  /** İçeride hatalı alan var ama başlık altına yazılacak tek metin yok (ör. ses kanalının alanları): bölüm açılır */
  invalid?: boolean
  /** Form hatası olmayan uyarı (ör. artık bulunmayan seçim): bölüm açılır ve işaretlenir, hata odağı almaz */
  attention?: boolean
  children: ReactNode
}) {
  const { t } = useTranslation()
  const failed = !!error || invalid
  const flagged = failed || attention
  const [open, setOpen] = useState(defaultOpen || flagged)
  // Türetilmiş durum: yeni hata katı açar (bir kez); hata kalkınca açıklık korunur
  const errorKey = error ?? (invalid || attention ? INVALID : undefined)
  const [seenError, setSeenError] = useState(errorKey)
  if (errorKey !== seenError) {
    setSeenError(errorKey)
    if (errorKey) setOpen(true)
  }
  const expanded = open
  return (
    <section className={cn("rounded-xl border bg-card", flagged && "border-destructive/50")}>
      <button
        type="button"
        id={`${id}-title`}
        aria-expanded={expanded}
        aria-controls={id}
        data-invalid={failed || undefined} // hatada odak hedefi (`useErrorFocus`)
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
        {count && (
          <span className="shrink-0 rounded-full bg-secondary px-2 py-0.5 font-mono text-xs text-muted-foreground tabular-nums">
            {count}
          </span>
        )}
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
 * Yetenekler adımında tek satır seçim (araç, skill, alt asistan; ATA): kutucuk, ad ve kısa açıklama aynı satırda,
 * rozetler sağda. Erişilebilir ad yalnızca `title`, açıklama `help` (seçiliyken `detail` de). Seçiliyken uzun açıklama
 * (`detail`); altında satırın kendi ayarları ve notları (`children`; etiketin dışında, iç içe etkileşim olmasın).
 */
export function CheckRow({
  id,
  checked,
  onChange,
  title,
  help,
  detail,
  badges,
  disabled,
  clampHelp = false,
  children,
}: {
  id: string
  checked: boolean
  onChange: (on: boolean) => void
  title: string
  help: string
  detail?: string
  badges?: ReactNode
  disabled?: boolean
  /** Uzun açıklama (ör. skill) iki satırda kesilir; tamamı üzerine gelince ve ekran okuyucuda */
  clampHelp?: boolean
  children?: ReactNode
}) {
  const open = checked && !!detail
  return (
    <div
      className={cn(
        "flex flex-col gap-2 rounded-lg border px-3 py-2.5 transition-[border-color,background-color] duration-150 has-[input:focus-visible]:ring-3 has-[input:focus-visible]:ring-ring/50",
        checked ? "border-primary/50 bg-primary/5" : !disabled && "hover:border-border-strong",
        disabled && "opacity-60"
      )}
    >
      <label
        htmlFor={id}
        className={cn("flex items-start gap-3 max-sm:flex-wrap", disabled ? "cursor-not-allowed" : "cursor-pointer")}
      >
        <input
          id={id}
          type="checkbox"
          className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
          aria-labelledby={`${id}-title`}
          aria-describedby={open ? `${id}-help ${id}-detail` : `${id}-help`}
          checked={checked}
          disabled={disabled}
          onChange={(e) => onChange(e.target.checked)}
        />
        <span className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2 gap-y-0.5">
          <span id={`${id}-title`} className="text-sm font-medium">
            {title}
          </span>
          <span
            id={`${id}-help`}
            title={clampHelp ? help : undefined}
            className={cn("text-xs break-words text-muted-foreground", clampHelp && "line-clamp-2")}
          >
            {help}
          </span>
        </span>
        {/* Dar ekranda rozetler metnin altına iner (açıklama sıkışmasın) */}
        {badges && (
          <span className="flex shrink-0 flex-wrap justify-end gap-1 max-sm:basis-full max-sm:justify-start max-sm:pl-7">
            {badges}
          </span>
        )}
      </label>
      {open && (
        <p id={`${id}-detail`} className="pl-7 text-label break-words text-muted-foreground">
          {detail}
        </p>
      )}
      {children && <div className="flex flex-col gap-2 pl-7 empty:hidden">{children}</div>}
    </div>
  )
}
/** Bölüm içinde alt başlıklı satır grubu (ör. Araçlar › Hesap ve kod; ATA). */
export function RowGroup({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <div role="group" aria-labelledby={id} className="flex flex-col gap-2">
      <span id={id} className="font-mono text-2xs font-medium tracking-widest text-muted-foreground uppercase">
        {title}
      </span>
      {children}
    </div>
  )
}
/** Seçim listelerinde arama kutusu (bağlı sistem, skill, alt asistan; ATA): etiketli `type="search"`. */
export function SearchField({
  label,
  placeholder,
  value,
  onChange,
}: {
  label: string
  placeholder: string
  value: string
  onChange: (value: string) => void
}) {
  return (
    <Input
      type="search"
      aria-label={label}
      placeholder={placeholder}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    />
  )
}
/** Arama eşleşmesi (Türkçe küçük harf, kırpılmış sorgu): boş sorgu her şeyi eşler. */
export const matchesQuery = (query: string, ...texts: string[]) => {
  const q = lowerTr(query.trim())
  return !q || texts.some((x) => lowerTr(x).includes(q))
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
