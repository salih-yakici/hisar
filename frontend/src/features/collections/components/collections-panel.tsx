import { useEffect, useRef, useState } from "react"
import { useNavigate } from "@tanstack/react-router"

import { EmptyState } from "@/components/shared/empty-state"
import { GridToolbar, matches } from "@/components/shared/grid-toolbar"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { useCollections } from "../hooks/use-collections"
import type { Collection } from "../types"
import { CollectionCard } from "./collection-card"
import { CollectionFormDialog } from "./collection-form-dialog"

type SortKey = "updated" | "name" | "documents"
const SORTS = [
  { value: "updated", label: "Son güncellenen" },
  { value: "name", label: "Ada göre" },
  { value: "documents", label: "En çok doküman" },
] as const
const SORTERS: Record<SortKey, (a: Collection, b: Collection) => number> = {
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  name: (a, b) => a.name.localeCompare(b.name, "tr"),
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
  const collections = useCollections()
  const navigate = useNavigate()
  const [dialog, setDialog] = useState(() => ({ open: openCreate && canManage, session: 0 }))
  const [query, setQuery] = useState("")
  const [sort, setSort] = useState<SortKey>("updated")
  const createButtonRef = useRef<HTMLButtonElement>(null)
  const openDialog = () => setDialog((d) => ({ open: true, session: d.session + 1 }))
  useEffect(() => {
    if (openCreate) onCreateOpened?.()
    // yalnızca ilk çizimde
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  let content
  if (collections.isPending) content = <LoadingSkeleton rows={3} />
  else if (collections.isError) content = <ErrorState error={collections.error} onRetry={() => collections.refetch()} />
  else if (collections.data.length === 0)
    content = (
      <EmptyState
        description={
          canManage
            ? "Koleksiyon, asistanın yanıt verirken dayandığı doküman kümesidir. İlk koleksiyonunu oluştur, sonra dokümanlarını yükle."
            : "Sana açık bir koleksiyon yok. Koleksiyonları kurumunun sahibi veya yöneticisi oluşturur."
        }
        action={canManage ? <Button onClick={openDialog}>İlk koleksiyonunu oluştur</Button> : undefined}
      />
    )
  else {
    const shown = collections.data
      .filter((c) => matches(query, c.name, c.description, ...c.allowed_groups))
      .sort(SORTERS[sort])
    content = (
      <div className="flex flex-col gap-4">
        {canManage && (
          <div className="flex justify-end">
            <Button ref={createButtonRef} onClick={openDialog}>
              Koleksiyon oluştur
            </Button>
          </div>
        )}
        <GridToolbar
          count={shown.length}
          noun="koleksiyon"
          query={query}
          onQuery={setQuery}
          sort={sort}
          onSort={setSort}
          sorts={SORTS}
          searchLabel="Koleksiyonlarda ara…"
        />
        {shown.length === 0 ? (
          <EmptyState description={`“${query}” ile eşleşen koleksiyon yok.`} />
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
          onSaved={(c) => navigate({ to: "/koleksiyonlar/$collectionId", params: { collectionId: c.id } })}
        />
      )}
    </>
  )
}
