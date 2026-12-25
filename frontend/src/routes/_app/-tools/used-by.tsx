/** "Kullanan asistanlar": kişinin görebildiği asistanlardan aracı seçmiş olanlar. */
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import type { Assistant } from "@/lib/assistants/types"

const SHOWN = 4

/** `assistants`: `null` = liste okunamadı ya da yükleniyor. */
export function UsedBy({ assistants }: { assistants: Assistant[] | null }) {
  const { t } = useTranslation()
  if (!assistants) return null
  const rest = assistants.length - SHOWN
  return (
    <section className="flex flex-col gap-1">
      <h3 className="text-sm font-medium">{t("Kullanan asistanlar")}</h3>
      {assistants.length === 0 ? (
        <p className="text-label text-muted-foreground">{t("Gördüğün asistanlardan hiçbiri kullanmıyor.")}</p>
      ) : (
        <ul className="flex flex-wrap gap-x-3 gap-y-1 text-label">
          {assistants.slice(0, SHOWN).map((a) => (
            <li key={a.id} className="min-w-0">
              <Link
                to="/assistants/$assistantId"
                params={{ assistantId: a.id }}
                className="inline-flex min-h-6 items-center break-words text-primary underline-offset-2 hover:underline max-md:min-h-11"
              >
                {a.name}
              </Link>
            </li>
          ))}
          {rest > 0 && <li className="flex min-h-6 items-center">{t("ve {{count}} asistan daha", { count: rest })}</li>}
        </ul>
      )}
    </section>
  )
}
