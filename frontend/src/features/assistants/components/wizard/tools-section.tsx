/** Yetenekler › Araçlar bölümü: yerleşik araç kutucukları ve doküman aramasının kipi. */
import { Controller, useWatch } from "react-hook-form"
import { WrenchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { CHECKBOX_TOOLS, TOOLS } from "@/features/assistants/tools"
import { RETRIEVAL_TOOL } from "@/features/assistants/retrieval"
import { RetrievalCard } from "@/features/assistants/components/wizard/retrieval-card"
import { CapabilitySection, ToggleCard } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

export function ToolsSection({ form }: { form: Form }) {
  const { errors } = form.formState
  const { t } = useTranslation()
  const tools = useWatch({ control: form.control, name: "tools" })
  return (
    <CapabilitySection
      id="capability-tool"
      icon={WrenchIcon}
      title={t("Araçlar")}
      selected={tools.length}
      total={TOOLS.length}
      error={errors.tools?.message}
    >
      <Controller
        control={form.control}
        name="tools"
        render={({ field }) => (
          <div className="grid gap-2 sm:grid-cols-2">
            {CHECKBOX_TOOLS.map((tool) => (
              <ToggleCard
                key={tool.name}
                checked={field.value.includes(tool.name)}
                onChange={(on) =>
                  field.onChange(on ? [...field.value, tool.name] : field.value.filter((v) => v !== tool.name))
                }
                title={t(tool.label)}
                body={t(tool.help)}
              />
            ))}
          </div>
        )}
      />
      {tools.includes(RETRIEVAL_TOOL) && (
        <div className="mt-3">
          <RetrievalCard form={form} />
        </div>
      )}
    </CapabilitySection>
  )
}
