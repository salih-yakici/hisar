import {
  BotIcon,
  LibraryIcon,
  MessageSquareIcon,
  MicIcon,
  Volume2Icon,
  WaypointsIcon,
  type LucideIcon,
} from "lucide-react"

import { BrowseCard } from "@/components/shared/browse/browse"
import { StatusBadge } from "@/components/shared/status-badge"
import type { ApiService, ServiceId } from "@/lib/models/services"

export const SERVICE_ICONS: Record<ServiceId, LucideIcon> = {
  chat: MessageSquareIcon,
  embedding: WaypointsIcon,
  transcription: MicIcon,
  speech: Volume2Icon,
  assistant: BotIcon,
  knowledge: LibraryIcon,
}

/** Özellik çipleri (bağlam, vektör boyu): kartta ve panel başlığında; kart düğmesinin içinde olduğu için span. */
export function ServiceChips({ chips }: { chips: string[] }) {
  if (chips.length === 0) return null
  return (
    <span className="flex flex-wrap gap-1.5">
      {chips.map((c) => (
        <span key={c} className="rounded-full border bg-secondary px-2 py-0.5 text-xs text-muted-foreground">
          {c}
        </span>
      ))}
    </span>
  )
}

/** Izgaradaki hizmet kartı: başlık, tür rozeti, gerçek ad (mono), tek satır kullanım, özellikler. */
export function ServiceCard({ service, onOpen }: { service: ApiService; onOpen: () => void }) {
  const Icon = SERVICE_ICONS[service.id]
  const model = service.models[0]
  return (
    <BrowseCard onOpen={onOpen}>
      <span className="flex w-full items-start justify-between gap-2">
        <span className="flex min-w-0 items-center gap-2">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Icon aria-hidden className="size-4" />
          </span>
          <span className="truncate text-card-title font-medium">{service.title}</span>
        </span>
        <StatusBadge tone="neutral">{service.badge}</StatusBadge>
      </span>
      {service.models.map((m) => (
        <span key={m.name} className="truncate font-mono text-label" translate="no">
          {m.name}
        </span>
      ))}
      <span className="text-label text-muted-foreground">{service.use}</span>
      {model && <ServiceChips chips={model.chips} />}
    </BrowseCard>
  )
}
