/** Sohbet ekranının sol paneli: yeni sohbet, genel asistan, kişinin asistanları ve ayrı kaydırılan geçmiş. */
import type { ReactNode } from "react"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { GENERAL_VALUE } from "./target-picker"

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
  assistants,
  extra,
  onPick,
  onNew,
  history,
  search,
}: {
  value: string
  generalEnabled: boolean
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
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <Button variant="outline" onClick={onNew} className="justify-start">
        <PlusIcon aria-hidden /> {t("Yeni sohbet")}
      </Button>
      <nav aria-label={t("Kiminle konuşacağını seç")} className="flex flex-col gap-0.5">
        {generalEnabled && (
          <TargetRow
            active={value === GENERAL_VALUE}
            onClick={() => onPick(GENERAL_VALUE)}
            avatar={<AssistantAvatar seed="general-assistant" name={t("Genel asistan")} size="sm" />}
            name={t("Genel asistan")}
            hint={t("Yazı, özet, çeviri; kurum belgelerine bağlı değil")}
          />
        )}
        {extra && (
          <TargetRow
            active
            onClick={() => onPick(extra.value)}
            avatar={<AssistantAvatar seed="document-assistant" name={extra.label} size="sm" />}
            name={extra.label}
          />
        )}
        {assistants.length > 0 && (
          <>
            <h2 className="mt-3 mb-1 px-2 text-xs font-medium text-muted-foreground">{t("Asistanlarım")}</h2>
            <div className="flex max-h-56 flex-col gap-0.5 overflow-y-auto">
              {assistants.map((a) => (
                <TargetRow
                  key={a.id}
                  active={value === a.id}
                  onClick={() => onPick(a.id)}
                  avatar={
                    <AssistantAvatar avatar={a.avatar} seed={a.slug} name={a.name} assistantId={a.id} size="sm" />
                  }
                  name={a.name}
                  hint={a.description ?? undefined}
                />
              ))}
            </div>
          </>
        )}
      </nav>
      <section aria-label={t("Sohbet geçmişi")} className="flex min-h-0 flex-1 flex-col gap-1 border-t pt-3">
        <h2 className="px-2 text-xs font-medium text-muted-foreground">{t("Geçmiş")}</h2>
        {search && (
          <Input
            type="search"
            value={search.value}
            onChange={(e) => search.onChange(e.target.value)}
            placeholder={t("Geçmişte ara…")}
            aria-label={t("Sohbet geçmişinde ara")}
            maxLength={100}
            className="h-8 text-[13px]"
          />
        )}
        <div className="min-h-0 flex-1 overflow-y-auto">{history}</div>
      </section>
    </div>
  )
}

function TargetRow({
  active,
  onClick,
  avatar,
  name,
  hint,
}: {
  active: boolean
  onClick: () => void
  avatar: ReactNode
  name: string
  hint?: string
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={active ? "true" : undefined}
      className={cn(
        "flex min-h-11 w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none md:min-h-9",
        active && "bg-accent font-medium text-accent-foreground"
      )}
    >
      {avatar}
      <span className="flex min-w-0 flex-col">
        <span className="truncate">{name}</span>
        {hint && <span className="truncate text-xs font-normal text-muted-foreground">{hint}</span>}
      </span>
    </button>
  )
}

/** Türkçe büyük / küçük harf ve aksan duyarsız karşılaştırma için. */
export function fold(text: string): string {
  return text.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replace(/ı/g, "i")
}
