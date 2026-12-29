import { Link } from "@tanstack/react-router"
import { ChevronRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AREA_LABELS, SETTINGS_SECTIONS, type SettingEntry, type SettingsArea } from "@/app/settings-index"
import { EmptyState } from "@/components/shared/empty-state"

/** Ayar aramasının sonuçları: bu sayfadaki ayar açılır, ayrı sayfadaki bağlantıdır. */
export function SearchResults({
  query,
  results,
  onOpen,
}: {
  query: string
  results: SettingEntry[]
  onOpen: (e: SettingEntry) => void
}) {
  const { t } = useTranslation()
  if (results.length === 0)
    return (
      <EmptyState
        description={t(
          "“{{query}}” için ayar bulunamadı. Başka bir sözcük dene: KVKK, SSO, tarayıcı, görev, anahtar.",
          {
            query,
          }
        )}
      />
    )
  const label = (id: SettingsArea) =>
    id === "guard" ? AREA_LABELS.guard : (SETTINGS_SECTIONS.find((s) => s.id === id)?.label ?? id)
  return (
    <ul className="flex max-w-3xl flex-col divide-y rounded-xl border bg-card" aria-label={t("Arama sonuçları")}>
      {results.map((e) => (
        <li key={e.id}>
          {e.to ? (
            <Link
              to={e.to}
              hash={e.to === "/guardrails" ? e.id : undefined}
              className="flex items-center justify-between gap-3 p-4 outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ResultText entry={e} section={t(label(e.section))} />
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => onOpen(e)}
              className="flex w-full items-center justify-between gap-3 p-4 text-left outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ResultText entry={e} section={t(label(e.section))} />
            </button>
          )}
        </li>
      ))}
    </ul>
  )
}

function ResultText({ entry, section }: { entry: SettingEntry; section: string }) {
  const { t } = useTranslation()
  return (
    <>
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{t(entry.title)}</span>
        <span className="text-xs text-muted-foreground">
          {section} · {t(entry.description)}
        </span>
      </span>
      <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
    </>
  )
}
