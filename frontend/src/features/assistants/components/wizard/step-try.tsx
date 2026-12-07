/** Sihirbaz adımı: dene (taslakla sohbet) ve özet. */
import type { ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { FlaskConicalIcon, MessageSquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { AssistantArt } from "@/components/shared/assistant-art"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { EmbedPreview } from "../embed-preview"
import { CodeBlock } from "@/components/shared/code-block"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useAvailableModelsQuery, useModelLabel } from "@/lib/models/hooks"
import { samplingParamsFor } from "@/lib/models/sampling"
import { PUBLIC_API_URL } from "@/lib/config"
import { useCollectionChoices, useSkills } from "../../hooks/use-assistants"
import type { WizardValues } from "../../schemas"
import { TOOLS } from "../../tools"
import type { Assistant, AssistantDraft, Template } from "../../types"
import { EmbedPanel } from "../embed-panel"
import { VersionsPanel } from "@/features/assistants/components/lifecycle/versions-panel"
import { VoiceTryPanel } from "../voice-try-panel"
import { SummaryRow, StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import { definitionOf } from "@/features/assistants/wizard-values"

export function StepTry({
  assistant,
  values,
  dirty,
  canManage,
  canPublish = canManage,
  evaluation,
  openEvaluation,
}: {
  assistant?: Assistant
  values: WizardValues
  dirty: boolean
  canManage: boolean
  /** Sürümler sekmesi ve "Bu sürüme dön" yayın işlemidir: `düzenler` ya da `studio.assistants.publish` (YT3 K8) */
  canPublish?: boolean
  evaluation?: (draft: AssistantDraft | null) => ReactNode
  openEvaluation?: boolean
}) {
  const { t } = useTranslation()
  const models = useAvailableModelsQuery().data
  const draft: AssistantDraft = {
    definition: definitionOf(values, samplingParamsFor(models, values.model)),
    collection_ids: values.collection_ids,
  }
  if (!assistant) {
    return (
      <>
        <StepHead
          title={t("Dene ve yayınla")}
          body={t("Asistanı taslak olarak oluştur; sonra burada önizler ve yayınlarsın.")}
        />
        <p className="rounded-lg border border-dashed bg-card p-5 text-sm text-muted-foreground">
          {t(
            "Oluşturduktan sonra bu adımda pencere önizlemesi, değerlendirme, yayın, sürümler, API ile kullanım ve sitene gömme seçenekleri açılır. Yayınlanana kadar Sohbet'te ve API'de görünmez."
          )}
        </p>
      </>
    )
  }
  const manage = canManage && !!evaluation
  const versions = canPublish && !!evaluation
  // Ses kanalı kayıtlı tanımda açıksa (SES S6); görüşme yayındaki sürümle
  const voice = !!assistant.definition.voice
  return (
    <>
      <StepHead
        title={t("Dene ve yayınla")}
        body={
          dirty
            ? t(
                "Kaydedilmemiş değişiklik var: önizleme kayıtlı taslakla, API yayındaki sürümle çalışır; değerlendirme formdaki ayarlarla."
              )
            : t("Taslağı önizle ve ölç, yayınla; API ve gömülü pencere yayındaki sürümü kullanır.")
        }
      />
      <Tabs defaultValue={openEvaluation && manage ? "degerlendir" : manage ? "onizleme" : "api"} className="gap-4">
        <TabsList className="max-w-full justify-start overflow-x-auto">
          {manage && <TabsTrigger value="onizleme">{t("Önizleme")}</TabsTrigger>}
          {manage && <TabsTrigger value="degerlendir">{t("Değerlendir")}</TabsTrigger>}
          {voice && <TabsTrigger value="sesli">{t("Sesli dene")}</TabsTrigger>}
          <TabsTrigger value="api">{t("API ile kullan")}</TabsTrigger>
          {manage && <TabsTrigger value="gom">{t("Sitene göm")}</TabsTrigger>}
          {versions && <TabsTrigger value="versions">{t("Sürümler")}</TabsTrigger>}
        </TabsList>
        {manage && (
          <TabsContent value="onizleme">
            <EmbedPreview assistant={assistant} />
          </TabsContent>
        )}
        {manage && evaluation && <TabsContent value="degerlendir">{evaluation(dirty ? draft : null)}</TabsContent>}
        {voice && (
          <TabsContent value="sesli">
            <VoiceTryPanel assistant={assistant} />
          </TabsContent>
        )}
        <TabsContent value="api">
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-label text-muted-foreground">
                {t("OpenAI uyumlu API'de model adı olarak yaz; anahtar API anahtarları sayfasından.")}
              </p>
              {canManage ? (
                <Button asChild variant="outline" size="sm">
                  <Link to="/playground" search={{ assistant: assistant.id }}>
                    <FlaskConicalIcon aria-hidden /> {t("Playground'da aç")}
                  </Link>
                </Button>
              ) : (
                <Button asChild variant="outline" size="sm">
                  <Link to="/chat" search={{ assistant: assistant.id }}>
                    <MessageSquareIcon aria-hidden /> {t("Sohbette aç")}
                  </Link>
                </Button>
              )}
            </div>
            <CodeBlock code={assistant.model_name} label="model" />
            <p className="text-label text-muted-foreground">
              {assistant.published_version != null
                ? t(
                    "Bu ad yayındaki sürümü (v{{version}}) çalıştırır. Belirli bir sürüme sabitlemek için sonuna @v{{version}} ekle.",
                    {
                      version: assistant.published_version,
                    }
                  )
                : t("Asistan yayınlanana kadar bu ad API'de çalışmaz.")}
            </p>
            {assistant.test_version != null && assistant.test_version !== assistant.published_version && (
              <p className="text-label text-muted-foreground">
                {t("Test ortamındaki sürümü (v{{version}}) denemek için: {{model}}@test", {
                  version: assistant.test_version,
                  model: assistant.model_name,
                })}
              </p>
            )}
            <CodeBlock
              label={t("Terminal")}
              code={`# Anahtarı bir kez değişkene ata ("$" işaretsiz, tırnak içinde)
export HISAR_API_KEY="sk-..."

curl ${PUBLIC_API_URL}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "messages": [{"role": "user", "content": "Merhaba"}]}'`}
            />
            <CodeBlock
              label={t("Çalıştırma API'si: onay ve dosya")}
              code={`# ${t("Bitene ya da onay gerekene kadar bekler (stream: true → olaylar, background: true → 202)")}
curl ${PUBLIC_API_URL}/runs \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "input": "Merhaba"}'
# → {"id": "…", "status": "completed" | "requires_action", "output": {"text", "files"}, "required_action": …}

# ${t("Onay gerekiyorsa (API'de yazma: Onaylı): aynı anahtarla karar ver, çalıştırma kaldığı yerden sürer")}
curl ${PUBLIC_API_URL}/runs/<run_id>/actions/<action_id> \\
  -H "Authorization: Bearer $HISAR_API_KEY" -H "Content-Type: application/json" \\
  -d '{"decision": "approve"}'

# ${t("Üretilen dosya (kod çalıştırma): output.files[].id")}
curl -OJ ${PUBLIC_API_URL}/runs/<run_id>/files/<file_id> -H "Authorization: Bearer $HISAR_API_KEY"`}
            />
          </div>
        </TabsContent>
        {manage && (
          <TabsContent value="gom">
            <EmbedPanel assistant={assistant} />
          </TabsContent>
        )}
        {versions && (
          <TabsContent value="versions">
            <VersionsPanel assistant={assistant} />
          </TabsContent>
        )}
      </Tabs>
    </>
  )
}
export function Summary({
  values,
  templates,
  assistant,
}: {
  values: WizardValues
  templates: Template[]
  assistant?: Assistant
}) {
  const modelLabel = useModelLabel()
  const collections = useCollectionChoices()
  const skills = useSkills()
  const { t } = useTranslation()
  const template = templates.find((x) => x.slug === values.template_slug)
  const names = new Map((collections.data ?? []).map((c) => [c.id, c.name]))
  const skillNames = new Map((skills.data ?? []).map((s) => [s.slug, s.name]))
  return (
    <aside
      aria-label={t("Özet")}
      className="flex h-fit flex-col overflow-hidden rounded-xl border bg-card shadow-xs lg:sticky lg:top-20"
    >
      <div className="relative h-20">
        <AssistantArt seed={assistant?.id ?? (values.name || "new-assistant")} />
        <AssistantAvatar
          avatar={assistant?.avatar}
          seed={assistant?.slug ?? (values.name || "yeni")}
          name={values.name || t("Adsız asistan")}
          assistantId={assistant?.id}
          size="lg"
          className="absolute -bottom-6 left-5 rounded-full ring-4 ring-card"
        />
      </div>
      <div className="flex flex-col gap-4 p-5 pt-8 text-sm">
        <div>
          <p className="truncate text-base font-semibold">{values.name || t("Adsız asistan")}</p>
          <p className="text-label text-muted-foreground">
            {template ? t("{{name}} şablonundan", { name: template.name }) : t("Şablon seçilmedi")}
          </p>
        </div>
        <SummaryRow
          label={t("Bilgi tabanı")}
          value={t("{{count}} koleksiyon", { count: values.collection_ids.length })}
        >
          {values.collection_ids
            .map((id) => names.get(id))
            .filter(Boolean)
            .join(", ")}
        </SummaryRow>
        <SummaryRow label={t("Model")} value={modelLabel(values.model)} />
        <div className="flex flex-col gap-1.5">
          <span className="text-xs text-muted-foreground">{t("Yetenekler")}</span>
          <div className="flex flex-wrap gap-1">
            {values.tools.map((name) => {
              const label = TOOLS.find((x) => x.name === name)?.label
              return (
                <StatusBadge key={name} tone="neutral">
                  {label ? t(label) : name}
                </StatusBadge>
              )
            })}
            {values.skills.map((s) => (
              <span
                key={s}
                className="inline-flex h-5 items-center rounded-full border border-primary/30 bg-primary/10 px-2 text-xs text-primary"
              >
                {skillNames.get(s) ?? s}
              </span>
            ))}
            {values.mcp.map((m) => (
              <StatusBadge key={m} tone="success">
                {m}
              </StatusBadge>
            ))}
            {values.mcp.length > 0 && values.mcp_write && <StatusBadge tone="warning">{t("Onaylı yazma")}</StatusBadge>}
            {values.code_exec && <StatusBadge tone="neutral">{t("Kod çalıştırma")}</StatusBadge>}
            {values.code_exec && values.code_network && (
              <StatusBadge tone="neutral">{t("İnternete çıkabilir")}</StatusBadge>
            )}
            {values.browser && <StatusBadge tone="neutral">{t("Web tarayıcısı")}</StatusBadge>}
            {values.delegates.length > 0 && (
              <StatusBadge tone="neutral">{t("{{count}} alt asistan", { count: values.delegates.length })}</StatusBadge>
            )}
            {!values.tools.length &&
              !values.skills.length &&
              !values.mcp.length &&
              !values.code_exec &&
              !values.browser && <span className="text-xs text-muted-foreground">{t("Seçilmedi")}</span>}
          </div>
        </div>
      </div>
    </aside>
  )
}
