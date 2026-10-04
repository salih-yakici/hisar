import { Link } from "@tanstack/react-router"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { useAssistants, useCollectionChoices } from "../hooks/use-assistants"
import { AssistantBadge } from "./assistant-badge"

/** Liste (docs/10 › Asistanlar): ad, kaynak şablon, bağlı koleksiyonlar, rozet. */
export function AssistantsList({ canManage }: { canManage: boolean }) {
  const assistants = useAssistants()
  const collections = useCollectionChoices()
  if (assistants.isPending) return <LoadingSkeleton rows={3} />
  if (assistants.isError) return <ErrorState error={assistants.error} onRetry={() => assistants.refetch()} />
  if (assistants.data.length === 0) {
    return (
      <EmptyState
        description={
          canManage
            ? "Henüz asistan yok. Katalogdan bir şablon seç, koleksiyonuna bağla; üç adımda çalışan bir asistanın olur."
            : "Kurumunda henüz asistan yok. Yöneticin katalogdan bir asistan oluşturduğunda burada görünür."
        }
        action={
          canManage ? (
            <Button asChild>
              <Link to="/asistanlar/katalog">Kataloğa git</Link>
            </Button>
          ) : undefined
        }
      />
    )
  }
  const names = new Map((collections.data ?? []).map((c) => [c.id, c.name]))
  return (
    <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {assistants.data.map((a) => {
        const bound = a.collection_ids.map((id) => names.get(id)).filter(Boolean)
        return (
          <li
            key={a.id}
            className="relative flex flex-col gap-2 rounded-lg border bg-card p-5 has-[a:focus-visible]:ring-3 has-[a:focus-visible]:ring-ring/50"
          >
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-[15px] font-medium">
                <Link
                  to="/asistanlar/$assistantId"
                  params={{ assistantId: a.id }}
                  className="outline-none after:absolute after:inset-0"
                >
                  {a.name}
                </Link>
              </h2>
              <AssistantBadge verified={a.verified} />
            </div>
            {a.description && <p className="line-clamp-2 text-sm text-muted-foreground">{a.description}</p>}
            <dl className="mt-auto grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 pt-2 text-[13px]">
              <dt className="text-muted-foreground">Şablon</dt>
              <dd className="truncate">{a.template_name ?? "—"}</dd>
              <dt className="text-muted-foreground">Koleksiyon</dt>
              <dd className="truncate">{bound.length ? bound.join(", ") : "Bağlı değil"}</dd>
              <dt className="text-muted-foreground">API adı</dt>
              <dd className="truncate font-mono text-xs leading-5" translate="no">
                {a.model_name}
              </dd>
            </dl>
          </li>
        )
      })}
    </ul>
  )
}
