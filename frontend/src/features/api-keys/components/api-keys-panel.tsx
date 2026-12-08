import { useEffect, useRef, useState, useEffectEvent } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { useApiKeys } from "../hooks/use-api-keys"
import { CreateKeyDialog } from "./create-key-dialog"
import { KeysTable } from "./keys-table"

/** Veri bağlayan bileşen: dört durum paylaşılan bileşenlerle (ANAYASA §4.1 kural 3). */
export function ApiKeysPanel({
  canManage,
  openCreate = false,
  onCreateOpened,
  canSeeModels = false,
}: {
  canManage: boolean
  /** Anahtar penceresinde kullanım seçimi ve örnek (`platform.catalog.view`, MH) */
  canSeeModels?: boolean
  /** Diyalog açık başlasın (onboarding bağlantısı) */
  openCreate?: boolean
  onCreateOpened?: () => void
}) {
  const keys = useApiKeys()
  const [dialog, setDialog] = useState(() => ({ open: openCreate && canManage, session: 0 }))
  // Adresteki ?create bir kez okunur (diyalog durumu başlatıcıda kuruldu); rota bildirimi olay, son hâliyle
  const createOpened = useEffectEvent(() => {
    if (openCreate) onCreateOpened?.()
  })
  useEffect(() => createOpened(), [])
  const createButtonRef = useRef<HTMLButtonElement>(null)
  const openDialog = () => setDialog((d) => ({ open: true, session: d.session + 1 }))

  return (
    <>
      <KeysContent keys={keys} canManage={canManage} onCreate={openDialog} createButtonRef={createButtonRef} />
      {canManage && (
        <CreateKeyDialog
          key={dialog.session}
          open={dialog.open}
          onOpenChange={(open) => setDialog((d) => ({ ...d, open }))}
          returnFocusRef={createButtonRef}
          canSeeModels={canSeeModels}
        />
      )}
    </>
  )
}

function KeysContent({
  keys,
  canManage,
  onCreate,
  createButtonRef,
}: {
  keys: ReturnType<typeof useApiKeys>
  canManage: boolean
  onCreate: () => void
  createButtonRef: React.RefObject<HTMLButtonElement | null>
}) {
  const { t } = useTranslation()
  if (keys.isPending) return <LoadingSkeleton rows={3} />
  if (keys.isError) return <ErrorState error={keys.error} onRetry={() => keys.refetch()} />
  if (keys.data.length === 0) {
    return (
      <EmptyState
        description={
          canManage
            ? t(
                "Uygulamandan model çağırmak için bir anahtar gerekir. Anahtar oluşturulduğunda yalnızca bir kez gösterilir."
              )
            : t("Henüz anahtar yok. Anahtarları kurumunun sahibi veya yöneticisi oluşturur.")
        }
        action={canManage ? <Button onClick={onCreate}>{t("İlk anahtarını oluştur")}</Button> : undefined}
      />
    )
  }
  return (
    <div className="flex flex-col gap-3">
      {canManage && (
        <div className="flex justify-end">
          <Button ref={createButtonRef} onClick={onCreate}>
            {t("Anahtar oluştur")}
          </Button>
        </div>
      )}
      <KeysTable keys={keys.data} canManage={canManage} />
    </div>
  )
}
