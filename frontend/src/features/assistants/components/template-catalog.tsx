import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { ArrowRightIcon, PlusIcon } from "lucide-react"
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

/** Katalog (docs/10): şablon tarayıcısı; panelde "Bu şablonla başla" (adı + koleksiyonla hızlı oluştur) ve "Adım adım
 * özelleştir" (sihirbaz şablonla açılır), kurumdaki hazırlık. Üye yalnızca inceler. */
export function TemplateCatalog({ canManage, env }: { canManage: boolean; env: ReadinessEnv }) {
  const { t } = useTranslation()
  const [chosen, setChosen] = useState<Template | null>(null)
  return (
    <>
      <TemplateBrowser
        actions={(tpl) =>
          canManage ? (
            <>
              <Button asChild variant="outline">
                <Link
                  to="/assistants/new"
                  search={{ template: tpl.slug }}
                  aria-label={t("{{name}} şablonunu adım adım özelleştir", { name: tpl.name })}
                >
                  {t("Adım adım özelleştir")}
                </Link>
              </Button>
              <Button onClick={() => setChosen(tpl)} aria-label={t("{{name}} şablonuyla başla", { name: tpl.name })}>
                {t("Bu şablonla başla")} <ArrowRightIcon aria-hidden />
              </Button>
            </>
          ) : (
            <p className="basis-full text-xs text-muted-foreground">{t("Asistanı kurum yöneticisi oluşturur.")}</p>
          )
        }
        readiness={canManage ? (tpl) => <PreviewReadiness template={tpl} env={env} /> : undefined}
        blankAction={
          canManage ? (
            <Button asChild size="sm" variant="outline" className="w-fit">
              <Link to="/assistants/new" search={{ from: "blank" }}>
                <PlusIcon aria-hidden /> {t("Sıfırdan asistan oluştur")}
              </Link>
            </Button>
          ) : undefined
        }
      />
      <ForkDialog template={chosen} env={env} onOpenChange={(o) => !o && setChosen(null)} />
    </>
  )
}

/** Paneldeki hazırlık: şablonun ihtiyaçları kurumda hazır mı, eksik mi ("Bu şablonla başla" penceresindekiyle aynı). */
function PreviewReadiness({ template, env }: { template: Template; env: ReadinessEnv }) {
  const { t } = useTranslation()
  const readiness = useTemplateReadiness(template, env)
  return <ReadinessList items={readiness.items} title={t("Kurumunda hazırlık")} />
}
