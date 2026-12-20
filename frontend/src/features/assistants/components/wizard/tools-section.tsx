/** Yetenekler › Araçlar bölümü (ATA): yerleşik araçların hepsi tek desende, alt başlıkla gruplu ve tek satır. Sayaç
 * görünen satırları sayar; `tools` alanının hatası (araç sınırı) bu bölümde. */
import type { ReactNode } from "react"
import { Controller, useWatch } from "react-hook-form"
import { WrenchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { CALCULATE_TOOLS, DOCUMENT_TOOLS, PRESENTATION_TOOL } from "@/features/assistants/tools"
import { RETRIEVAL_TOOL } from "@/features/assistants/retrieval"
import { BrowserCard } from "@/features/assistants/components/wizard/browser-card"
import { CodeExecCard } from "@/features/assistants/components/wizard/code-exec-card"
import { PresentationCard } from "@/features/assistants/components/wizard/presentation-card"
import { RetrievalCard } from "@/features/assistants/components/wizard/retrieval-card"
import { WebSearchCard } from "@/features/assistants/components/wizard/web-search-card"
import { CapabilitySection, CheckRow } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"
import { k } from "@/lib/i18n"

/** Satırların sırası ve adı (başlık özeti ve sayaç); `tools` dışındaki iki araç kendi boolean alanında. */
const ROWS = [
  ...DOCUMENT_TOOLS.map((x) => ({ key: x.name, label: x.label })),
  ...CALCULATE_TOOLS.map((x) => ({ key: x.name, label: x.label })),
  { key: "code_exec", label: k("Kod çalıştırma (sandbox)") },
  { key: WEB_SEARCH_TOOL, label: k("İnternette ara") },
  { key: "browser", label: k("Web tarayıcısı") },
  { key: PRESENTATION_TOOL, label: k("Sunum hazırla") },
] as const

export type ToolsSectionProps = {
  form: Form
  codeExecAvailable?: boolean
  browserAvailable?: boolean
  browserNoDomains?: boolean
  webSearchAvailable?: boolean
  presentationsAvailable?: boolean
  canManagePresentations?: boolean
}

export function ToolsSection({
  form,
  codeExecAvailable = true,
  browserAvailable = false,
  browserNoDomains = false,
  webSearchAvailable = false,
  presentationsAvailable = false,
  canManagePresentations = false,
}: ToolsSectionProps) {
  const { errors } = form.formState
  const { t } = useTranslation()
  const [tools, codeExec, browser] = useWatch({ control: form.control, name: ["tools", "code_exec", "browser"] })
  const on = (key: string) => (key === "code_exec" ? codeExec : key === "browser" ? browser : tools.includes(key))
  const chosen = ROWS.filter((r) => on(r.key)).map((r) => t(r.label))
  return (
    <CapabilitySection
      id="capability-tool"
      icon={WrenchIcon}
      title={t("Araçlar")}
      summary={chosen.length ? chosen.join(", ") : t("Seçilmedi")}
      count={`${chosen.length}/${ROWS.length}`}
      error={errors.tools?.message}
    >
      <Controller
        control={form.control}
        name="tools"
        render={({ field }) => {
          const row = (tool: (typeof DOCUMENT_TOOLS)[number] | (typeof CALCULATE_TOOLS)[number]) => (
            <CheckRow
              key={tool.name}
              id={`wz-tool-${tool.name}`}
              checked={field.value.includes(tool.name)}
              onChange={(next) =>
                field.onChange(next ? [...field.value, tool.name] : field.value.filter((v) => v !== tool.name))
              }
              title={t(tool.label)}
              help={t(tool.help)}
            />
          )
          return (
            <div className="flex flex-col gap-5">
              <ToolGroup id="wz-tools-calc" title={t("Hesap ve kod")}>
                {CALCULATE_TOOLS.map(row)}
                <CodeExecCard form={form} available={codeExecAvailable} />
              </ToolGroup>
              <ToolGroup id="wz-tools-internet" title={t("İnternet")}>
                <WebSearchCard form={form} installed={webSearchAvailable} />
                <BrowserCard form={form} available={browserAvailable} noDomains={browserNoDomains} />
              </ToolGroup>
              <ToolGroup id="wz-tools-docgen" title={t("Belge üretimi")}>
                <PresentationCard form={form} installed={presentationsAvailable} canManage={canManagePresentations} />
              </ToolGroup>
              <ToolGroup id="wz-tools-documents" title={t("Belgeler")}>
                {DOCUMENT_TOOLS.map(row)}
                {field.value.includes(RETRIEVAL_TOOL) && <RetrievalCard form={form} />}
              </ToolGroup>
            </div>
          )
        }}
      />
    </CapabilitySection>
  )
}
/** Araçlar içindeki alt başlıklı grup (ör. Hesap ve kod). */
export function ToolGroup({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <div role="group" aria-labelledby={id} className="flex flex-col gap-2">
      <span id={id} className="font-mono text-2xs font-medium tracking-widest text-muted-foreground uppercase">
        {title}
      </span>
      {children}
    </div>
  )
}
