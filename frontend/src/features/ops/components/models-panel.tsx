/** Model kataloğu (ADR-026 eki, MY): açık, beklemede ve emekli modeller; salt okunur. Durum `infra/models.toml`'da
 * değişir (kısa plan + kapı, docs/15 › Yaşam döngüsü); konsol yalnızca gösterir. Rol adı (strong, medium…) ekranda
 * görünmez, yalnızca modelin adı (MAY). Üstte koruma modeli kartı (KS). */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { enumMap } from "@/lib/enum-map"
import { formatCalendarDate, formatNumber, formatPercent } from "@/lib/format"
import { k } from "@/lib/i18n"
import { type components, modelStateValues } from "@/lib/ops-api-types.gen"
import { useOpsModels } from "../hooks"
import { KIND } from "../kinds"
import { GuardModelCard } from "./guard-model-card"

type OpsModel = components["schemas"]["OpsModelOut"]

/** Model durumu: rozet metni ve tonu (renk tek başına anlam taşımaz; metin her zaman yazılı). */
const MODEL_STATE = enumMap(modelStateValues)<{ label: string; tone: StatusTone }>({
  active: { label: k("Etkin"), tone: "success" },
  standby: { label: k("Beklemede"), tone: "warning" },
  retired: { label: k("Emekli"), tone: "neutral" },
})

const dash = "—"

/** Modeller: koruma modeli kartı (KS) ve model kataloğu; ikisi ayrı yüklenir. */
export function ModelsPanel() {
  return (
    <div className="flex flex-col gap-6">
      <GuardModelCard />
      <ModelCatalog />
    </div>
  )
}

function ModelCatalog() {
  const { t } = useTranslation()
  const models = useOpsModels()

  if (models.isPending) return <LoadingSkeleton rows={5} />
  if (models.isError) return <ErrorState error={models.error} onRetry={() => models.refetch()} />
  if (models.data.models.length === 0)
    return (
      <EmptyState
        description={t(
          "Katalogda model yok. Modeller infra/models.toml'dan gelir; eklemek için docs/15 › Yaşam döngüsü › Ekle akışını izle."
        )}
      />
    )

  const { backend, share_total: shareTotal, models: rows } = models.data
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        {t("Etkin modellerin GPU payı: {{share}} · Arka uç: {{backend}}", {
          share: formatPercent(shareTotal),
          backend,
        })}
      </p>
      <div className="hidden rounded-lg border bg-card md:block">
        <Table aria-label={t("Modeller")}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("Model")}</TableHead>
              <TableHead>{t("Durum")}</TableHead>
              <TableHead>{t("Tür")}</TableHead>
              <TableHead>{t("Takma adlar")}</TableHead>
              <TableHead className="text-right">{t("GPU payı")}</TableHead>
              <TableHead className="text-right">{t("Bağlam (token)")}</TableHead>
              <TableHead>{t("Emeklilik")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((m) => (
              <ModelRow key={m.key} model={m} />
            ))}
          </TableBody>
        </Table>
      </div>
      <ul className="flex flex-col gap-3 md:hidden" aria-label={t("Modeller")}>
        {rows.map((m) => (
          <ModelCard key={m.key} model={m} />
        ))}
      </ul>
    </div>
  )
}

const listOrDash = (names: string[]) => (names.length > 0 ? names.join(", ") : dash)
const shareOrDash = (share: number | null) => (share == null ? dash : formatPercent(share))

/** Model adı ve kullanım (uzun ad kesilir, tamamı `title`'da). */
function ModelName({ model: m }: { model: OpsModel }) {
  const { t } = useTranslation()
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <span className="truncate font-mono font-medium" translate="no" title={m.model}>
        {m.model}
      </span>
      <span className="text-xs text-muted-foreground">
        {m.customer ? t("Müşteriye açık ad") : t("Yalnızca iç kullanım")}
      </span>
    </div>
  )
}

/** Emekli modelde tarih ve yerine geçen ad; ötekilerde "—". */
function Retirement({ model: m }: { model: OpsModel }) {
  const { t } = useTranslation()
  if (m.state !== "retired") return <>{dash}</>
  return (
    <div className="flex flex-col gap-0.5">
      <span>{formatCalendarDate(m.retired_on)}</span>
      {m.replacement && (
        <span className="text-xs text-muted-foreground">{t("Yerine: {{name}}", { name: m.replacement })}</span>
      )}
    </div>
  )
}

/** Dar ekranda tablo yerine kart (yatay kaydırma yok). */
function ModelCard({ model: m }: { model: OpsModel }) {
  const { t } = useTranslation()
  const state = MODEL_STATE[m.state]
  const facts: [string, ReactNode][] = [
    [k("Tür"), t(KIND[m.kind])],
    [k("Takma adlar"), listOrDash(m.aliases)],
    [k("GPU payı"), shareOrDash(m.gpu_share)],
    [k("Bağlam (token)"), formatNumber(m.context)],
    [k("Emeklilik"), <Retirement model={m} />],
  ]
  return (
    <li className="flex flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <ModelName model={m} />
        <StatusBadge tone={state.tone}>{t(state.label)}</StatusBadge>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        {facts.map(([label, value]) => (
          <div key={label} className="flex min-w-0 flex-col gap-0.5">
            <dt className="text-xs text-muted-foreground">{t(label)}</dt>
            <dd className="break-words tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </li>
  )
}

function ModelRow({ model: m }: { model: OpsModel }) {
  const { t } = useTranslation()
  const state = MODEL_STATE[m.state]
  return (
    <TableRow>
      <TableCell className="max-w-72">
        <ModelName model={m} />
      </TableCell>
      <TableCell>
        <StatusBadge tone={state.tone}>{t(state.label)}</StatusBadge>
      </TableCell>
      <TableCell>{t(KIND[m.kind])}</TableCell>
      <TableCell className="font-mono text-xs" translate="no">
        {listOrDash(m.aliases)}
      </TableCell>
      <TableCell className="text-right tabular-nums">{shareOrDash(m.gpu_share)}</TableCell>
      <TableCell className="text-right tabular-nums">{formatNumber(m.context)}</TableCell>
      <TableCell className="text-sm">
        <Retirement model={m} />
      </TableCell>
    </TableRow>
  )
}
