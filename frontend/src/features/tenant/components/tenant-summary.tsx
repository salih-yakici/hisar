import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { tenantStatusValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { customerLimits } from "@/lib/limits/labels"
import type { TenantMe } from "../types"
import type { StatusTone } from "@/components/shared/status-badge"

const STATUS = enumMap(tenantStatusValues)<{ label: string; tone: StatusTone }>({
  active: { label: k("Etkin"), tone: "success" },
  provisioning: { label: k("Kuruluyor"), tone: "warning" },
  pending_approval: { label: k("Onay bekliyor"), tone: "warning" },
  suspended: { label: k("Askıda"), tone: "danger" },
  rejected: { label: k("Reddedildi"), tone: "danger" },
})

/** Kurum kartı + kısıtlar tablosu. Sunum bileşeni: veri prop olarak gelir. */
export function TenantSummary({ tenant }: { tenant: TenantMe }) {
  const status = STATUS[tenant.status]
  const { t } = useTranslation()
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_1.4fr]">
      <section aria-labelledby="org-title" className="flex flex-col gap-3 rounded-lg border bg-card p-5">
        <h2 id="org-title" className="text-card-title font-medium">
          {t("Kurum")}
        </h2>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
          <dt className="text-muted-foreground">{t("Ad")}</dt>
          <dd className="min-w-0 truncate">{tenant.name}</dd>
          <dt className="text-muted-foreground">{t("Kısa ad")}</dt>
          <dd className="font-mono text-label" translate="no">
            {tenant.slug}
          </dd>
          <dt className="text-muted-foreground">{t("Durum")}</dt>
          <dd>
            <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
          </dd>
        </dl>
      </section>

      <section aria-labelledby="limit-title" className="flex flex-col gap-3 rounded-lg border bg-card p-5">
        <h2 id="limit-title" className="text-card-title font-medium">
          {t("Kısıtlar")}
        </h2>
        <p className="text-xs text-muted-foreground">
          {t("Pilot dönemde platform kapasitesine göre belirlenir; artırmak için destekle iletişime geç.")}
        </p>
        <table className="w-full text-label">
          <tbody>
            {customerLimits(tenant.limits).map((l) => (
              <tr key={l.key} className="border-b last:border-0">
                <th scope="row" className="py-2 pr-4 text-left font-normal text-muted-foreground">
                  {t(l.label)}
                </th>
                <td className="py-2 text-right tabular-nums">{l.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}
