import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { CentralLexiconPanel } from "@/features/ops/components/central-lexicon-panel"

export const Route = createFileRoute("/ops/voice-lexicon")({ component: CentralLexiconPage })

function CentralLexiconPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Merkezi sözlük"))
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Merkezi sözlük")}
        description={t(
          "Bütün kurumlarda seslendirmede geçerli okunuşlar: kısaltmalar, kurum adları, finans ve hukuk terimleri, birimler. Değişiklik en geç bir dakikada geçerli olur."
        )}
      />
      <CentralLexiconPanel />
    </div>
  )
}
