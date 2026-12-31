/** Sihirbaz adımı: dene ve yayınla (önizleme, sesli deneme, API, gömme, sürümler) ve özet. */
import type { ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { FlaskConicalIcon, MessageSquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { AssistantArt } from "@/components/shared/assistant-art"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { EmbedPreview } from "../embed-preview"
import { CodeBlock } from "@/components/shared/code-block"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useModelLabel } from "@/lib/models/hooks"
import { KEY_ENV, KEY_PLACEHOLDER } from "@/lib/api-examples/snippet"
import { PUBLIC_API_URL } from "@/lib/config"
import { writableSystems } from "../../write-connections"
import { useAssistants, useMcpConnections, useSkills } from "../../hooks/use-assistants"
import { useCollectionChoices } from "@/lib/collections/hooks"
import type { WizardValues } from "../../schemas"
import { DOCUMENT_TOOLS, TOOLS } from "@/lib/builtin-tools"
import type { Assistant, Template } from "../../types"
import { EmbedPanel } from "../embed-panel"
import { VersionsPanel } from "@/features/assistants/components/lifecycle/versions-panel"
import { VoiceTryPanel } from "../voice-try-panel"
import { SummaryRow, StepHead } from "@/features/assistants/components/wizard/wizard-parts"

export function StepTry({
  assistant,
  dirty,
  canManage,
  canPublish = canManage,
}: {
  assistant?: Assistant
  dirty: boolean
  canManage: boolean
  /** Sürümler sekmesi ve "Bu sürüme dön" yayın işlemidir: `düzenler` ya da `studio.assistants.publish` (YT3 K8) */
  canPublish?: boolean
}) {
  const { t } = useTranslation()
  if (!assistant) {
    return (
      <>
        <StepHead
          title={t("Dene ve yayınla")}
          body={t("Asistanı taslak olarak oluştur; sonra burada önizler ve yayınlarsın.")}
        />
        <p className="rounded-lg border border-dashed bg-card p-5 text-sm text-muted-foreground">
          {t(
            "Oluşturduktan sonra bu adımda pencere önizlemesi, yayın, sürümler, API ile kullanım ve sitene gömme seçenekleri açılır. Yayınlanana kadar Sohbet'te ve API'de görünmez."
          )}
        </p>
      </>
    )
  }
  const manage = canManage
  const versions = canPublish
  // Ses kanalı kayıtlı tanımda açıksa (SES S6); görüşme yayındaki sürümle
  const voice = !!assistant.definition.voice
  return (
    <>
      <StepHead
        title={t("Dene ve yayınla")}
        body={
          dirty
            ? t("Kaydedilmemiş değişiklik var: önizleme kayıtlı taslakla, API yayındaki sürümle çalışır.")
            : t("Taslağı önizle, yayınla; API ve gömülü pencere yayındaki sürümü kullanır.")
        }
      />
      <Tabs defaultValue={manage ? "onizleme" : "api"} className="gap-4">
        <TabsList className="max-w-full justify-start overflow-x-auto">
          {manage && <TabsTrigger value="onizleme">{t("Önizleme")}</TabsTrigger>}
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
export ${KEY_ENV}="${KEY_PLACEHOLDER}"

curl ${PUBLIC_API_URL}/chat/completions \\
  -H "Authorization: Bearer $${KEY_ENV}" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "messages": [{"role": "user", "content": "Merhaba"}]}'`}
            />
            <CodeBlock
              label={t("Çalıştırma API'si: onay ve dosya")}
              code={`# ${t("Bitene ya da onay gerekene kadar bekler (stream: true → olaylar, background: true → 202)")}
curl ${PUBLIC_API_URL}/runs \\
  -H "Authorization: Bearer $${KEY_ENV}" \\
  -H "Content-Type: application/json" \\
  -d '{"model": "${assistant.model_name}", "input": "Merhaba"}'
# → {"id": "…", "status": "completed" | "requires_action", "output": {"text", "files"}, "required_action": …}

# ${t("Onay gerekiyorsa (API'de yazma: Onaylı): aynı anahtarla karar ver, çalıştırma kaldığı yerden sürer")}
curl ${PUBLIC_API_URL}/runs/<run_id>/actions/<action_id> \\
  -H "Authorization: Bearer $${KEY_ENV}" -H "Content-Type: application/json" \\
  -d '{"decision": "approve"}'

# ${t("Üretilen dosya (kod çalıştırma): output.files[].id")}
curl -OJ ${PUBLIC_API_URL}/runs/<run_id>/files/<file_id> -H "Authorization: Bearer $${KEY_ENV}"`}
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
  const connections = useMcpConnections()
  const assistants = useAssistants()
  const { t } = useTranslation()
  const template = templates.find((x) => x.slug === values.template_slug)
  const names = new Map((collections.data ?? []).map((c) => [c.id, c.name]))
  const skillNames = new Map((skills.data ?? []).map((s) => [s.slug, s.name]))
  const writable = writableSystems(values)
  // Yazan işlemi olan sistemde izin de yazılır; listede olmayan (kaldırılmış) bağlantı kimliğiyle
  const systems = values.mcp.map((slug) => {
    const c = connections.data?.find((x) => x.slug === slug)
    const writes = (c?.write_tools?.length ?? 0) > 0
    const access = writable.includes(slug) ? t("Okur, onayla yazar") : t("Yalnızca okur")
    return { slug, name: c?.name ?? slug, access: writes ? access : null }
  })
  const assistantNames = new Map((assistants.data ?? []).map((a) => [a.slug, a.name]))
  const docTools = DOCUMENT_TOOLS.filter((x) => values.tools.includes(x.name))
  // Araçlar satırı: belge araçları dışındaki yerleşik araçlar, kod çalıştırma ve tarayıcı (Yetenekler › Araçlar sırası)
  const toolLabels = [
    ...TOOLS.filter((x) => values.tools.includes(x.name) && !docTools.some((d) => d.name === x.name)).map((x) =>
      t(x.label)
    ),
    ...values.tools.filter((name) => !TOOLS.some((x) => x.name === name)),
    ...(values.code_exec ? [t("Kod çalıştırma")] : []),
    ...(values.code_exec && values.code_network ? [t("İnternete çıkabilir")] : []),
    ...(values.browser ? [t("Web tarayıcısı")] : []),
  ]
  return (
    <aside
      aria-label={t("Özet")}
      className={cn(
        "flex h-fit flex-col overflow-hidden rounded-xl border bg-card shadow-xs lg:sticky",
        assistant ? "lg:top-44" : "lg:top-20" // düzenlemede yapışık şeridin altında
      )}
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
        {docTools.length > 0 && (
          <ChipRow label={t("Belgeleri kullanma")}>
            {docTools.map((x) => (
              <StatusBadge key={x.name} tone="neutral">
                {t(x.label)}
              </StatusBadge>
            ))}
          </ChipRow>
        )}
        <SummaryRow label={t("Model")} value={modelLabel(values.model)} />
        {/* Araçlar her zaman (ARC); öteki yetenekler yalnızca doluysa (ATA Kabul 4) */}
        <ChosenTools
          systems={systems}
          builtins={toolLabels}
          empty={docTools.length ? t("Seçilmedi") : t("Asistan yalnızca konuşur; araç kullanmaz.")}
        />
        {values.skills.length > 0 && (
          <ChipRow label={t("Skill'ler")}>
            {values.skills.map((s) => (
              <span
                key={s}
                className="inline-flex h-5 items-center rounded-full border border-primary/30 bg-primary/10 px-2 text-xs text-primary"
              >
                {skillNames.get(s) ?? s}
              </span>
            ))}
          </ChipRow>
        )}
        {(values.delegates.length > 0 || values.subtasks) && (
          <ChipRow label={t("Alt asistanlar")}>
            {values.delegates.map((d) => (
              <StatusBadge key={d.assistant} tone="neutral">
                {assistantNames.get(d.assistant) ?? d.assistant}
              </StatusBadge>
            ))}
            {values.subtasks && <StatusBadge tone="neutral">{t("İşi alt görevlere böler")}</StatusBadge>}
          </ChipRow>
        )}
      </div>
    </aside>
  )
}
/** Özette seçilen araçlar (ARC): bağlı sistemler yazma izniyle, sonra yerleşik araçlar. */
function ChosenTools({
  systems,
  builtins,
  empty,
}: {
  systems: readonly { slug: string; name: string; access: string | null }[]
  builtins: readonly string[]
  empty: string
}) {
  const { t } = useTranslation()
  const count = systems.length + builtins.length
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-xs text-muted-foreground">{t("Seçilen araçlar ({{n}})", { n: count })}</span>
      {count === 0 && <span className="text-label text-muted-foreground">{empty}</span>}
      {count > 0 && (
        <ul className="flex flex-col gap-1.5">
          {systems.map((s) => (
            <li key={s.slug} className="flex flex-col">
              <span className="font-medium break-words">{s.name}</span>
              {s.access && <span className="text-label text-muted-foreground">{s.access}</span>}
            </li>
          ))}
          {builtins.map((name) => (
            <li key={name} className="font-medium">
              {name}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
/** Özette etiketli rozet satırı (Yetenekler satırları, ATA). */
function ChipRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="flex flex-wrap gap-1">{children}</div>
    </div>
  )
}
