import {
  ActivityIcon,
  GaugeIcon,
  BarChart3Icon,
  BookOpenIcon,
  BotIcon,
  BoxesIcon,
  CheckCheckIcon,
  Building2Icon,
  FlaskConicalIcon,
  InboxIcon,
  KeyRoundIcon,
  LogInIcon,
  LayoutDashboardIcon,
  LayoutTemplateIcon,
  LibraryIcon,
  MessageCircleMoreIcon,
  MessageSquareIcon,
  PlugIcon,
  SpellCheckIcon,
  TagIcon,
  CpuIcon,
  SettingsIcon,
  ShieldCheckIcon,
  SparklesIcon,
  UsersIcon,
  WrenchIcon,
  type LucideIcon,
  AlarmClockIcon,
  AudioLinesIcon,
  BookAIcon,
  SpeechIcon,
  ScanSearchIcon,
  FilesIcon,
  FolderIcon,
} from "lucide-react"

import { k } from "@/lib/i18n"
import type { Perm } from "@/lib/permissions"

/** Kenar çubuğu, bölümlere ayrılmış (DNA › Kabuk). Yalnızca çalışan ekranlar görünür (docs/09 › 1.10).
 * Etiketler çeviri anahtarı; gösterirken t(label). */
export interface NavItem {
  to:
    | "/"
    | "/chat"
    | "/projects"
    | "/analytics"
    | "/collections"
    | "/assistants"
    | "/assistants/catalog"
    | "/skills"
    | "/playground"
    | "/tasks"
    | "/voice"
    | "/voice/lexicon"
    | "/voice/library"
    | "/voice/detect"
    | "/voice/batches"
    | "/models"
    | "/api-keys"
    | "/tools"
    | "/users"
    | "/approvals"
    | "/guardrails"
    | "/settings"
    | "/ops/overview"
    | "/ops/sso"
    | "/ops/applications"
    | "/ops/tenants"
    | "/ops/assistant-health"
    | "/ops/prices"
    | "/ops/models"
    | "/ops/mcp"
    | "/ops/tools"
    | "/ops/templates"
    | "/ops/voice-lexicon"
    | "/ops/wait-phrases"
  label: string
  icon: LucideIcon
  /** Etkinlik eşlemesi: bu önekle başlayan ama daha özel bir öğeye ait olmayan yollar */
  exact?: boolean
  /** Görmek için gereken izin (arayüz kolaylığı; yetki backend'de; rol adı değil, TL 2026-11-18) */
  perm?: Perm
  /** Operatör konsolu: katalog editörü (catalog-editor) de görür; öteki öğeler yalnızca platform-operator (SK) */
  catalogEditor?: boolean
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: k("Genel"),
    items: [
      { to: "/chat", label: k("Sohbet"), icon: MessageSquareIcon, perm: "conversations.chat.use" },
      // Yalnızca kurumda projeler açıkken: düzen süzer (`routes/-app/app-layout.tsx`)
      { to: "/projects", label: k("Projeler"), icon: FolderIcon, perm: "conversations.chat.use" },
      { to: "/", label: k("Panel"), icon: LayoutDashboardIcon, exact: true, perm: "analytics.view" },
      { to: "/analytics", label: k("Analitik"), icon: BarChart3Icon, perm: "analytics.view" },
    ],
  },
  {
    label: k("Bilgi"),
    items: [{ to: "/collections", label: k("Koleksiyonlar"), icon: LibraryIcon, perm: "knowledge.collections.view" }],
  },
  {
    label: k("Asistanlar"),
    items: [
      { to: "/assistants", label: k("Asistanlar"), icon: BotIcon, perm: "studio.assistants.view" },
      {
        to: "/assistants/catalog",
        label: k("Katalog"),
        icon: BookOpenIcon,
        exact: true,
        perm: "platform.catalog.view",
      },
      { to: "/skills", label: k("Skill'ler"), icon: SparklesIcon, perm: "studio.skills.view" },
      { to: "/playground", label: k("Playground"), icon: FlaskConicalIcon, perm: "studio.assistants.manage" },
      { to: "/tasks", label: k("Görevler"), icon: AlarmClockIcon, perm: "harness.tasks.create" },
    ],
  },
  {
    label: k("Ses"),
    items: [
      { to: "/voice", label: k("Ses Stüdyosu"), icon: AudioLinesIcon, exact: true, perm: "voice.use" },
      { to: "/voice/library", label: k("Kütüphane"), icon: SpeechIcon, perm: "voice.use" },
      { to: "/voice/batches", label: k("Toplu"), icon: FilesIcon, perm: "voice.use" },
      { to: "/voice/lexicon", label: k("Sözlük"), icon: BookAIcon, perm: "voice.use" },
      { to: "/voice/detect", label: k("Doğrulama"), icon: ScanSearchIcon, perm: "voice.use" },
    ],
  },
  {
    label: k("Entegrasyon"),
    items: [
      { to: "/models", label: k("Modeller"), icon: BoxesIcon, perm: "platform.catalog.view" },
      { to: "/tools", label: k("Araçlar"), icon: WrenchIcon, perm: "connections.view" },
      { to: "/api-keys", label: k("API anahtarları"), icon: KeyRoundIcon, perm: "platform.api_keys.view" },
    ],
  },
  {
    label: k("Kurum"),
    items: [
      { to: "/users", label: k("Kullanıcılar"), icon: UsersIcon, perm: "platform.users.view" },
      { to: "/approvals", label: k("Onay istekleri"), icon: CheckCheckIcon, perm: "platform.approvals.review" },
      // Koruma ana özellik: kişisel veri kuralları ve internet erişimi ayrı sayfada (ayarlardan çıktı)
      { to: "/guardrails", label: k("Koruma"), icon: ShieldCheckIcon, perm: "platform.guardrails.view" },
      // MA: kurumun ayarları tek sayfada (kurumsal giriş, asistan ve görev ayarları)
      { to: "/settings", label: k("Ayarlar"), icon: SettingsIcon },
    ],
  },
]

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items)

/** Operatör konsolu (ADR-029): yalnızca ops ana makinesinde, ayrı oturum. */
export const OPS_NAV_GROUPS: NavGroup[] = [
  { label: k("Genel"), items: [{ to: "/ops/overview", label: k("Kokpit"), icon: GaugeIcon }] },
  {
    label: k("Onaylar"),
    items: [
      { to: "/ops/applications", label: k("Başvurular"), icon: InboxIcon },
      { to: "/ops/mcp", label: k("MCP onayları"), icon: PlugIcon },
      { to: "/ops/sso", label: k("SSO onayları"), icon: LogInIcon },
    ],
  },
  { label: k("Kurumlar"), items: [{ to: "/ops/tenants", label: k("Kurumlar"), icon: Building2Icon }] },
  {
    label: k("İzleme"),
    items: [
      { to: "/ops/assistant-health", label: k("Asistan sağlığı"), icon: ActivityIcon },
      { to: "/ops/tools", label: k("Araçlar"), icon: WrenchIcon },
    ],
  },
  {
    label: k("Katalog"),
    items: [
      { to: "/ops/templates", label: k("Şablonlar"), icon: LayoutTemplateIcon, catalogEditor: true },
      { to: "/ops/wait-phrases", label: k("Bekleme ifadeleri"), icon: MessageCircleMoreIcon, catalogEditor: true },
      { to: "/ops/models", label: k("Modeller"), icon: CpuIcon },
      { to: "/ops/prices", label: k("Fiyatlar"), icon: TagIcon },
    ],
  },
  {
    label: k("Ses"),
    items: [{ to: "/ops/voice-lexicon", label: k("Merkezi sözlük"), icon: SpellCheckIcon, catalogEditor: true }],
  },
]

/** Etkin öğe: en uzun eşleşen yol kazanır (Katalog, Asistanlar'ı etkin göstermez). */
export function activeItem(pathname: string, items: NavItem[] = NAV_ITEMS): NavItem | undefined {
  const matches = items.filter((i) =>
    i.exact ? pathname === i.to : pathname === i.to || pathname.startsWith(i.to + "/")
  )
  return matches.sort((a, b) => b.to.length - a.to.length)[0]
}
