/** Sohbet ekranının sol paneli: yeni sohbet, kiminle (aranabilir seçici) ve kalan yüksekliği kullanan geçmiş. */
import type { ReactNode } from "react"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { TargetCombobox, type TargetOption } from "./target-combobox"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { GENERAL_ASSISTANT, DOCUMENT_ASSISTANT } from "@/lib/builtin-assistants"

export interface SidebarAssistant {
  id: string
  slug: string
  name: string
  description?: string | null
  avatar?: string | null
}

export function ChatSidebar({
  value,
  generalEnabled,
  generalDocuments = false,
  assistants,
  extra,
  onPick,
  onNew,
  history,
  search,
}: {
  value: string
  generalEnabled: boolean
  /** Genel sohbette belge araması kurumda açık (GY) */
  generalDocuments?: boolean
  assistants: SidebarAssistant[]
  /** Listede olmayan açık hedef (koleksiyon sohbeti) */
  extra?: { value: string; label: string }
  onPick: (value: string) => void
  onNew: () => void
  history: ReactNode
  /** Geçmişte arama (başlık ve hedef adı) */
  search?: { value: string; onChange: (value: string) => void }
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
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <div className="flex flex-col gap-2">
        <Button variant="outline" onClick={onNew} className="justify-start">
          <PlusIcon aria-hidden /> {t("Yeni sohbet")}
        </Button>
        <TargetCombobox value={value} options={options} onPick={onPick} />
      </div>
      <section aria-label={t("Sohbet geçmişi")} className="flex min-h-0 flex-1 flex-col gap-2 border-t pt-3">
        <div className="flex items-center justify-between gap-2 px-1">
          <h2 className="text-xs font-medium text-muted-foreground">{t("Geçmiş")}</h2>
        </div>
        {search && (
          <Input
            type="search"
            value={search.value}
            onChange={(e) => search.onChange(e.target.value)}
            placeholder={t("Geçmişte ara…")}
            aria-label={t("Sohbet geçmişinde ara")}
            maxLength={100}
            className="h-8 text-label"
          />
        )}
        <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">{history}</div>
      </section>
    </div>
  )
}
