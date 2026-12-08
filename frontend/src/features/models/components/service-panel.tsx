import { Link } from "@tanstack/react-router"
import { useId, useState } from "react"
import { Trans, useTranslation } from "react-i18next"

import { ApiExampleTabs } from "@/components/shared/api-example/api-example-tabs"
import { CopyButton } from "@/components/shared/copy-button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { StatusBadge } from "@/components/shared/status-badge"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { KEY_ENV } from "@/lib/api-examples/snippet"
import type { ApiService } from "@/lib/models/services"
import { ParamTable } from "./param-table"
import { SERVICE_ICONS, ServiceChips } from "./service-card"

/** Hizmet ayrıntısı sağdan panelde (S1, `?model=`): ad, ne işe yarar, sınırlar, parametreler, örnek, anahtar notu. */
export function ServicePanel({
  service,
  onClose,
  canSeeKeys,
}: {
  service: ApiService | undefined
  onClose: () => void
  canSeeKeys: boolean
}) {
  return (
    <SidePanel
      plain
      open={service !== undefined}
      onOpenChange={(o) => !o && onClose()}
      className="gap-0 overflow-y-auto overscroll-contain data-[side=right]:w-full data-[side=right]:sm:max-w-2xl"
    >
      {/* Hizmet değişince seçili model ve gelişmiş anahtarı sıfırlanır */}
      {service && <ServiceDetail key={service.id} service={service} canSeeKeys={canSeeKeys} />}
    </SidePanel>
  )
}

function ServiceDetail({ service, canSeeKeys }: { service: ApiService; canSeeKeys: boolean }) {
  const { t } = useTranslation()
  const [index, setIndex] = useState(0)
  const [advanced, setAdvanced] = useState(false)
  const selectId = useId()
  const model = service.models[index] ?? service.models[0]
  const Icon = SERVICE_ICONS[service.id]
  if (!model) return null
  return (
    <>
      <SidePanelHeader className="gap-2 border-b pr-12">
        <div className="flex flex-wrap items-center gap-2">
          <Icon aria-hidden className="size-5 text-primary" />
          <SidePanelTitle>{service.title}</SidePanelTitle>
          <StatusBadge tone="neutral">{service.badge}</StatusBadge>
        </div>
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <span className="min-w-0 font-mono text-label break-all" translate="no">
            {model.name}
          </span>
          <CopyButton value={model.name} label={t("Adı kopyala")} />
        </div>
        <ServiceChips chips={model.chips} />
        <SidePanelDescription>{service.detail}</SidePanelDescription>
      </SidePanelHeader>
      <div className="flex flex-col gap-6 p-4">
        {service.models.length > 1 && (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={selectId}>{t("Model")}</Label>
            <NativeSelect
              id={selectId}
              value={String(index)}
              onChange={(e) => setIndex(Number(e.target.value))}
              translate="no"
            >
              {service.models.map((m, i) => (
                <NativeSelectOption key={m.name} value={String(i)}>
                  {m.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </div>
        )}
        {model.limits.length > 0 && (
          <section className="flex flex-col gap-2" aria-labelledby={`${selectId}-limits`}>
            <h3 id={`${selectId}-limits`} className="text-sm font-semibold">
              {t("Sınırlar")}
            </h3>
            <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1.5 text-label">
              {model.limits.map((row) => (
                <div key={row.key} className="contents">
                  <dt className="text-muted-foreground">{row.label}</dt>
                  <dd className="text-right font-medium tabular-nums">{row.value}</dd>
                </div>
              ))}
            </dl>
            {service.note && <p className="text-xs text-muted-foreground">{service.note}</p>}
          </section>
        )}
        {service.reranker && (
          <section className="flex flex-col gap-2" aria-labelledby={`${selectId}-rerank`}>
            <h3 id={`${selectId}-rerank`} className="text-sm font-semibold">
              {t("Sıralama")}
            </h3>
            <p className="text-label">
              <Trans
                i18nKey="Sonuçlar yeniden sıralama modeliyle (<name>{{name}}</name>) sıralanır; aramada kullanılır, doğrudan çağrılmaz."
                values={{ name: service.reranker }}
                components={{ name: <span className="font-mono" translate="no" /> }}
              />
            </p>
          </section>
        )}
        {model.params.length > 0 && (
          <section className="flex flex-col gap-2" aria-labelledby={`${selectId}-params`}>
            <h3 id={`${selectId}-params`} className="text-sm font-semibold">
              {t("Parametreler")}
            </h3>
            <ParamTable rows={model.params} />
          </section>
        )}
        <section className="flex min-w-0 flex-col gap-2" aria-labelledby={`${selectId}-example`}>
          <h3 id={`${selectId}-example`} className="text-sm font-semibold">
            {t("Örnek")}
          </h3>
          <ApiExampleTabs
            examples={model.example(advanced)}
            advanced={service.advanced ? { checked: advanced, onChange: setAdvanced } : undefined}
          />
        </section>
        <p className="text-xs text-muted-foreground">
          <Trans
            i18nKey="Anahtarını <code>{{env}}</code> ortam değişkenine koy."
            values={{ env: KEY_ENV }}
            components={{ code: <span className="font-mono" /> }}
          />{" "}
          {canSeeKeys && (
            <Link to="/api-keys" className="text-primary underline-offset-2 hover:underline">
              {t("API anahtarları")}
            </Link>
          )}
        </p>
      </div>
    </>
  )
}
