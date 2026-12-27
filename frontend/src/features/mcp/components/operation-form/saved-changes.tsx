/** Uç kaydedildikten sonra bilinmesi gerekenler: yeni ad, kurallara ne olduğu, kural uyarıları (G-K10, A-Y2). */
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { SidePanelDescription, SidePanelFooter, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { Button } from "@/components/ui/button"
import { EFFECTS, RULE_OUTCOMES } from "@/features/mcp/tool-rule-labels"
import type { ApiOperationRule, ApiOperationSaved } from "@/features/mcp/types"

export function SavedChanges({
  saved,
  added,
  openError,
  onDone,
}: {
  saved: ApiOperationSaved
  /** Yeni eklendi: `renamed_from` istenen ad, eski ad değil */
  added: boolean
  /** Uç kaydoldu ama asistanlara açılamadı */
  openError: unknown
  onDone: () => void
}) {
  const { t } = useTranslation()
  const { operation, renamed_from: old, rules, warnings } = saved
  return (
    <>
      <SidePanelHeader className="border-b pr-12">
        <SidePanelTitle>{added ? t("Uç eklendi") : t("Uç kaydedildi")}</SidePanelTitle>
        <SidePanelDescription className="font-mono break-all" translate="no">
          {operation.name}
        </SidePanelDescription>
      </SidePanelHeader>
      <div className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto overscroll-contain p-4 text-sm">
        {openError != null && (
          <div className="flex flex-col gap-1">
            <p className="font-medium">
              {t("Uç kaydedildi ama asistanlara açılamadı. “İşlemleri düzenle” ile yeniden dene.")}
            </p>
            <InlineError error={openError} />
          </div>
        )}
        {old && (
          <p className="break-words">
            {added
              ? t("{{old}} adı bu bağlantıda kullanılmış; uç {{name}} adını aldı.", { old, name: operation.name })
              : t(
                  "Uç yeni ad aldı: {{old}} yerine {{name}}. Asistan talimatında ya da skill metninde {{old}} geçiyorsa sen güncelle.",
                  { old, name: operation.name }
                )}
          </p>
        )}
        <RuleResults rules={rules} />
        {warnings.length > 0 && (
          <section className="flex flex-col gap-1.5">
            <h3 className="font-medium">{t("Kontrol edilecek kurallar")}</h3>
            <ul className="flex flex-col gap-1 rounded-lg border border-warning/30 bg-warning/10 p-3 text-label">
              {warnings.map((w) => (
                <li key={w} className="break-words">
                  {w}
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
      <SidePanelFooter className="border-t sm:flex-row sm:justify-end">
        <Button autoFocus onClick={onDone}>
          {t("Tamam")}
        </Button>
      </SidePanelFooter>
    </>
  )
}

function RuleResults({ rules }: { rules: ApiOperationRule[] }) {
  const { t } = useTranslation()
  if (rules.length === 0) return null
  return (
    <section className="flex flex-col gap-1.5">
      <h3 className="font-medium">{t("Bu uca bağlı kurallar")}</h3>
      <ul className="flex flex-col divide-y">
        {rules.map((r) => (
          <li key={r.id} className="py-2 text-label break-words">
            <span className="font-medium">{r.name}</span>{" "}
            <span className="text-muted-foreground">
              ({t(EFFECTS[r.effect].label)}): {t(RULE_OUTCOMES[r.outcome])}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
