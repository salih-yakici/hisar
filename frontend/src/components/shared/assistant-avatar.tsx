import {
  AtomIcon,
  BotIcon,
  BotMessageSquareIcon,
  BrainCircuitIcon,
  CpuIcon,
  MessageSquareTextIcon,
  OrbitIcon,
  ScanSearchIcon,
  SparklesIcon,
  WaypointsIcon,
  type LucideIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { hashSeed } from "@/components/shared/generated-art"
import presets from "@/lib/avatar-presets.json"
import { API_BASE } from "@/lib/auth-urls"

/**
 * Asistan avatarı (ADR-039): 40 hazır YZ avatarı (ikon × ton; biçim tona bağlı) ya da kurumun yüklediği görsel.
 * Erişilebilir ad her zaman "<ad> (yapay zekâ asistanı)"; hazır avatarların hepsi YZ ikonu taşır. Liste backend'deki `modules/studio/contract/avatar.py` ile aynı (test denetler).
 * ICONS / TONES anahtarları `avatar-presets.json` ile birebir aynıdır (test denetler; JSON içe aktarımı tipi daraltmaz).
 */
export const ICONS: Record<string, LucideIcon> = {
  bot: BotIcon,
  "bot-message": BotMessageSquareIcon,
  spark: SparklesIcon,
  brain: BrainCircuitIcon,
  cpu: CpuIcon,
  atom: AtomIcon,
  orbit: OrbitIcon,
  message: MessageSquareTextIcon,
  network: WaypointsIcon,
  scan: ScanSearchIcon,
}

/** Kurumsal tonlar ve tona bağlı biçim (daire, yuvarlak kare, altıgen, damla). */
export const TONES: Record<string, { from: string; to: string; shape: string }> = {
  navy: { from: "#1e3a8a", to: "#3b82f6", shape: "rounded-full" },
  teal: { from: "#115e59", to: "#14b8a6", shape: "rounded-[28%]" },
  purple: {
    from: "#4c1d95",
    to: "#a855f7",
    shape: "[clip-path:polygon(25%_4%,75%_4%,100%_50%,75%_96%,25%_96%,0_50%)]",
  },
  graphite: { from: "#1f2937", to: "#64748b", shape: "rounded-[50%_50%_50%_14%]" },
}

export const PRESET_AVATARS: string[] = presets.icons.flatMap((icon) => presets.tones.map((tone) => `${icon}-${tone}`))
const BUILTIN: Record<string, string> = presets.builtin

/** Avatar yoksa addan / kimlikten türetilen sabit hazır avatar (her asistanın baştan bir yüzü olur). */
export function defaultAvatar(seed: string): string {
  return BUILTIN[seed] ?? PRESET_AVATARS[hashSeed(seed) % PRESET_AVATARS.length]
}

const SIZES = {
  sm: { box: "size-7", icon: "size-4" },
  md: { box: "size-9", icon: "size-5" },
  lg: { box: "size-14", icon: "size-7" },
  xl: { box: "size-20", icon: "size-10" },
} as const

export function AssistantAvatar({
  avatar,
  seed,
  name,
  assistantId,
  size = "md",
  className,
}: {
  /** `preset:<ikon>-<ton>` | `upload:<sürüm>` | null (varsayılan) */
  avatar?: string | null
  /** Varsayılan avatarın tohumu (slug ya da kimlik); yerleşik slug'lar sabit avatarla */
  seed: string
  name: string
  /** Yüklenmiş görsel için */
  assistantId?: string
  size?: keyof typeof SIZES
  className?: string
}) {
  const { t } = useTranslation()
  const s = SIZES[size]
  const label = t("{{name}} (yapay zekâ asistanı)", { name })
  const upload = avatar?.startsWith("upload:") && assistantId ? avatar.slice(7) : null
  const chosen = avatar?.startsWith("preset:") ? avatar.slice(7) : null
  // Alan dışı değer (sınırdan gelen bozuk ya da bilinmeyen preset) varsayılan avatara düşer
  const preset = chosen && PRESET_AVATARS.includes(chosen) ? chosen : defaultAvatar(seed)
  const [icon, tone] = splitPreset(preset)
  const Icon = ICONS[icon]
  const colors = TONES[tone]
  return (
    <span role="img" aria-label={label} title={label} className={cn("relative inline-flex shrink-0", s.box, className)}>
      {upload ? (
        <img
          src={`${API_BASE}/assistants/${encodeURIComponent(assistantId!)}/avatar.webp?v=${encodeURIComponent(upload)}`}
          alt=""
          className="size-full rounded-full object-cover ring-1 ring-border"
          loading="lazy"
          decoding="async"
        />
      ) : (
        <span
          aria-hidden
          className={cn("flex size-full items-center justify-center text-white shadow-sm", colors.shape)}
          style={{ backgroundImage: `linear-gradient(135deg, ${colors.from}, ${colors.to})` }}
        >
          <Icon className={cn(s.icon, "drop-shadow-sm")} strokeWidth={1.75} />
        </span>
      )}
    </span>
  )
}

/** Yalnızca `PRESET_AVATARS` üyesiyle çağrılır; ton her zaman bulunur. */
function splitPreset(preset: string): [string, string] {
  const tone = presets.tones.find((x) => preset.endsWith(`-${x}`))!
  return [preset.slice(0, preset.length - tone.length - 1), tone]
}
