import { cn } from "cn"

import { Sheet, SheetContent } from "@/components/ui/sheet"

/** Uzun formlar için sağdan panel (MCP ekle, görev, koleksiyon, araç kuralı): arkadaki sayfa görünür kalır, mobilde tam
 * genişlik. İçerik pencereyle aynı parçaları kullanır (`DialogHeader` / `DialogTitle` / `DialogFooter`; ikisi de aynı
 * Radix Dialog), alt çubuk kaydırırken altta kalır (yapışkan konum iç boşluğu saymaz: `-bottom-*` panelin iç boşluğuyla
 * eşit, yoksa altında kayan içerik görünür). Kısa kararlar ve bir kez gösterilen sırlar ortada pencerede kalır. */
export function SidePanel({
  open,
  onOpenChange,
  wide = false,
  className,
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  wide?: boolean
  className?: string
  children: React.ReactNode
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        className={cn(
          "gap-4 overflow-y-auto overscroll-contain p-4 data-[side=right]:w-full sm:p-6",
          wide ? "data-[side=right]:sm:max-w-2xl" : "data-[side=right]:sm:max-w-xl",
          "[&_[data-slot=dialog-header]]:pr-8",
          "[&_[data-slot=dialog-footer]]:sticky [&_[data-slot=dialog-footer]]:-bottom-4 [&_[data-slot=dialog-footer]]:z-10 [&_[data-slot=dialog-footer]]:mt-auto [&_[data-slot=dialog-footer]]:rounded-none [&_[data-slot=dialog-footer]]:bg-popover sm:[&_[data-slot=dialog-footer]]:-bottom-6 sm:[&_[data-slot=dialog-footer]]:-mx-6 sm:[&_[data-slot=dialog-footer]]:-mb-6 sm:[&_[data-slot=dialog-footer]]:px-6",
          className
        )}
      >
        {children}
      </SheetContent>
    </Sheet>
  )
}
