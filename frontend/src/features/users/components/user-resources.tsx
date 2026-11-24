import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { resourceAccessOutKindValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { ResourceAccess } from "../types"
import { ACCESS_LABEL } from "@/lib/access-labels"

const KIND = enumMap(resourceAccessOutKindValues)<string>({
  assistant: k("Asistan"),
  collection: k("Koleksiyon"),
  installation: k("Kurulu ajan"),
  connection: k("Bağlantı"),
  voice: k("Ses"),
})
const LINK = "font-medium break-words text-primary underline-offset-4 hover:underline"

function ResourceName({ r }: { r: ResourceAccess }) {
  if (r.kind === "assistant")
    return (
      <Link to="/assistants/$assistantId" params={{ assistantId: r.id }} className={LINK}>
        {r.name}
      </Link>
    )
  if (r.kind === "collection")
    return (
      <Link to="/collections/$collectionId" params={{ collectionId: r.id }} className={LINK}>
        {r.name}
      </Link>
    )
  return <span className="font-medium break-words">{r.name}</span>
}

/**
 * Erişim sekmesi › Kaynaklar (YT3 adım 8): kişinin grupları (üst gruplar dahil) üzerinden kullandığı, gördüğü,
 * düzenlediği ya da sildiği kaynaklar ve hangi grup üzerinden. Modül izniyle gelen erişim izinler listesinde;
 * herkese açık kaynaklar burada yok.
 */
export function UserResources({ resources }: { resources: ResourceAccess[] }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="user-resources-h" className="flex flex-col rounded-lg border">
      <h3
        id="user-resources-h"
        className="flex items-center justify-between gap-2 border-b bg-muted/40 px-3 py-2 text-sm font-medium"
      >
        {t("Kaynaklar")}
        <span className="text-xs font-normal text-muted-foreground tabular-nums">{resources.length}</span>
      </h3>
      {resources.length === 0 ? (
        <p className="px-3 py-3 text-sm text-muted-foreground">
          {t(
            "Grupları üzerinden açılmış asistan, koleksiyon, bağlantı ya da ses yok. Kaynağın erişimine kişinin bir grubunu ekleyince burada görünür."
          )}
        </p>
      ) : (
        <ul className="flex flex-col divide-y">
          {resources.map((r) => (
            <li
              key={`${r.kind}:${r.id}`}
              className="flex flex-col gap-1.5 px-3 py-2 sm:flex-row sm:items-start sm:justify-between"
            >
              <span className="flex min-w-0 flex-col gap-0.5">
                <ResourceName r={r} />
                <span className="text-xs text-muted-foreground">{t(KIND[r.kind])}</span>
              </span>
              <span className="flex flex-wrap items-center gap-1 sm:max-w-[55%] sm:justify-end">
                <StatusBadge tone="neutral">{t(ACCESS_LABEL[r.level])}</StatusBadge>
                <span className="text-xs text-muted-foreground">
                  {t("{{groups}} grubu üzerinden", { groups: r.via.join(", ") })}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="border-t px-3 py-2 text-xs text-muted-foreground">
        {t(
          "Üst gruba verilen erişim alt gruplara iner; herkese açık kaynaklar ve modül izniyle gelen erişim burada listelenmez."
        )}
      </p>
    </section>
  )
}
