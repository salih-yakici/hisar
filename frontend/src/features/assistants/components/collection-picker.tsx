import { useId } from "react"
import { Link } from "@tanstack/react-router"
import { Trans, useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import type { Collection } from "@/lib/collections/types"

/**
 * Bilgi tabanı seçimi (docs/10: çoklu, her zaman değiştirilebilir). Erişim grubu rozeti: API'den gelen
 * istek bağlı koleksiyonun hepsinde arar; portal kullanıcısı yalnızca kendi gruplarının gördüğünde.
 */
export function CollectionPicker({
  collections,
  value,
  onChange,
  disabled,
}: {
  collections: Collection[]
  value: string[]
  onChange: (ids: string[]) => void
  disabled?: boolean
}) {
  const id = useId()
  const { t } = useTranslation()
  if (collections.length === 0) {
    return (
      <p className="text-label text-muted-foreground">
        <Trans
          i18nKey="Henüz koleksiyon yok. <link>Koleksiyon oluştur</link> (yeni sekmede açılır) ve dokümanlarını yükle; buraya dönünce listede görünür."
          components={{
            link: (
              <Link
                to="/collections"
                search={{ create: true }}
                target="_blank"
                rel="noopener"
                className="text-primary underline-offset-4 hover:underline"
              />
            ),
          }}
        />
      </p>
    )
  }
  const toggle = (cid: string, on: boolean) => onChange(on ? [...value, cid] : value.filter((v) => v !== cid))
  return (
    <ul className="flex flex-col divide-y rounded-md border">
      {collections.map((c) => (
        <li key={c.id}>
          <label
            htmlFor={`${id}-${c.id}`}
            className="flex min-h-11 cursor-pointer items-center gap-3 px-3 py-2 has-[:disabled]:cursor-not-allowed"
          >
            <input
              id={`${id}-${c.id}`}
              type="checkbox"
              className="size-4 shrink-0 accent-[var(--primary)]"
              checked={value.includes(c.id)}
              disabled={disabled}
              onChange={(e) => toggle(c.id, e.target.checked)}
            />
            <span className="flex min-w-0 flex-1 flex-col">
              <span className="truncate text-sm">{c.name}</span>
              <span className="text-xs text-muted-foreground tabular-nums">
                {t("{{ready}} / {{total}} doküman hazır", { ready: c.ready_count, total: c.document_count })}
              </span>
            </span>
            {c.allowed_groups.length > 0 ? (
              <span className="flex flex-wrap justify-end gap-1">
                {c.allowed_groups.map((g) => (
                  <StatusBadge key={g} tone="neutral">
                    <span className="font-mono" translate="no">
                      {g}
                    </span>
                  </StatusBadge>
                ))}
              </span>
            ) : (
              <StatusBadge tone="neutral">{t("Herkes")}</StatusBadge>
            )}
          </label>
        </li>
      ))}
    </ul>
  )
}
