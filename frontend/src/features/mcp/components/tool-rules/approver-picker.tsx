/** "İkinci kişi onaylar" (KK-B): onaylayabilecek yöneticiler. Hiçbiri seçilmezse isteyenden başka herhangi bir
 * owner / admin onaylar. Liste yüklenemezse hata gösterilir ve kural kaydedilemez (RuleEditor; DZ3 B6): boş görünen
 * liste "herkes onaylar"a sessizce düşmesin. */
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"

import { useRuleApprovers } from "../../hooks/use-mcp"

export function ApproverPicker({ value, onChange }: { value: string[]; onChange: (next: string[]) => void }) {
  const { t } = useTranslation()
  const admins = useRuleApprovers(true)
  const toggle = (id: string, on: boolean) => onChange(on ? [...value, id] : value.filter((x) => x !== id))
  return (
    <div
      className="flex flex-col gap-1.5 rounded-lg border bg-muted/20 p-3"
      role="group"
      aria-label={t("Onaylayıcılar")}
    >
      <span className="text-sm font-medium">{t("Kim onaylar?")}</span>
      <span className="text-[13px] text-muted-foreground">
        {admins.isError
          ? t("Yöneticiler yüklenemedi; liste gelmeden kural kaydedilemez.")
          : t("Seçmezsen işlemi isteyenden başka herhangi bir yönetici onaylar.")}
      </span>
      {admins.isPending ? (
        <span className="text-[13px] text-muted-foreground">{t("Yöneticiler yükleniyor…")}</span>
      ) : admins.isError ? (
        <ErrorState error={admins.error} onRetry={() => void admins.refetch()} />
      ) : (
        <div className="flex flex-wrap gap-x-4 gap-y-2">
          {(admins.data ?? []).map((a) => (
            <label key={a.id} className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-[var(--primary)]"
                checked={value.includes(a.id)}
                onChange={(e) => toggle(a.id, e.target.checked)}
              />
              {a.email}
            </label>
          ))}
        </div>
      )}
    </div>
  )
}
