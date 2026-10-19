import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { useMe } from "@/features/auth/hooks/use-me"
import { TasksPanel } from "@/features/tasks/components/tasks-panel"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/gorevler")({ component: TasksPage })

/** Otonom görevler (OT O1): zamanlanmış, salt okunur asistan işleri — owner/admin. */
function TasksPage() {
  const { t } = useTranslation()
  const me = useMe()
  useDocumentTitle(t("Görevler"))
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Görevler")}
        description={t(
          "Asistanlara zamanlanmış iş ver: her sabah özet, her hafta rapor. Görev, oluşturanın hesabı ve yetkisiyle çalışır ve yalnızca okur; bağlı sistemlere yazmaz."
        )}
      />
      {canManage ? <TasksPanel /> : <EmptyState description={t("Görevleri kurum yöneticileri yönetir.")} />}
    </div>
  )
}
