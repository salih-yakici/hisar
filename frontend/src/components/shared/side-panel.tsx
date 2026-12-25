import { useRef } from "react"
import type { ReactNode, RefObject } from "react"
import { cn } from "cn"

import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"

/** Yalın panelin başlık ve alt çubuk parçaları (shadcn sheet parçaları; S5 tek giriş). */
export const SidePanelHeader = SheetHeader
export const SidePanelTitle = SheetTitle
export const SidePanelDescription = SheetDescription
export const SidePanelFooter = SheetFooter

/** Uzun formlar için sağdan panel (MCP ekle, görev, koleksiyon, araç kuralı): arkadaki sayfa görünür kalır, mobilde tam
 * genişlik. İçerik pencereyle aynı parçaları kullanır (`DialogHeader` / `DialogTitle` / `DialogFooter`; ikisi de aynı
 * Radix Dialog), alt çubuk kaydırırken altta kalır (yapışkan konum iç boşluğu saymaz: `-bottom-*` panelin iç boşluğuyla
 * eşit, yoksa altında kayan içerik görünür). Kısa kararlar ve bir kez gösterilen sırlar ortada pencerede kalır.
 *
 * `plain`: form iskeleti olmadan yalın panel (geçmiş listesi, doküman görüntüleyici, ayrıntı); boyut ve iç düzen
 * `className` ile, başlık `SidePanelHeader` / `SidePanelTitle` / `SidePanelDescription`, alt çubuk `SidePanelFooter`
 * (S5: `ui/sheet` yalnızca bu dosyada). `trigger` verilirse paneli açan düğme. */
export function SidePanel({
  open,
  onOpenChange,
  wide = false,
  plain = false,
  side = "right",
  trigger,
  className,
  returnFocus,
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  wide?: boolean
  plain?: boolean
  side?: "right" | "left"
  trigger?: ReactNode
  className?: string
  /** Açılırken odakta öğe yoksa (önceki panel aynı anda kapandı) kapanınca odağın döneceği düğme */
  returnFocus?: RefObject<HTMLElement | null>
  children: ReactNode
}) {
  // `trigger` yokken Radix odağı geri vermez: açılırken odakta olan öğe (ör. liste satırı) saklanır, kapanınca ona döner
  const opener = useRef<HTMLElement | null>(null)
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      {trigger && <SheetTrigger asChild>{trigger}</SheetTrigger>}
      <SheetContent
        side={side}
        onOpenAutoFocus={() => {
          const active = document.activeElement
          opener.current =
            active instanceof HTMLElement && active !== document.body ? active : (returnFocus?.current ?? null)
        }}
        onCloseAutoFocus={() => !trigger && opener.current?.focus()}
        className={
          plain
            ? className
            : cn(
                "gap-4 overflow-y-auto overscroll-contain p-4 data-[side=right]:w-full sm:p-6",
                wide ? "data-[side=right]:sm:max-w-2xl" : "data-[side=right]:sm:max-w-xl",
                "[&_[data-slot=dialog-header]]:pr-8",
                "[&_[data-slot=dialog-footer]]:sticky [&_[data-slot=dialog-footer]]:-bottom-4 [&_[data-slot=dialog-footer]]:z-10 [&_[data-slot=dialog-footer]]:mt-auto [&_[data-slot=dialog-footer]]:rounded-none [&_[data-slot=dialog-footer]]:bg-popover sm:[&_[data-slot=dialog-footer]]:-bottom-6 sm:[&_[data-slot=dialog-footer]]:-mx-6 sm:[&_[data-slot=dialog-footer]]:-mb-6 sm:[&_[data-slot=dialog-footer]]:px-6",
                className
              )
        }
      >
        {children}
      </SheetContent>
    </Sheet>
  )
}
