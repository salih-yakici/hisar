import type { ReactNode } from "react"
import {
  BriefcaseIcon,
  FileTextIcon,
  HeadsetIcon,
  KanbanIcon,
  LandmarkIcon,
  LayoutTemplateIcon,
  MonitorCogIcon,
  ScaleIcon,
  ShieldCheckIcon,
  UsersIcon,
} from "lucide-react"
import { cn } from "cn"

import { lookup } from "@/lib/lookup"

/** Kategori simgesi (resim yok, SGT); kategori katalog verisinden, bilinmeyende `fallback`. */
const ICON = "size-5"
const CATEGORY_ICONS: Record<string, ReactNode> = {
  Finans: <LandmarkIcon className={ICON} />,
  Genel: <FileTextIcon className={ICON} />,
  Güvenlik: <ShieldCheckIcon className={ICON} />,
  Hukuk: <ScaleIcon className={ICON} />,
  IT: <MonitorCogIcon className={ICON} />,
  "İnsan kaynakları": <UsersIcon className={ICON} />,
  "Müşteri hizmetleri": <HeadsetIcon className={ICON} />,
  Ofis: <BriefcaseIcon className={ICON} />,
  "Proje yönetimi": <KanbanIcon className={ICON} />,
}

/** Kategori simgesi kutusu (kart ve panel başlığı). Dekoratif: kategori yanında yazılı. */
export function CategoryIcon({
  category,
  fallback = <LayoutTemplateIcon className={ICON} />,
  className,
}: {
  category: string
  /** Ortak listede olmayan kategorinin simgesi */
  fallback?: ReactNode
  className?: string
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-10 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground",
        className
      )}
    >
      {lookup(CATEGORY_ICONS, category) ?? fallback}
    </span>
  )
}
