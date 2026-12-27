import { useId, useState, type KeyboardEvent, type RefObject } from "react"
import { SearchIcon, UserIcon, UsersIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { formatNumber } from "@/lib/format"
import { useDebounced } from "../hooks/use-debounced"
import { useShareCandidates } from "../hooks/use-project-shares"
import type { ShareSubject } from "../share-draft"

/** Yazma durunca aranır */
const SEARCH_DELAY_MS = 300
/** Aramanın sözleşme sınırları (backend `ShareCandidatesIn.query`) */
const MIN_CHARS = 2
const MAX_CHARS = 100

/** Paylaş penceresinde kişi ve departman araması (PPY maketi). Klavye: ↑ ↓ gezinir, Enter ekler, Esc önce aramayı
 * temizler (pencereyi kapatmaz, `ShareDialog`). Listede olanlar çıkmaz; sonuçta yalnızca e-posta ve departman adı var. */
export function ShareSearch({
  isListed,
  onAdd,
  inputRef,
}: {
  isListed: (s: ShareSubject) => boolean
  onAdd: (s: ShareSubject) => void
  inputRef: RefObject<HTMLInputElement | null>
}) {
  const { t } = useTranslation()
  const id = useId()
  const [text, setText] = useState("")
  const [active, setActive] = useState(0)
  const query = text.trim()
  const settled = useDebounced(query, SEARCH_DELAY_MS)
  const ready = query.length >= MIN_CHARS && settled === query
  const { data, error } = useShareCandidates(settled, ready)
  const people = data?.people.filter((p) => !isListed(p)) ?? []
  const groups = data?.groups.map((path) => ({ path })).filter((g) => !isListed(g)) ?? []
  const options: ShareSubject[] = [...people, ...groups]
  const open = ready && options.length > 0
  const at = Math.min(active, options.length - 1)

  const change = (next: string) => {
    setText(next)
    setActive(0)
  }
  const choose = (s: ShareSubject | undefined) => {
    if (!s) return
    onAdd(s)
    change("")
    inputRef.current?.focus()
  }
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape" && text) {
      e.preventDefault()
      change("")
    } else if (open && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      e.preventDefault()
      const next = (at + (e.key === "ArrowDown" ? 1 : -1) + options.length) % options.length
      setActive(next)
      document.getElementById(`${id}-${next}`)?.scrollIntoView({ block: "nearest" })
    } else if (open && e.key === "Enter") {
      e.preventDefault()
      choose(options[at])
    }
  }
  const option = (s: ShareSubject, i: number) => (
    <div
      key={"path" in s ? s.path : s.user_id}
      id={`${id}-${i}`}
      role="option"
      aria-selected={i === at}
      onMouseEnter={() => setActive(i)}
      onMouseDown={(e) => e.preventDefault()}
      onClick={() => choose(s)}
      className={cn(
        "flex min-h-11 cursor-pointer items-center gap-2.5 rounded-sm px-2 py-1.5 text-sm sm:min-h-9",
        i === at && "bg-accent text-accent-foreground"
      )}
    >
      {"path" in s ? (
        <>
          <UsersIcon aria-hidden className="size-4 shrink-0" />
          <span className="flex min-w-0 flex-col">
            <span className="break-all">{s.path}</span>
            <span className="text-xs text-muted-foreground">{t("Alt grupları da kapsar")}</span>
          </span>
        </>
      ) : (
        <>
          <UserIcon aria-hidden className="size-4 shrink-0" />
          <span className="min-w-0 break-all">{s.email}</span>
        </>
      )}
    </div>
  )
  const heading = "px-2 pt-1.5 pb-1 text-xs text-muted-foreground"

  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id}>{t("Kişi ya da departman ekle")}</Label>
      <div className="relative">
        <SearchIcon
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          ref={inputRef}
          autoFocus // pencerenin asıl işi; liste sonradan yüklendiği için Radix odağı Kapat'a verirdi
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={open ? `${id}-${at}` : undefined}
          aria-describedby={`${id}-status`}
          autoComplete="off"
          spellCheck={false}
          placeholder={t("E-posta ya da departman adı yaz")}
          value={text}
          maxLength={MAX_CHARS}
          onChange={(e) => change(e.target.value)}
          onKeyDown={onKey}
          className="pl-9"
        />
      </div>
      {open && (
        <div
          id={`${id}-list`}
          role="listbox"
          aria-label={t("Eşleşen kişi ve departmanlar")}
          className="max-h-72 overflow-y-auto rounded-md border bg-popover p-1 shadow-md"
        >
          {people.length > 0 && (
            <div role="group" aria-labelledby={`${id}-people`}>
              <div id={`${id}-people`} className={heading}>
                {t("Kişiler")}
              </div>
              {people.map(option)}
            </div>
          )}
          {groups.length > 0 && (
            <div role="group" aria-labelledby={`${id}-groups`}>
              <div id={`${id}-groups`} className={heading}>
                {t("Departmanlar")}
              </div>
              {groups.map((g, i) => option(g, people.length + i))}
            </div>
          )}
        </div>
      )}
      <p id={`${id}-status`} role="status" className="text-xs text-muted-foreground empty:hidden">
        {query.length === 0 || error || open
          ? null
          : query.length < MIN_CHARS
            ? t("Aramak için en az {{min}} harf yaz.", { min: formatNumber(MIN_CHARS) })
            : !ready || !data
              ? t("Aranıyor…")
              : data.people.length + data.groups.length > 0
                ? t("Eşleşenlerin hepsi listede.")
                : t("“{{query}}” ile eşleşen kişi ya da departman yok.", { query })}
      </p>
      {ready && <InlineError error={error} />}
    </div>
  )
}
