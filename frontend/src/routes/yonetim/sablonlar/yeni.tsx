import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { TemplateDraftEditor } from "@/features/ops/components/template-draft-editor"

export const Route = createFileRoute("/yonetim/sablonlar/yeni")({ component: NewTemplatePage })

function NewTemplatePage() {
  const { t } = useTranslation()
  const navigate = Route.useNavigate()
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <PageHeader
        title={t("Yeni şablon")}
        description={t(
          "YAML dosyasını yükle ya da formu doldur. Taslak kaydedilir; kurumlar sen yayımlayana kadar görmez."
        )}
      />
      <TemplateDraftEditor
        onSaved={(saved) => void navigate({ to: "/yonetim/sablonlar/$slug", params: { slug: saved.slug } })}
      />
    </div>
  )
}
