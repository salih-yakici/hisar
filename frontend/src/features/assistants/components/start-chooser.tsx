import { ArrowRightIcon, LayoutTemplateIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AssistantArt } from "@/components/shared/assistant-art"
import { useCatalog } from "../hooks/use-assistants"

/** Yeni asistanın ilk ekranı: sıfırdan mı, şablondan mı. */
export function StartChooser({ onBlank, onTemplates }: { onBlank: () => void; onTemplates: () => void }) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const count = catalog.data?.length
  const options = [
    {
      key: "blank",
      icon: PlusIcon,
      title: t("Sıfırdan başla"),
      body: t("Boş bir asistan: bilgi tabanını, araçları, bağlı sistemleri ve talimatı adım adım sen seçersin."),
      onClick: onBlank,
    },
    {
      key: "template",
      icon: LayoutTemplateIcon,
      title: t("Şablondan başla"),
      body:
        count === undefined
          ? t("Hazır bir asistanla başla; talimatı, araçları ve örnek soruları gelir, sonra değiştirebilirsin.")
          : t(
              "{{count}} hazır şablondan birini seç; talimatı, araçları ve örnek soruları gelir, sonra değiştirebilirsin.",
              { count }
            ),
      onClick: onTemplates,
    },
  ]
  return (
    <section aria-labelledby="start-title" className="flex flex-col gap-4">
      <h2 id="start-title" className="text-base font-semibold">
        {t("Nasıl başlamak istersin?")}
      </h2>
      <div className="grid gap-4 sm:grid-cols-2">
        {options.map((o) => (
          <button
            key={o.key}
            type="button"
            onClick={o.onClick}
            className="group flex flex-col overflow-hidden rounded-xl border bg-card text-left shadow-xs transition-[border-color,box-shadow,transform] duration-200 ease-out outline-none hover:-translate-y-0.5 hover:border-primary/50 hover:shadow-md focus-visible:ring-3 focus-visible:ring-ring/50 motion-reduce:transform-none"
          >
            <span className="h-24">
              <AssistantArt seed={`start-${o.key}`} />
            </span>
            <span className="flex flex-col gap-2 p-5">
              <span className="flex items-center gap-2 text-card-title font-semibold">
                <span className="flex size-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <o.icon aria-hidden className="size-4" />
                </span>
                {o.title}
                <ArrowRightIcon
                  aria-hidden
                  className="ml-auto size-4 text-muted-foreground transition-[color] duration-150 group-hover:text-primary"
                />
              </span>
              <span className="text-label text-muted-foreground">{o.body}</span>
            </span>
          </button>
        ))}
      </div>
    </section>
  )
}
