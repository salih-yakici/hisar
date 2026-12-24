/** Genel sohbetin arayacağı koleksiyonlar (GY): yalnızca `studio.assistants.manage` izni olan görür ve seçer.
 * Açıklama genel sohbete göre (kayıt TN6): API anahtarı ve görevlerde genel asistan belge görmez. */
import { Controller, useWatch, type UseFormReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { CollectionPicker } from "@/components/shared/collection-picker"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useCollectionChoices } from "@/lib/collections/hooks"
import type { GeneralAssistantFormValues } from "../schemas"

export function GeneralCollections({
  form,
  disabled,
}: {
  form: UseFormReturn<GeneralAssistantFormValues>
  disabled: boolean
}) {
  const { t } = useTranslation()
  const choices = useCollectionChoices()
  const [documents, selected] = useWatch({ control: form.control, name: ["documents", "collection_ids"] })
  const error = form.formState.errors.collection_ids?.message
  return (
    <section aria-labelledby="general-collections-title" className="flex flex-col gap-2">
      <h3 id="general-collections-title" className="text-sm font-medium">
        {t("Genel sohbetin arayacağı koleksiyonlar")}
      </h3>
      <p className="text-label text-muted-foreground">
        {t(
          "Genel sohbette her çalışan bu koleksiyonlardan yalnızca kendi gruplarının görebildiğinde arar; rozet koleksiyonu kimlerin görebildiğini gösterir. API anahtarıyla ya da görevlerde genel asistan belge aramaz."
        )}
      </p>
      {!documents && (
        <p className="text-label text-muted-foreground">
          {t("Belge araması kapalı. Seçim saklanır; açınca genel asistan bu koleksiyonlarda arar.")}
        </p>
      )}
      {documents && selected.length === 0 && (choices.data?.length ?? 0) > 0 && (
        <p className="text-label text-warning">
          {t("Henüz koleksiyon seçilmedi. Seçene kadar genel asistan belge aramaz.")}
        </p>
      )}
      {choices.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : choices.isError ? (
        <ErrorState error={choices.error} onRetry={() => void choices.refetch()} />
      ) : (
        <Controller
          control={form.control}
          name="collection_ids"
          render={({ field }) => (
            <CollectionPicker
              collections={choices.data}
              value={field.value}
              onChange={field.onChange}
              disabled={disabled}
            />
          )}
        />
      )}
      {error && <p className="text-xs text-destructive">{t(error)}</p>}
    </section>
  )
}
