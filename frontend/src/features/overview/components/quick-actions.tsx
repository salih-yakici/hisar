import { Link } from "@tanstack/react-router"
import {
  ArrowUpRightIcon,
  BookOpenIcon,
  FileUpIcon,
  FlaskConicalIcon,
  KeyRoundIcon,
  PlugIcon,
  SearchIcon,
  type LucideIcon,
} from "lucide-react"

import { StatusBadge } from "@/components/shared/status-badge"

interface Action {
  title: string
  body: string
  icon: LucideIcon
  to?: "/asistanlar/katalog" | "/koleksiyonlar" | "/anahtarlar" | "/playground" | "/mcp"
  soon?: boolean
}

const ACTIONS: Action[] = [
  {
    title: "Asistan oluştur",
    body: "Katalogdan şablon seç, dokümanlarına bağla.",
    icon: BookOpenIcon,
    to: "/asistanlar/katalog",
  },
  {
    title: "Doküman yükle",
    body: "PDF, Word, Excel — otomatik işlenir ve aranır.",
    icon: FileUpIcon,
    to: "/koleksiyonlar",
  },
  {
    title: "Dokümanlarda ara (RAG)",
    body: "Koleksiyonda arama dene, kaynakları gör.",
    icon: SearchIcon,
    to: "/koleksiyonlar",
  },
  { title: "Playground", body: "Asistanını ya da modeli dene, kodunu al.", icon: FlaskConicalIcon, to: "/playground" },
  { title: "API anahtarı", body: "OpenAI uyumlu API ile uygulamandan çağır.", icon: KeyRoundIcon, to: "/anahtarlar" },
  { title: "MCP bağlantıları", body: "Kendi sistemlerini asistanlara bağla.", icon: PlugIcon, to: "/mcp" },
]

/** Hızlı erişim kutuları (panel): platformun servislerine kısa yollar. */
export function QuickActions({ canManage }: { canManage: boolean }) {
  const items = canManage ? ACTIONS : ACTIONS.filter((a) => a.to === "/koleksiyonlar" || a.to === "/playground")
  return (
    <section aria-labelledby="hizli-baslik" className="flex flex-col gap-3">
      <h2 id="hizli-baslik" className="text-base font-semibold">
        Hızlı erişim
      </h2>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {items.map((a) => {
          const inner = (
            <>
              <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary transition-[background-color,color] duration-150 group-hover:bg-primary group-hover:text-primary-foreground">
                <a.icon aria-hidden className="size-5" />
              </span>
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="flex items-center gap-2 font-medium">
                  {a.title}
                  {a.soon && <StatusBadge tone="neutral">Yakında</StatusBadge>}
                </span>
                <span className="text-[13px] text-muted-foreground">{a.body}</span>
              </span>
              {!a.soon && (
                <ArrowUpRightIcon
                  aria-hidden
                  className="size-4 shrink-0 text-muted-foreground transition-[color,translate] duration-150 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                />
              )}
            </>
          )
          const base = "group flex items-start gap-3 rounded-xl border bg-card p-4 shadow-xs"
          return (
            <li key={a.title}>
              {a.to ? (
                <Link
                  to={a.to}
                  className={`${base} transition-[box-shadow,translate,border-color] duration-200 outline-none hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50`}
                >
                  {inner}
                </Link>
              ) : (
                <div className={`${base} opacity-70`} aria-disabled="true">
                  {inner}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
