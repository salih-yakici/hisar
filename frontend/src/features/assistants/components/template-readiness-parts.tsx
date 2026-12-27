/**
 * Şablonla kurulum hazırlığı: şablonun ihtiyaçları ve kurumda hazır olup olmadığı (belgeler, bağlı sistemler, internet
 * erişimi, kod çalıştırma). "Kullan" penceresinde ve "Özelleştir" sihirbazının başında aynı liste.
 */
import { Link } from "@tanstack/react-router"
import { CircleAlertIcon, CircleCheckIcon, InfoIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Switch } from "@/components/ui/switch"
import type { McpCard, McpConnection } from "@/lib/mcp-connections/types"
import { useCatalog, useMcpCards, useMcpConnections } from "@/features/assistants/hooks/use-assistants"
import type { Assistant, Template } from "@/features/assistants/types"

export type ReadinessStatus = "ok" | "todo" | "info"

/** Kurumun kurulum durumu (rotadan: özellikler birbirini içe aktarmaz) */
export interface ReadinessEnv {
  browser: boolean
  networkClosed: boolean
  code: boolean
}

export interface Readiness {
  id: string
  status: ReadinessStatus
  title: string
  detail?: string
  link?: { to: "/tools" | "/guardrails"; hash?: string; label: string }
  /** Bağlı ve onaylı bağlantı: asistana eklenip eklenmeyeceği seçilir */
  connection?: string
  /** Eklenirse asistanda yazma izni açık gelir (her yazma yine onaylı) */
  opensWrites?: boolean
}

/** Şablon kurulurken bağlantının yazma izni açılır mı: şablon yazıyor ya da bağlantıda açık yazma aracı var. */
export const opensWrites = (template: Template, c: McpConnection) =>
  !!template.definition.mcp_write || (c.write_tools?.length ?? 0) > 0

/** Saf: şablon + kurumun durumu → hazırlık satırları ve asistana eklenebilecek bağlantılar. */
export function templateReadiness(
  template: Template,
  cards: McpCard[],
  connections: McpConnection[],
  env: ReadinessEnv,
  t: (key: string, options?: Record<string, unknown>) => string
): { items: Readiness[]; usable: McpConnection[] } {
  const d = template.definition
  const items: Readiness[] = []
  if (template.document_types.length > 0)
    items.push({
      id: "documents",
      status: "info",
      title: t("Belgeler: {{types}}", { types: template.document_types.join(", ") }),
      detail: t("Bu belgelerin olduğu koleksiyonları seç; sonra da ekleyebilirsin."),
    })
  const skills = new Set(d.skills ?? [])
  const usable: McpConnection[] = []
  // Aynı satıcının kartları birbirinin seçeneği (ör. Jira Data Center ya da Atlassian Cloud): biri bağlıysa yeter;
  // farklı satıcılar ayrı satır
  const suggested = cards.filter((c) => c.skills?.some((s) => skills.has(s)))
  const vendors = [...new Set(suggested.map((c) => c.vendor || c.slug))]
  for (const vendor of vendors) {
    const group = suggested.filter((c) => (c.vendor || c.slug) === vendor)
    const own = connections.filter((c) => group.some((card) => card.slug === c.catalog_slug))
    const approved = own.filter((c) => c.status === "approved")
    usable.push(...approved)
    approved.forEach((c) =>
      items.push({
        id: `mcp-${c.slug}`,
        status: "ok",
        title: t("{{name}} bağlı", { name: c.name }),
        connection: c.slug,
        opensWrites: opensWrites(template, c),
      })
    )
    const waiting = own.filter((c) => c.status === "pending")
    if (approved.length === 0 && waiting.length > 0)
      items.push({
        id: `mcp-${vendor}`,
        status: "todo",
        title: t("{{name}} başvurusu onay bekliyor", { name: waiting.map((c) => c.name).join(", ") }),
      })
    else if (approved.length === 0)
      items.push({
        id: `mcp-${vendor}`,
        status: "todo",
        title: t("{{name}} bağlı değil", { name: group.map((c) => c.name).join(t(" ya da ")) }),
        detail: t("Bağlanmadan da kurulur; bu sistemle ilgili işler bağlanınca çalışır."),
        link: { to: "/tools", label: t("Bağla") },
      })
  }
  if (d.browser)
    items.push(
      !env.browser
        ? { id: "browser", status: "info", title: t("Web tarayıcısı bu kurulumda kapalı") }
        : env.networkClosed
          ? {
              id: "browser",
              status: "todo",
              title: t("İnternet erişimi listesi boş"),
              detail: t("Asistan bültenleri ve siteleri okuyamaz."),
              link: { to: "/guardrails", hash: "internet-access", label: t("Alan adı ekle") },
            }
          : { id: "browser", status: "ok", title: t("Web tarayıcısı hazır") }
    )
  if (d.code_exec)
    items.push(
      env.code
        ? { id: "code", status: "ok", title: t("Kod çalıştırma hazır") }
        : { id: "code", status: "info", title: t("Kod çalıştırma bu kurulumda kapalı") }
    )
  return { items, usable }
}

/** Kurumun bağlantılarını okuyup hazırlığı hesaplar (kullan penceresi, sihirbaz, asistan sayfası). */
export function useTemplateReadiness(template: Template | undefined, env: ReadinessEnv) {
  const { t } = useTranslation()
  const cards = useMcpCards()
  const connections = useMcpConnections()
  if (!template) return { items: [], usable: [], loading: false }
  return {
    ...templateReadiness(template, cards.data ?? [], connections.data ?? [], env, t),
    loading: cards.isPending || connections.isPending,
  }
}

/** Hazırlık listesi; bağlı bağlantılarda "Asistana ekle" seçimi çağıranın (verilmezse gösterilmez). */
export function ReadinessList({
  items,
  chosen,
  onChoose,
  title,
}: {
  items: Readiness[]
  chosen?: string[]
  onChoose?: (slugs: string[]) => void
  title?: string
}) {
  const { t } = useTranslation()
  if (items.length === 0) return null
  return (
    <section aria-label={t("Hazırlık")} className="flex flex-col gap-2 rounded-lg border bg-muted/30 p-3">
      <h3 className="text-label font-medium">{title ?? t("Bu şablonun ihtiyaçları")}</h3>
      <ul className="flex flex-col gap-2">
        {items.map((item) => {
          const { connection } = item
          return (
            <li key={item.id} className="flex items-start gap-2 text-label">
              <StatusIcon status={item.status} />
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="break-words">{item.title}</span>
                {item.detail && <span className="text-xs text-muted-foreground">{item.detail}</span>}
                {item.opensWrites && connection && onChoose && chosen?.includes(connection) && (
                  <span className="text-xs text-warning">{t("Yazma onaylı açılır")}</span>
                )}
              </span>
              {item.link && (
                <Link
                  to={item.link.to}
                  hash={item.link.hash}
                  target="_blank"
                  className="shrink-0 text-xs text-primary underline-offset-2 hover:underline"
                >
                  {item.link.label}
                </Link>
              )}
              {connection && chosen && onChoose && (
                <label className="flex shrink-0 items-center gap-1.5 text-xs text-muted-foreground">
                  <Switch
                    checked={chosen.includes(connection)}
                    onCheckedChange={(on) =>
                      onChoose(on ? [...chosen, connection] : chosen.filter((s) => s !== connection))
                    }
                    aria-label={t("{{title}}: asistana ekle", { title: item.title })}
                  />
                  {t("Asistana ekle")}
                </label>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

function StatusIcon({ status }: { status: ReadinessStatus }) {
  const { t } = useTranslation()
  if (status === "ok")
    return <CircleCheckIcon aria-label={t("Hazır")} className="mt-0.5 size-4 shrink-0 text-success" />
  if (status === "todo")
    return <CircleAlertIcon aria-label={t("Yapılacak")} className="mt-0.5 size-4 shrink-0 text-warning" />
  return <InfoIcon aria-label={t("Bilgi")} className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
}

/** Şablon ayrıntı panelinde (katalog ve Yeni asistan): ihtiyaçlar kurumda hazır mı, eksik mi. */
export function PanelReadiness({ template, env }: { template: Template; env: ReadinessEnv }) {
  const { t } = useTranslation()
  const readiness = useTemplateReadiness(template, env)
  return <ReadinessList items={readiness.items} title={t("Kurumunda hazırlık")} />
}

/** "Özelleştir" sihirbazının başında: şablonun ihtiyaçları (bağlantı seçimi sihirbazın Yetenekler adımında). */
export function TemplateReadinessPanel({ slug, env }: { slug: string; env: ReadinessEnv }) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const readiness = useTemplateReadiness(
    catalog.data?.find((x) => x.slug === slug),
    env
  )
  return <ReadinessList items={readiness.items} title={t("Başlamadan önce: bu şablonun ihtiyaçları")} />
}

/** Asistan sayfasında, şablondan kurulup henüz yayınlanmamışsa: kalan işler ve sonraki adım. */
export function SetupStrip({ assistant, env }: { assistant: Assistant; env: ReadinessEnv }) {
  const { t } = useTranslation()
  const catalog = useCatalog()
  const template = catalog.data?.find((x) => x.slug === assistant.template_slug)
  const readiness = useTemplateReadiness(template, env)
  if (!template || assistant.published_version != null) return null
  const todo = readiness.items.filter((i) => i.status === "todo")
  return (
    <ReadinessList
      title={
        todo.length
          ? t("Hazırlık: yayınlamadan önce {{count}} iş kaldı", { count: todo.length })
          : t("Hazırlık tamam: dene, sonra yayınla; yayınlanınca Playground'da ve Sohbet'te görünür")
      }
      items={todo.length ? todo : readiness.items}
    />
  )
}
