import { Link, createFileRoute } from "@tanstack/react-router"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { AssistantsList } from "@/features/assistants/components/assistants-list"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/asistanlar/")({
  component: AssistantsPage,
})

function AssistantsPage() {
  useDocumentTitle("Asistanlar")
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin" // arayüz kolaylığı; backend denetler
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Asistanlar"
        description="Dokümanlarına dayanarak cevap veren asistanların. Portaldan dene, uygulamandan API ile kullan."
        actions={
          canManage ? (
            <>
              <Button asChild variant="outline">
                <Link to="/asistanlar/katalog">Katalog</Link>
              </Button>
              <Button asChild>
                <Link to="/asistanlar/yeni">Yeni asistan</Link>
              </Button>
            </>
          ) : undefined
        }
      />
      <AssistantsList canManage={canManage} />
    </div>
  )
}
