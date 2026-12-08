import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { Button } from "@/components/ui/button"
import { PUBLIC_API_URL } from "@/lib/config"

/** Kısa başlangıç kılavuzu (MH): adres ve Modeller bağlantısı; örnekler ve sınırlar Modeller sayfasında. */
export function Quickstart({ canSeeModels }: { canSeeModels: boolean }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="start-title" className="flex flex-col gap-4 rounded-lg border bg-card p-5">
      <div>
        <h2 id="start-title" className="text-card-title font-medium">
          {t("Başlangıç kılavuzu")}
        </h2>
        <p className="mt-1 text-muted-foreground">
          {t("API OpenAI uyumludur; mevcut SDK'nda yalnızca adresi ve anahtarı değiştir.")}
        </p>
      </div>
      <CodeBlock code={PUBLIC_API_URL} label="base_url" />
      {canSeeModels && (
        <Button asChild variant="outline" className="self-start">
          <Link to="/models">{t("Modeller ve örnekler")}</Link>
        </Button>
      )}
    </section>
  )
}
