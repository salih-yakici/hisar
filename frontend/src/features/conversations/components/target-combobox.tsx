/**
 * "Kiminle konuşuyorsun?" seçicisi: açık hedef (avatar, ad) düğmede; açılınca aranabilir liste (genel asistan önde,
 * sonra kişinin asistanları). Klavye: ↑ ↓ gezinir, Enter seçer, Esc kapatır. Yeni bağımlılık yok (combobox deseni).
 */
import { useEffect, useId, useRef, useState } from "react"
import type { KeyboardEvent, ReactNode } from "react"
import { CheckIcon, ChevronsUpDownIcon, SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { Input } from "@/components/ui/input"
import { fold } from "@/features/conversations/fold"

export interface TargetOption {
  value: string
  label: string
  hint?: string
  avatar: ReactNode
}

export function TargetCombobox({
  value,
  options,
  onPick,
}: {
  value: string
  options: TargetOption[]
  onPick: (value: string) => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState("")
  const [active, setActive] = useState(0)
  const root = useRef<HTMLDivElement>(null)
  const listId = useId()
  const current = options.find((o) => o.value === value)
  const words = fold(query).split(/\s+/).filter(Boolean)
  const shown = options.filter((o) => {
    const hay = fold(`${o.label} ${o.hint ?? ""}`)
    return words.every((w) => hay.includes(w))
  })

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (!(e.target instanceof Node) || !root.current?.contains(e.target)) setOpen(false)
    }
    document.addEventListener("mousedown", onDown)
    return () => document.removeEventListener("mousedown", onDown)
  }, [open])

  const toggle = () => {
    setQuery("")
    setActive(
      Math.max(
        0,
        options.findIndex((o) => o.value === value)
      )
    )
    setOpen(!open)
  }
  const choose = (o: TargetOption | undefined) => {
    if (!o) return
    onPick(o.value)
    setOpen(false)
  }
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault()
      const step = e.key === "ArrowDown" ? 1 : -1
      setActive((i) => (shown.length ? (i + step + shown.length) % shown.length : 0))
    } else if (e.key === "Enter") {
      e.preventDefault()
      choose(shown[active])
    } else if (e.key === "Escape") {
      e.preventDefault()
      setOpen(false)
    }
  }

  return (
    <div ref={root} className="relative">
      <button
        type="button"
        onClick={toggle}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={t("Kiminle konuşacağını seç")}
        className="flex min-h-11 w-full items-center gap-2.5 rounded-md border bg-card px-2.5 py-1.5 text-left text-sm shadow-xs hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none md:min-h-10"
      >
        {current?.avatar}
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate font-medium">{current?.label ?? t("Asistan seç")}</span>
          {current?.hint && <span className="truncate text-xs text-muted-foreground">{current.hint}</span>}
        </span>
        <ChevronsUpDownIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
      </button>
      {open && (
        <div className="absolute inset-x-0 top-full z-30 mt-1 flex flex-col overflow-hidden rounded-md border bg-popover text-popover-foreground shadow-lg">
          <div className="relative border-b p-2">
            <SearchIcon
              aria-hidden
              className="pointer-events-none absolute top-1/2 left-4 size-3.5 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              autoFocus
              role="combobox"
              aria-expanded
              aria-controls={listId}
              aria-activedescendant={shown[active] ? `${listId}-${active}` : undefined}
              aria-label={t("Asistan ara")}
              placeholder={t("Asistan ara…")}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value)
                setActive(0)
              }}
              onKeyDown={onKey}
              maxLength={80}
              className="h-8 pl-7 text-label"
            />
          </div>
          <ul id={listId} role="listbox" aria-label={t("Asistanlar")} className="max-h-72 overflow-y-auto p-1">
            {shown.length === 0 ? (
              <li className="px-2 py-3 text-label text-muted-foreground">{t("Eşleşen asistan yok.")}</li>
            ) : (
              shown.map((o, i) => (
                <li
                  key={o.value}
                  id={`${listId}-${i}`}
                  role="option"
                  aria-selected={o.value === value}
                  onMouseEnter={() => setActive(i)}
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => choose(o)}
                  className={cn(
                    "flex cursor-pointer items-center gap-2.5 rounded-sm px-2 py-1.5 text-sm",
                    i === active && "bg-accent text-accent-foreground"
                  )}
                >
                  {o.avatar}
                  <span className="flex min-w-0 flex-1 flex-col">
                    <span className="truncate">{o.label}</span>
                    {o.hint && <span className="truncate text-xs text-muted-foreground">{o.hint}</span>}
                  </span>
                  {o.value === value && <CheckIcon aria-hidden className="size-4 shrink-0 text-primary" />}
                </li>
              ))
            )}
          </ul>
        </div>
      )}
    </div>
  )
}
