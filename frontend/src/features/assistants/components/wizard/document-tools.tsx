/** Bilgi tabanı › Belgeleri nasıl kullansın? (ATA K1): belge araçları (ara, listele, oku) ve Dokümanlarda ara
 * seçiliyken arama kipi. Seçim `tools` alanına yazılır; alan Yetenekler adımında doğrulanır (araç sınırı tüm araçları
 * sayar), hatası burada da görünür. */
import { Controller } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { InlineError } from "@/components/shared/inline-error"
import { RetrievalCard } from "@/features/assistants/components/wizard/retrieval-card"
import { CheckRow } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { RETRIEVAL_TOOL } from "@/features/assistants/retrieval"
import { DOCUMENT_TOOLS } from "@/features/assistants/tools"

export function DocumentTools({ form }: { form: Form }) {
  const { t } = useTranslation()
  const error = form.formState.errors.tools?.message
  return (
    <section aria-labelledby="wz-doc-tools-title" className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h3 id="wz-doc-tools-title" className="text-sm font-medium">
          {t("Belgeleri nasıl kullansın?")}
        </h3>
        <p className="text-label text-muted-foreground">{t("Belge araçları seçili koleksiyonlarda çalışır.")}</p>
      </div>
      {error && <InlineError className="text-label">{t(error)}</InlineError>}
      <Controller
        control={form.control}
        name="tools"
        render={({ field }) => (
          <div className="flex flex-col gap-2">
            {DOCUMENT_TOOLS.map((tool) => (
              <CheckRow
                key={tool.name}
                id={`wz-tool-${tool.name}`}
                checked={field.value.includes(tool.name)}
                onChange={(on) =>
                  field.onChange(on ? [...field.value, tool.name] : field.value.filter((v) => v !== tool.name))
                }
                title={t(tool.label)}
                help={t(tool.help)}
              />
            ))}
            {field.value.includes(RETRIEVAL_TOOL) && <RetrievalCard form={form} />}
          </div>
        )}
      />
    </section>
  )
}
