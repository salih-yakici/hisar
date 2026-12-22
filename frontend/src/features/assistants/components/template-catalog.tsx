import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import type { Template } from "../types"
import { ForkDialog } from "./fork-dialog"
import {
  ReadinessList,
  useTemplateReadiness,
  type ReadinessEnv,
} from "@/features/assistants/components/template-readiness-parts"
import { TemplateBrowser } from "./template-browser"

/** Katalog (docs/10): şablon tarayıcısı; önizlemede "Kullan" (adı + koleksiyonla hızlı oluştur) ve "Özelleştir"
 * (adım adım form şablonla açılır). Üye yalnızca inceler. */
export function TemplateCatalog({ canManage, env }: { canManage: boolean; env: ReadinessEnv }) {
  const { t } = useTranslation()
  const [chosen, setChosen] = useState<Template | null>(null)
  return (
    <>
      <TemplateBrowser
        actions={(tpl) =>
          canManage ? (
            <div className="flex flex-col gap-3">
              <PreviewReadiness template={tpl} env={env} />
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => setChosen(tpl)} aria-label={t("{{name}} şablonunu kullan", { name: tpl.name })}>
                  {t("Kullan")}
                </Button>
                <Button asChild variant="outline">
                  <Link
                    to="/assistants/new"
                    search={{ template: tpl.slug }}
                    aria-label={t("{{name}} şablonunu özelleştirerek oluştur", { name: tpl.name })}
                  >
                    {t("Özelleştir")}
                  </Link>
                </Button>
              </div>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">{t("Asistanı kurum yöneticisi oluşturur.")}</p>
          )
        }
      />
      <ForkDialog template={chosen} env={env} onOpenChange={(o) => !o && setChosen(null)} />
    </>
  )
}

/** Önizlemede şablonun ihtiyaçları: kurumda hazır mı, eksik mi (Kullan penceresindekiyle aynı liste). */
function PreviewReadiness({ template, env }: { template: Template; env: ReadinessEnv }) {
  const readiness = useTemplateReadiness(template, env)
  return <ReadinessList items={readiness.items} />
}
