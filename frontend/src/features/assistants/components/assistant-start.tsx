import { ArrowRightIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { TemplateBrowser } from "./template-browser"
import { PanelReadiness, type ReadinessEnv } from "./template-readiness-parts"

/**
 * Yeni asistanın tek başlangıç ekranı (SGT): üstte "Sıfırdan başla", altında katalogla aynı hazır asistan ızgarası ve
 * paneli; panelde tek eylem "Bu şablonla devam et" (sihirbaz şablonla açılır).
 */
export function AssistantStart({
  onBlank,
  onPick,
  env,
}: {
  onBlank: () => void
  onPick: (slug: string) => void
  env: ReadinessEnv
}) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-8">
      <button
        type="button"
        onClick={onBlank}
        className="group flex w-full flex-wrap items-center gap-3 rounded-xl border bg-card p-5 text-left shadow-xs transition-[border-color,box-shadow] duration-150 outline-none hover:border-primary/50 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span
          aria-hidden
          className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-foreground"
        >
          <PlusIcon className="size-5" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-card-title font-semibold">{t("Sıfırdan başla")}</span>
          <span className="text-label text-muted-foreground">
            {t("Boş bir asistan: bilgi tabanını, araçları, bağlı sistemleri ve talimatı adım adım sen seçersin.")}
          </span>
        </span>
        <span className="ml-auto hidden items-center gap-1 text-xs font-medium text-primary sm:inline-flex">
          {t("Devam et")} <ArrowRightIcon aria-hidden className="size-3.5" />
        </span>
      </button>
      <section aria-labelledby="ready-made-title" className="flex flex-col gap-3">
        <h2 id="ready-made-title" className="text-base font-semibold">
          {t("Hazır asistanla başla")}
        </h2>
        <TemplateBrowser
          actions={(tpl) => (
            <Button onClick={() => onPick(tpl.slug)}>
              {t("Bu şablonla devam et")} <ArrowRightIcon aria-hidden />
            </Button>
          )}
          readiness={(tpl) => <PanelReadiness template={tpl} env={env} />}
          blankAction={
            <Button size="sm" variant="outline" className="w-fit" onClick={onBlank}>
              <PlusIcon aria-hidden /> {t("Sıfırdan asistan oluştur")}
            </Button>
          }
        />
      </section>
    </div>
  )
}
