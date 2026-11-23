import { useState } from "react"
import { Link, useNavigate } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { formatNumber } from "@/lib/format"
import { collectionLevels } from "../access"
import { useCollections, useDocuments } from "../hooks/use-collections"
import { hasActiveDocuments } from "../status"
import type { Collection } from "../types"
import { ApiPanel } from "./api-panel"
import { ChatPanel } from "./chat-panel"
import { CollectionArchiveControls } from "@/features/collections/components/collection-archive-controls"
import { CollectionFormDialog } from "./collection-form-dialog"
import { DocumentsTable } from "./documents-table"
import { SearchPanel } from "./search-panel"
import { TrashPanel } from "./trash-panel"
import { UploadArea } from "./upload-area"

/** Koleksiyon detayı: başlık, erişim; sekmeler: dokümanlar ve Silinenler (görür ve üstü), asistana sor, arama
 * denemesi, erişimi yönetene API. Düğmeler kişinin kademesine göre (`access`, YT3), rol adına bakılmaz. */
export function CollectionDetail({
  collectionId,
  canPurge,
  chatNotice,
}: {
  collectionId: string
  /** Silinenler'deki dokümanı hemen kalıcı silmek (KVKK): `knowledge.collections.delete` */
  canPurge: boolean
  chatNotice?: string
}) {
  const collections = useCollections()
  const { t } = useTranslation()
  const back = (
    <Link
      to="/collections"
      className="inline-flex w-fit items-center gap-1 text-label text-muted-foreground underline-offset-4 hover:underline"
    >
      <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Koleksiyonlar")}
    </Link>
  )
  if (collections.isPending) return <LoadingSkeleton rows={4} />
  if (collections.isError) return <ErrorState error={collections.error} onRetry={() => collections.refetch()} />
  const collection = collections.data.find((c) => c.id === collectionId)
  if (!collection) {
    return (
      <div className="flex flex-col gap-4">
        {back}
        <EmptyState
          description={t("Bu koleksiyon bulunamadı: silinmiş ya da erişimin yok.")}
          action={
            <Button asChild variant="outline">
              <Link to="/collections">{t("Koleksiyonlara dön")}</Link>
            </Button>
          }
        />
      </div>
    )
  }
  return <Detail collection={collection} back={back} canPurge={canPurge} chatNotice={chatNotice} />
}

function Detail({
  collection,
  back,
  canPurge,
  chatNotice,
}: {
  collection: Collection
  back: React.ReactNode
  canPurge: boolean
  chatNotice?: string
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const level = collectionLevels(collection)
  const archived = !!collection.archived_at
  // Kalıcı silme: kaynakta `siler` ya da modül silme izni (karar 10: izin düzenleme vermez, yalnızca siler)
  const canDelete = level.delete || canPurge
  // Doküman listesi görür ve üstüne (kullanana 403): kullanan yalnızca sorar ve arar
  const documents = useDocuments(collection.id, level.view)
  const docs = documents.data ?? []
  const ready = docs.filter((d) => d.status === "ready").length
  const readyCount = documents.isSuccess ? ready : collection.ready_count

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        {back}
        <PageHeader
          title={collection.name}
          description={collection.description ?? undefined}
          actions={
            level.edit || (archived && canDelete) ? (
              <>
                {level.edit && !archived && (
                  <Button variant="outline" onClick={() => setEditing(true)}>
                    {t("Düzenle")}
                  </Button>
                )}
                <CollectionArchiveControls
                  collection={collection}
                  canArchive={level.edit}
                  canDelete={canDelete}
                  onDeleted={() => navigate({ to: "/collections" })}
                />
              </>
            ) : undefined
          }
        />
        {archived && (
          <p role="status" className="rounded-lg border border-warning/30 bg-warning/5 px-3 py-2 text-sm">
            {t("Bu koleksiyon arşivde: aramada, asistanlarda ve sohbette kullanılmaz; yükleme kapalı.")}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2 text-label text-muted-foreground">
          <span>{t("Kullananlar:")}</span>
          {collection.allowed_groups.length ? (
            collection.allowed_groups.map((g) => (
              <StatusBadge key={g} tone="neutral">
                <span className="font-mono" translate="no">
                  {g}
                </span>
              </StatusBadge>
            ))
          ) : (
            <StatusBadge tone="neutral">{t("Kurumdaki herkes")}</StatusBadge>
          )}
          {documents.isSuccess && (
            <span className="ml-auto tabular-nums" aria-live="polite">
              {t("{{ready}} / {{total}} doküman hazır", {
                ready: formatNumber(ready),
                total: formatNumber(docs.length),
              })}
              {hasActiveDocuments(docs) && t(" · işleniyor")}
            </span>
          )}
        </div>
      </div>

      <Tabs defaultValue={level.view ? "documents" : archived ? "none" : "chat"} className="gap-4">
        <TabsList className="max-w-full justify-start overflow-x-auto">
          {level.view && <TabsTrigger value="documents">{t("Dokümanlar")}</TabsTrigger>}
          {level.view && <TabsTrigger value="trash">{t("Silinenler")}</TabsTrigger>}
          {!archived && <TabsTrigger value="chat">{t("Asistana sor")}</TabsTrigger>}
          {!archived && <TabsTrigger value="search">{t("Arama dene")}</TabsTrigger>}
          {level.changeAccess && <TabsTrigger value="api">API</TabsTrigger>}
        </TabsList>
        {level.view && (
          <TabsContent value="documents" className="flex flex-col gap-6">
            {level.edit && !archived && <UploadArea collectionId={collection.id} />}
            {documents.isPending ? (
              <LoadingSkeleton rows={3} />
            ) : documents.isError ? (
              <ErrorState error={documents.error} onRetry={() => documents.refetch()} />
            ) : docs.length === 0 ? (
              <EmptyState
                description={
                  level.edit && !archived
                    ? t(
                        "Henüz doküman yok. Yukarıya dosya sürükle; işlenince asistanlar bu koleksiyondan yanıt verebilir."
                      )
                    : t("Bu koleksiyonda henüz doküman yok.")
                }
              />
            ) : (
              <DocumentsTable documents={docs} canManage={level.edit} />
            )}
          </TabsContent>
        )}
        {level.view && (
          <TabsContent value="trash">
            <TrashPanel collectionId={collection.id} canRestore={level.edit} canPurge={canPurge} />
          </TabsContent>
        )}
        {!archived && (
          <TabsContent value="chat">
            <ChatPanel collectionId={collection.id} readyCount={readyCount} notice={chatNotice} />
          </TabsContent>
        )}
        {!archived && (
          <TabsContent value="search">
            <SearchPanel collectionId={collection.id} readyCount={readyCount} />
          </TabsContent>
        )}
        {level.changeAccess && (
          <TabsContent value="api">
            <ApiPanel collection={collection} onEdit={() => setEditing(true)} />
          </TabsContent>
        )}
      </Tabs>

      {level.edit && editing && (
        <CollectionFormDialog open={editing} onOpenChange={setEditing} collection={collection} />
      )}
    </div>
  )
}
