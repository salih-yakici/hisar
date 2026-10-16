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
import { useCollections, useDocuments } from "../hooks/use-collections"
import { hasActiveDocuments } from "../status"
import { ApiPanel } from "./api-panel"
import { ChatPanel } from "./chat-panel"
import { CollectionFormDialog } from "./collection-form-dialog"
import { DeleteCollectionButton } from "./delete-collection-dialog"
import { DocumentsTable } from "./documents-table"
import { SearchPanel } from "./search-panel"
import { UploadArea } from "./upload-area"

/** Koleksiyon detayı: başlık, erişim grupları; sekmeler: dokümanlar (yükleme + liste), asistana sor, arama denemesi
 * ve yöneticiye API kullanımı. */
export function CollectionDetail({
  collectionId,
  canManage,
  chatNotice,
}: {
  collectionId: string
  canManage: boolean
  chatNotice?: string
}) {
  const collections = useCollections()
  const documents = useDocuments(collectionId)
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const { t } = useTranslation()

  const back = (
    <Link
      to="/koleksiyonlar"
      className="inline-flex w-fit items-center gap-1 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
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
              <Link to="/koleksiyonlar">{t("Koleksiyonlara dön")}</Link>
            </Button>
          }
        />
      </div>
    )
  }

  const docs = documents.data ?? []
  const ready = docs.filter((d) => d.status === "ready").length
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        {back}
        <PageHeader
          title={collection.name}
          description={collection.description ?? undefined}
          actions={
            canManage ? (
              <>
                <Button variant="outline" onClick={() => setEditing(true)}>
                  {t("Düzenle")}
                </Button>
                <DeleteCollectionButton collection={collection} onDeleted={() => navigate({ to: "/koleksiyonlar" })} />
              </>
            ) : undefined
          }
        />
        <div className="flex flex-wrap items-center gap-2 text-[13px] text-muted-foreground">
          <span>{t("Erişim:")}</span>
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

      <Tabs defaultValue="documents" className="gap-4">
        <TabsList>
          <TabsTrigger value="documents">{t("Dokümanlar")}</TabsTrigger>
          <TabsTrigger value="chat">{t("Asistana sor")}</TabsTrigger>
          <TabsTrigger value="search">{t("Arama dene")}</TabsTrigger>
          {canManage && <TabsTrigger value="api">API</TabsTrigger>}
        </TabsList>
        <TabsContent value="documents" className="flex flex-col gap-6">
          {canManage && <UploadArea collectionId={collectionId} />}

          {documents.isPending ? (
            <LoadingSkeleton rows={3} />
          ) : documents.isError ? (
            <ErrorState error={documents.error} onRetry={() => documents.refetch()} />
          ) : docs.length === 0 ? (
            <EmptyState
              description={
                canManage
                  ? t(
                      "Henüz doküman yok. Yukarıya dosya sürükle; işlenince asistanlar bu koleksiyondan yanıt verebilir."
                    )
                  : t("Bu koleksiyonda henüz doküman yok.")
              }
            />
          ) : (
            <DocumentsTable documents={docs} canManage={canManage} />
          )}
        </TabsContent>
        <TabsContent value="chat">
          {documents.isPending ? (
            <LoadingSkeleton rows={2} />
          ) : (
            <ChatPanel
              collectionId={collectionId}
              readyCount={documents.isSuccess ? ready : collection.ready_count}
              notice={chatNotice}
            />
          )}
        </TabsContent>
        <TabsContent value="search">
          {documents.isPending ? (
            <LoadingSkeleton rows={2} />
          ) : (
            <SearchPanel
              collectionId={collectionId}
              readyCount={documents.isSuccess ? ready : collection.ready_count}
            />
          )}
        </TabsContent>
        {canManage && (
          <TabsContent value="api">
            <ApiPanel collection={collection} onEdit={() => setEditing(true)} />
          </TabsContent>
        )}
      </Tabs>

      {canManage && editing && (
        <CollectionFormDialog open={editing} onOpenChange={setEditing} collection={collection} />
      )}
    </div>
  )
}
