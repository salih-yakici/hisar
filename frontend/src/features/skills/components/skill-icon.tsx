import type { ReactNode } from "react"
import {
  ChartColumnIcon,
  FileTextIcon,
  ListIcon,
  MailIcon,
  PenLineIcon,
  PresentationIcon,
  TagIcon,
  TicketIcon,
} from "lucide-react"

import { CategoryIcon } from "@/components/shared/category-icon"
import { lookup } from "@/lib/lookup"

const ICON = "size-5"
/** Yalnız skill'lerde olan kategoriler; ötekiler ortak listeden (`CategoryIcon`), bilinmeyende belge. */
const SKILL_ICONS: Record<string, ReactNode> = {
  Biçim: <ListIcon className={ICON} />,
  "E-posta": <MailIcon className={ICON} />,
  Jira: <TicketIcon className={ICON} />,
  Satış: <TagIcon className={ICON} />,
  Sunum: <PresentationIcon className={ICON} />,
  Üslup: <PenLineIcon className={ICON} />,
  Veri: <ChartColumnIcon className={ICON} />,
}

const NEUTRAL = "bg-muted text-muted-foreground"
const BLUE = "bg-chart-1/10 text-chart-1"
const CYAN = "bg-chart-2/15 text-chart-2"
const GREEN = "bg-chart-4/15 text-chart-4"
const CORAL = "bg-chart-5/10 text-chart-5"
/** DNA › Göz atma: grafik paletinden ton; listede olmayan kategori nötr. */
const TONES = {
  Doküman: BLUE,
  "E-posta": BLUE,
  Finans: GREEN,
  Güvenlik: CORAL,
  IT: CYAN,
  Jira: BLUE,
  "Proje yönetimi": CYAN,
  Satış: GREEN,
  Sunum: CORAL,
  Üslup: CYAN,
  Veri: CYAN,
} as const

/** Skill'in kategori simgesi (kart ve önizleme). */
export function SkillIcon({ category }: { category: string }) {
  return (
    <CategoryIcon
      category={category}
      fallback={lookup(SKILL_ICONS, category) ?? <FileTextIcon className={ICON} />}
      className={lookup(TONES, category) ?? NEUTRAL}
    />
  )
}
