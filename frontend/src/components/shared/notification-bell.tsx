/**
 * Portal zili (üst çubuk): şu an seni bekleyenler — görevlerin yazma işlemleri, başkalarının değişiklik istekleri ve
 * kendiliğinden duran görevlerin.
 * Veriyi uygulama düzeni toplar (kenar çubuğu sayaçlarıyla aynı sorgular); onay verilince madde kendiliğinden düşer.
 * Altta tarayıcı bildirimini açma düğmesi (yeni onay masaüstüne düşer).
 */
import { BellIcon, BellOffIcon, BellRingIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import type { NoticePermission } from "@/lib/browser-notifications"
import { formatDateTime } from "@/lib/format"

export interface BellItem {
  id: string
  /** Üst satır: "Görevin onayını bekliyor" / "Onayını bekleyen istek" */
  heading: string
  title: string
  detail: string
  since: string
}

export function NotificationBell({
  items,
  onOpen,
  permission,
  onEnableBrowser,
}: {
  items: BellItem[]
  onOpen: (id: string) => void
  permission: NoticePermission
  onEnableBrowser: () => void
}) {
  const { t } = useTranslation()
  const count = items.length
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={count ? t("Bildirimler: {{count}} bekleyen", { count }) : t("Bildirimler")}
          className="relative size-11 md:size-9"
        >
          <BellIcon aria-hidden />
          {count > 0 && (
            <span
              aria-hidden
              className="absolute top-1 right-1 flex min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-2xs leading-4 font-semibold text-on-media tabular-nums"
            >
              {count > 9 ? "9+" : count}
            </span>
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-[min(22rem,calc(100vw-2rem))]">
        <DropdownMenuLabel>{t("Seni bekleyenler")}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {count === 0 ? (
          <p className="px-2 py-3 text-sm text-muted-foreground">
            {t(
              "Bekleyen bir şey yok. Bir görev ya da istek onayını beklediğinde, ya da görevin durduğunda burada görünür."
            )}
          </p>
        ) : (
          <div className="max-h-96 overflow-y-auto">
            {items.map((item) => (
              <DropdownMenuItem
                key={item.id}
                onSelect={() => onOpen(item.id)}
                className="flex flex-col items-start gap-0.5"
              >
                <span className="text-xs text-muted-foreground">{item.heading}</span>
                <span className="w-full truncate text-sm font-medium">{item.title}</span>
                <span className="w-full truncate text-xs text-muted-foreground">{item.detail}</span>
                <span className="text-xs text-muted-foreground tabular-nums">{formatDateTime(item.since)}</span>
              </DropdownMenuItem>
            ))}
          </div>
        )}
        <DropdownMenuSeparator />
        <BrowserSetting permission={permission} onEnable={onEnableBrowser} />
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function BrowserSetting({ permission, onEnable }: { permission: NoticePermission; onEnable: () => void }) {
  const { t } = useTranslation()
  if (permission === "unsupported") return null
  if (permission === "granted")
    return (
      <p className="flex items-center gap-2 px-2 py-1.5 text-xs text-muted-foreground">
        <BellRingIcon aria-hidden className="size-4" />
        {t("Tarayıcı bildirimleri açık: portal açıkken yeni onay masaüstüne düşer.")}
      </p>
    )
  if (permission === "denied")
    return (
      <p className="flex items-center gap-2 px-2 py-1.5 text-xs text-muted-foreground">
        <BellOffIcon aria-hidden className="size-4 shrink-0" />
        {t("Tarayıcı bildirimleri engelli. Açmak için adres çubuğundaki site ayarlarından izin ver.")}
      </p>
    )
  return (
    <DropdownMenuItem onSelect={onEnable}>
      <BellRingIcon aria-hidden /> {t("Tarayıcı bildirimlerini aç")}
    </DropdownMenuItem>
  )
}
