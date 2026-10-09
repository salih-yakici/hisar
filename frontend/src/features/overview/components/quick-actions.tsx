import { Link } from "@tanstack/react-router"
import {
  ArrowUpRightIcon,
  BarChart3Icon,
  BookOpenIcon,
  FileUpIcon,
  KeyRoundIcon,
  MessageSquareIcon,
  PlugIcon,
  SearchIcon,
  type LucideIcon,
} from "lucide-react"
import { useTranslation } from "react-i18next"

import { GeneratedArt } from "@/components/shared/generated-art"
import { k } from "@/lib/i18n"

interface Action {
  key: string
  title: string
  body: string
  icon: LucideIcon
  to: "/sohbet" | "/asistanlar/katalog" | "/koleksiyonlar" | "/anahtarlar" | "/analitik" | "/mcp"
  managerOnly?: boolean
}

/** Görsel tohumu (`key`) sabit: kutucuğun manzarası her açılışta aynı (koleksiyon kartlarıyla aynı üretici). */
const ACTIONS: Action[] = [
  {
    key: "sohbet",
    title: k("Sohbet"),
    body: k("Genel asistanla ya da kurumun asistanlarıyla konuş."),
    icon: MessageSquareIcon,
    to: "/sohbet",
  },
  {
    key: "asistan-olustur",
    title: k("Asistan oluştur"),
    body: k("Katalogdan şablon seç, dokümanlarına bağla."),
    icon: BookOpenIcon,
    to: "/asistanlar/katalog",
    managerOnly: true,
  },
  {
    key: "dokuman-yukle",
    title: k("Doküman yükle"),
    body: k("PDF, Word, Excel — otomatik işlenir ve aranır."),
    icon: FileUpIcon,
    to: "/koleksiyonlar",
  },
  {
    key: "dokumanlarda-ara",
    title: k("Dokümanlarda ara (RAG)"),
    body: k("Koleksiyonda arama dene, kaynakları gör."),
    icon: SearchIcon,
    to: "/koleksiyonlar",
  },
  {
    key: "analitik",
    title: k("Analitik"),
    body: k("Kullanım, kalite ve memnuniyet; asistan asistan."),
    icon: BarChart3Icon,
    to: "/analitik",
    managerOnly: true,
  },
  {
    key: "api-anahtari",
    title: k("API anahtarı"),
    body: k("OpenAI uyumlu API ile uygulamandan çağır."),
    icon: KeyRoundIcon,
    to: "/anahtarlar",
  },
  {
    key: "mcp",
    title: k("MCP bağlantıları"),
    body: k("Kendi sistemlerini asistanlara bağla."),
    icon: PlugIcon,
    to: "/mcp",
    managerOnly: true,
  },
]

/** Hızlı erişim (Panel): görselli kutucuklar; kartın tamamı bağlantı. */
export function QuickActions({ canManage }: { canManage: boolean }) {
  const { t } = useTranslation()
  const items = ACTIONS.filter((a) => canManage || !a.managerOnly)
  return (
    <section aria-labelledby="hizli-baslik" className="flex flex-col gap-3">
      <h2 id="hizli-baslik" className="text-base font-semibold">
        {t("Hızlı erişim")}
      </h2>
      <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {items.map((a) => (
          <li key={a.key}>
            <Link
              to={a.to}
              className="group flex h-full flex-col overflow-hidden rounded-xl border bg-card shadow-xs transition-[box-shadow,translate,border-color] duration-200 outline-none hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <span className="relative block h-28 shrink-0 overflow-hidden">
                <GeneratedArt
                  seed={`hizli-${a.key}`}
                  className="transition-[scale] duration-500 group-hover:scale-105 motion-reduce:transition-none"
                />
                <span className="absolute top-3 left-3 flex size-9 items-center justify-center rounded-lg border border-white/30 bg-white/20 text-white backdrop-blur-md">
                  <a.icon aria-hidden className="size-5" />
                </span>
                <ArrowUpRightIcon
                  aria-hidden
                  className="absolute top-3 right-3 size-4 text-white/80 transition-[translate] duration-150 group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                />
                <span className="absolute inset-x-0 bottom-0 p-3 text-base font-semibold text-white drop-shadow-sm">
                  {t(a.title)}
                </span>
              </span>
              <span className="p-3 text-[13px] text-muted-foreground">{t(a.body)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
