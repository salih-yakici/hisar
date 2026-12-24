import { createFileRoute } from "@tanstack/react-router"

import { TemplatePreview } from "@/features/assistants/components/template-preview"
import { TemplateDetail } from "@/features/ops/components/template-detail"

export const Route = createFileRoute("/ops/templates/$slug")({ component: TemplatePage })

/** Kart önizlemesi portal kataloğunun bileşeniyle: kurumun göreceği kartın aynısı. */
function TemplatePage() {
  const { slug } = Route.useParams()
  return <TemplateDetail slug={slug} preview={(card) => <TemplatePreview template={card} />} />
}
