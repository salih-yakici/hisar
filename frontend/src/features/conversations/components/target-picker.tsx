/** Yazma alanının alt çubuğundaki "kiminle" seçimi (GSA Kabul 1): genel asistan önde, açık koleksiyon sohbeti, sonra
 * kişinin asistanları. Seçenekler buradan kurulur, liste ve klavye `TargetCombobox`'ta. */
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { TargetCombobox, type TargetOption } from "./target-combobox"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { GENERAL_ASSISTANT, DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"

export interface PickerAssistant {
  id: string
  slug: string
  name: string
  description?: string | null
  avatar?: string | null
}

export function TargetPicker({
  value,
  generalEnabled,
  generalDocuments = false,
  assistants,
  extra,
  onPick,
}: {
  value: string
  generalEnabled: boolean
  /** Genel sohbette belge araması kurumda açık (GY) */
  generalDocuments?: boolean
  assistants: PickerAssistant[]
  /** Listede olmayan açık hedef (koleksiyon sohbeti) */
  extra?: { value: string; label: string }
  onPick: (value: string) => void
}) {
  const { t } = useTranslation()
  const options: TargetOption[] = [
    ...(generalEnabled
      ? [
          {
            value: GENERAL_VALUE,
            label: t("Genel asistan"),
            hint: generalDocuments
              ? t("Yazı, özet, çeviri; kurum belge bağladıysa erişebildiklerinde de arar")
              : t("Yazı, özet, çeviri; kurum belgelerine bağlı değil"),
            avatar: <AssistantAvatar seed={GENERAL_ASSISTANT} name={t("Genel asistan")} size="sm" />,
          },
        ]
      : []),
    ...(extra
      ? [{ ...extra, avatar: <AssistantAvatar seed={DOCUMENT_ASSISTANT} name={extra.label} size="sm" /> }]
      : []),
    ...assistants.map((a) => ({
      value: a.id,
      label: a.name,
      hint: a.description ?? undefined,
      avatar: <AssistantAvatar avatar={a.avatar} seed={a.slug} name={a.name} assistantId={a.id} size="sm" />,
    })),
  ]
  return <TargetCombobox value={value} options={options} onPick={onPick} />
}
