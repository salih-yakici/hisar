import { ArrowLeftIcon, ArrowRightIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { TemplateBrowser } from "./template-browser"

/** Sihirbazın şablon adımı: geri bağlantısı, başlık ve "Bu şablonla devam et". */
export function TemplatePicker({
  onPick,
  onBack,
  onBlank,
}: {
  onPick: (slug: string) => void
  onBack: () => void
  onBlank: () => void
}) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="template-title" className="flex flex-col gap-4">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex w-fit items-center gap-1 rounded-md text-label text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <ArrowLeftIcon aria-hidden className="size-3.5" /> {t("Başlangıç seçimi")}
      </button>
      <div className="flex flex-col gap-1">
        <h2 id="template-title" className="text-base font-semibold">
          {t("Şablon seç")}
        </h2>
        <p className="text-label text-muted-foreground">
          {t("Şablon başlangıçtır: sonraki adımlarda koleksiyonunu bağlar, talimatı ve araçları değiştirirsin.")}
        </p>
      </div>
      <TemplateBrowser
        actions={(tpl) => (
          <Button onClick={() => onPick(tpl.slug)}>
            {t("Bu şablonla devam et")} <ArrowRightIcon aria-hidden />
          </Button>
        )}
        blankAction={
          <Button size="sm" variant="outline" className="w-fit" onClick={onBlank}>
            <PlusIcon aria-hidden /> {t("Sıfırdan başla")}
          </Button>
        }
      />
    </section>
  )
}
