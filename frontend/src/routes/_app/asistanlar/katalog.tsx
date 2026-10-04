import { Link, createFileRoute } from "@tanstack/react-router"
import { ArrowLeftIcon } from "lucide-react"

import { PageHeader } from "@/components/shared/page-header"
import { CatalogGrid } from "@/features/assistants/components/catalog-grid"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/asistanlar/katalog")({
  component: CatalogPage,
})

function CatalogPage() {
  useDocumentTitle("Katalog")
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <Link
          to="/asistanlar"
          className="inline-flex w-fit items-center gap-1 text-[13px] text-muted-foreground underline-offset-4 hover:underline"
        >
          <ArrowLeftIcon aria-hidden className="size-3.5" /> Asistanlar
        </Link>
        <PageHeader
          title="Katalog"
          description="Hazır asistan şablonları. Birini seç, koleksiyonuna bağla; talimatı sonra özelleştirebilirsin."
        />
      </div>
      <CatalogGrid canManage={canManage} />
    </div>
  )
}
