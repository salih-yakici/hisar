import { Link, createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { TaskApprovals } from "@/features/tasks/components/task-approvals"
import { TaskOrg } from "@/features/tasks/components/task-org"
import { TasksPanel } from "@/features/tasks/components/tasks-panel"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/gorevler")({ component: TasksPage })

/** Otonom görevler (OT O1–O2): herkes kendi adına görev açar; yönetici kurumdakilerin hepsini görür ve durdurur.
 * Onay bekleyen yazma işlemleri (kademe 2) sayfanın başında, sahibinin onay kutusunda. */
function TasksPage() {
  const { t } = useTranslation()
  const me = useMe()
  useDocumentTitle(t("Görevler"))
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Görevler")}
        description={t(
          "Asistanlara zamanlanmış ya da olayla tetiklenen iş ver: her sabah özet, kart kapanınca not. Görev, oluşturanın hesabı ve yetkisiyle çalışır; yazma işlemleri yalnızca onun onayıyla yapılır."
        )}
        actions={
          <Button asChild variant="ghost">
            <Link to="/ayarlar" search={{ bolum: "gorevler" }} hash="gorev-sinirlari">
              {t("Görev ayarları")}
            </Link>
          </Button>
        }
      />
      <TaskApprovals />
      <TaskOrg owner={me.role === "owner"} manager={me.role === "owner" || me.role === "admin"} />
      <TasksPanel manager={me.role === "owner" || me.role === "admin"} />
    </div>
  )
}
