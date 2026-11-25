import { useEffect, useRef, useState, useEffectEvent } from "react"
import { useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { GridToolbar, matches } from "@/components/shared/grid-toolbar"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { compareText } from "@/lib/format"
import { k } from "@/lib/i18n"
import { useCollections } from "../hooks/use-collections"
import type { Collection } from "../types"
import { CollectionCard } from "./collection-card"
import { CollectionFormDialog } from "./collection-form-dialog"
import { asString, useSessionState } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"

type SortKey = "updated" | "name" | "documents"
const SORTS = [
  { value: "updated", label: k("Son güncellenen") },
  { value: "name", label: k("Ada göre") },
  { value: "documents", label: k("En çok doküman") },
] as const
const SORTERS: Record<SortKey, (a: Collection, b: Collection) => number> = {
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  name: (a, b) => compareText(a.name, b.name),
  documents: (a, b) => b.document_count - a.document_count,
}

/** Liste: dört durum; oluşturma diyaloğu listeden bağımsız (ilk koleksiyonda boş durum sökülür). */
export function CollectionsPanel({
  canManage,
  openCreate = false,
  onCreateOpened,
}: {
  canManage: boolean
  openCreate?: boolean
  onCreateOpened?: () => void
}) {
  const { t } = useTranslation()
  const collections = useCollections()
  const navigate = useNavigate()
  const [dialog, setDialog] = useState(() => ({ open: openCreate && canManage, session: 0 }))
  const [query, setQuery] = useSessionState(STORAGE_KEYS.collectionsSearch, "", asString)
  const [sort, setSort] = useState<SortKey>("updated")
  const [archived, setArchived] = useState(false) // YT3: arşivdekiler ayrı görünüm (yalnızca düzenleyen görür)
  const createButtonRef = useRef<HTMLButtonElement>(null)
  const openDialog = () => setDialog((d) => ({ open: true, session: d.session + 1 }))
  // Adresteki ?create bir kez okunur (diyalog durumu başlatıcıda kuruldu); rota bildirimi olay, son hâliyle
  const createOpened = useEffectEvent(() => {
    if (openCreate) onCreateOpened?.()
  })
  useEffect(() => createOpened(), [])

  let content
  if (collections.isPending) content = <LoadingSkeleton rows={3} />
  else if (collections.isError) content = <ErrorState error={collections.error} onRetry={() => collections.refetch()} />
  else if (collections.data.length === 0)
    content = (
      <EmptyState
        art="koleksiyonlar"
        description={
          canManage
            ? t(
                "Koleksiyon, asistanın yanıt verirken dayandığı doküman kümesidir. İlk koleksiyonunu oluştur, sonra dokümanlarını yükle."
              )
            : t("Sana açık bir koleksiyon yok. Koleksiyonları kurumunun sahibi veya yöneticisi oluşturur.")
        }
        action={canManage ? <Button onClick={openDialog}>{t("İlk koleksiyonunu oluştur")}</Button> : undefined}
      />
    )
  else {
    const archivedCount = collections.data.filter((c) => c.archived_at).length
    const shown = collections.data
      .filter((c) => Boolean(c.archived_at) === archived)
      .filter((c) => matches(query, c.name, c.description, ...c.allowed_groups))
      .sort(SORTERS[sort])
    content = (
      <div className="flex flex-col gap-4">
        {canManage && (
          <div className="flex justify-end">
            <Button ref={createButtonRef} onClick={openDialog}>
              {t("Koleksiyon oluştur")}
            </Button>
          </div>
        )}
        <GridToolbar
          count={shown.length}
          noun={t("koleksiyon", { count: shown.length })}
          query={query}
          onQuery={setQuery}
          sort={sort}
          onSort={setSort}
          sorts={SORTS}
          searchLabel={t("Koleksiyonlarda ara…")}
        />
        {(archivedCount > 0 || archived) && (
          <label className="flex w-fit items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4 accent-[var(--primary)]"
              checked={archived}
              onChange={(e) => setArchived(e.target.checked)}
            />
            {t("Arşivdekileri göster ({{count}})", { count: archivedCount })}
          </label>
        )}
        {shown.length === 0 ? (
          <EmptyState
            description={
              query
                ? t("“{{query}}” ile eşleşen koleksiyon yok.", { query })
                : archived
                  ? t("Arşivde koleksiyon yok.")
                  : t("Etkin koleksiyon yok. Arşivdekileri göstermek için yukarıdaki kutuyu işaretle.")
            }
          />
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {shown.map((c) => (
              <CollectionCard key={c.id} collection={c} />
            ))}
          </div>
        )}
      </div>
    )
  }

  return (
    <>
      {content}
      {canManage && (
        <CollectionFormDialog
          key={dialog.session}
          open={dialog.open}
          onOpenChange={(open) => setDialog((d) => ({ ...d, open }))}
          // Yeni koleksiyonun ilk işi doküman yüklemek: doğrudan detaya
          onSaved={(c) => navigate({ to: "/collections/$collectionId", params: { collectionId: c.id } })}
        />
      )}
    </>
  )
}
