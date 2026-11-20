import { useId, useState } from "react"
import { PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errorMessage } from "@/lib/errors"
import { useGroupSso, useSetGroupSso } from "../hooks/use-access"
import { canMapGroupSso } from "../rules"
import { cleanRules, rulesKey, ruleProblem, SSO_TEXT_MAX } from "../sso-rules"
import type { GroupSso, SsoRule, TenantGroup } from "../types"

/**
 * SSO kuralı (YT2 K7, YT3 K5): kurallardan birine uyan kişi SSO girişinde gruba girer, hiçbirine uymayan çıkar
 * (Keycloak'ın IdP eşleyicisi; kural başına bir eşleyici). Kuraldaki koşullar VE: öznitelik (department, title,
 * onaylı grup talebi …) + değer (tam eşleşme, `*` joker). Sınırlar sunucudan (`max_values` kural, `max_conditions`
 * koşul). Kurumun canlı SSO'su yoksa açıklamalı devre dışı.
 */
export function GroupSsoSection({
  group,
  actorPerms,
  missing,
}: {
  group: TenantGroup
  actorPerms: readonly string[]
  missing: string[]
}) {
  const sso = useGroupSso(group.name, true)
  if (sso.isPending) return <LoadingSkeleton rows={2} />
  if (sso.isError) return <ErrorState error={sso.error} onRetry={() => sso.refetch()} />
  return (
    <GroupSsoForm
      key={rulesKey(sso.data.rules)}
      group={group}
      sso={sso.data}
      actorPerms={actorPerms}
      missing={missing}
    />
  )
}

function GroupSsoForm({
  group,
  sso,
  actorPerms,
  missing,
}: {
  group: TenantGroup
  sso: GroupSso
  actorPerms: readonly string[]
  missing: string[]
}) {
  const { t } = useTranslation()
  const id = useId()
  const save = useSetGroupSso()
  const [rules, setRules] = useState<SsoRule[]>(sso.rules)
  const block = !sso.available
    ? t("Kurumun etkin SSO bağlantısı yok. Kurumsal giriş onaylanınca sağlayıcının gruplarını buradan eşlersin.")
    : !canMapGroupSso(actorPerms)
      ? t("SSO eşlemesini değiştirmek için SSO grup eşlemesi ve grup yönetme yetkin olmalı.")
      : missing.length
        ? t("Bu grubun rollerinde senin taşımadığın izinler var; SSO eşlemesini değiştiremezsin.")
        : sso.max_conditions === 0
          ? t("Kurumun sınırı SSO kuralına izin vermiyor (koşul sınırı 0).")
          : null
  const cleaned = cleanRules(rules)
  const problem = ruleProblem(rules, sso.max_values, sso.max_conditions)
  const dirty = rulesKey(cleaned) !== rulesKey(sso.rules)
  const newCondition = () => ({ claim: sso.claim ?? "", value: "" })
  const change = (ri: number, ci: number, patch: Partial<{ claim: string; value: string }>) =>
    setRules((rs) =>
      rs.map((r, i) => (i !== ri ? r : { conditions: r.conditions.map((c, j) => (j === ci ? { ...c, ...patch } : c)) }))
    )
  const removeCondition = (ri: number, ci: number) =>
    setRules((rs) =>
      rs
        .map((r, i) => (i !== ri ? r : { conditions: r.conditions.filter((_, j) => j !== ci) }))
        .filter((r) => r.conditions.length > 0)
    )

  const onSave = () =>
    save.mutate(
      { name: group.name, rules: cleaned },
      { onSuccess: () => toast.success(t("SSO kuralları kaydedildi. Kişinin bir sonraki SSO girişinde uygulanır.")) }
    )

  return (
    <section aria-labelledby={`${id}-h`} className="flex flex-col gap-3">
      <h3 id={`${id}-h`} className="text-sm font-semibold">
        {t("SSO kuralı")}
      </h3>
      <p className="text-xs text-muted-foreground">
        {block ??
          t(
            "Kurallardan birine uyan kişi SSO girişinde gruba girer, hiçbirine uymayan çıkar. Bir kuraldaki koşulların hepsi uymalı (VE). Değerde * joker kullanabilirsin (Finans*)."
          )}
      </p>
      {sso.claim && !block && (
        <p className="text-xs text-muted-foreground">
          {t("Onaylı grup talebi: {{claim}}. Departman, unvan gibi başka öznitelikleri de yazabilirsin.", {
            claim: sso.claim,
          })}
        </p>
      )}
      {rules.length === 0 && (
        <p className="rounded-lg border border-dashed p-3 text-sm text-muted-foreground">
          {block ? t("Bu grubun SSO kuralı yok.") : t("Kural yok: grubun üyelerini yalnızca elle eklersin.")}
        </p>
      )}
      <ol className="flex flex-col gap-3">
        {rules.map((rule, ri) => (
          <li key={ri} className="flex flex-col gap-2 rounded-lg border p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-muted-foreground">
                {ri > 0 ? t("VEYA kural {{n}}", { n: ri + 1 }) : t("Kural {{n}}", { n: ri + 1 })}
              </span>
              {!block && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="text-destructive hover:text-destructive"
                  onClick={() => setRules((rs) => rs.filter((_, i) => i !== ri))}
                >
                  <span aria-hidden="true">{t("Kuralı sil")}</span>
                  <span className="sr-only">{t("Kural {{n}} silinsin", { n: ri + 1 })}</span>
                </Button>
              )}
            </div>
            {rule.conditions.map((c, ci) => (
              <div key={ci} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] items-end gap-2">
                <div className="flex flex-col gap-1">
                  <Label htmlFor={`${id}-${ri}-${ci}-c`} className={ci > 0 ? "sr-only" : "text-xs"}>
                    {t("Öznitelik")}
                  </Label>
                  <Input
                    id={`${id}-${ri}-${ci}-c`}
                    value={c.claim}
                    disabled={!!block}
                    maxLength={SSO_TEXT_MAX}
                    autoComplete="off"
                    spellCheck={false}
                    translate="no"
                    className="font-mono"
                    placeholder={t("department…")}
                    onChange={(e) => change(ri, ci, { claim: e.target.value })}
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <Label htmlFor={`${id}-${ri}-${ci}-v`} className={ci > 0 ? "sr-only" : "text-xs"}>
                    {t("Değer")}
                  </Label>
                  <Input
                    id={`${id}-${ri}-${ci}-v`}
                    value={c.value}
                    disabled={!!block}
                    maxLength={SSO_TEXT_MAX}
                    autoComplete="off"
                    spellCheck={false}
                    translate="no"
                    className="font-mono"
                    placeholder={t("Finans…")}
                    onChange={(e) => change(ri, ci, { value: e.target.value })}
                  />
                </div>
                {!block ? (
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    onClick={() => removeCondition(ri, ci)}
                    aria-label={t("Kural {{n}}, koşul {{m}} silinsin", { n: ri + 1, m: ci + 1 })}
                  >
                    <Trash2Icon aria-hidden />
                  </Button>
                ) : (
                  <span />
                )}
              </div>
            ))}
            {!block && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="w-fit"
                disabled={rule.conditions.length >= sso.max_conditions}
                onClick={() =>
                  setRules((rs) => rs.map((r, i) => (i !== ri ? r : { conditions: [...r.conditions, newCondition()] })))
                }
              >
                <PlusIcon aria-hidden /> {t("VE koşulu ekle")}
              </Button>
            )}
          </li>
        ))}
      </ol>
      {!block && (
        <Button
          type="button"
          variant="outline"
          className="w-fit"
          disabled={rules.length >= sso.max_values}
          onClick={() => setRules((rs) => [...rs, { conditions: [newCondition()] }])}
        >
          <PlusIcon aria-hidden /> {rules.length ? t("VEYA kuralı ekle") : t("Kural ekle")}
        </Button>
      )}
      {!block && (
        <p className="text-xs text-muted-foreground">
          {t("En çok {{rules}} kural, kuralda en çok {{conditions}} koşul.", {
            rules: sso.max_values,
            conditions: sso.max_conditions,
          })}
        </p>
      )}
      {problem && !block && (
        <p role="alert" className="text-sm text-destructive">
          {t(problem)}
        </p>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      {!block && (
        <div className="flex justify-end">
          <Button type="button" onClick={onSave} disabled={!dirty || !!problem || save.isPending}>
            {save.isPending ? t("Kaydediliyor…") : t("Kuralları kaydet")}
          </Button>
        </div>
      )}
    </section>
  )
}
