import { useState } from "react"
import { PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { errorMessage } from "@/lib/errors"
import { useSetSsoGroups } from "../hooks/use-tenant"
import type { Sso } from "../types"

const GROUP = /^[a-z0-9][a-z0-9_-]{0,40}$/
const MAX_RULES = 50

type Rule = { key: number; idp: string; group: string }

/**
 * Sağlayıcı grubu → Fabreon grubu (ADR-034). Fabreon grupları doküman erişimini belirler; eşleme tanımlıysa SSO ile
 * girenlerin grupları her girişte sağlayıcıdan gelir (elle verilen grup ezilir). Onay gerekmez.
 */
export function SsoGroupMap({ sso }: { sso: Sso }) {
  const { t } = useTranslation()
  const save = useSetSsoGroups()
  const initial = Object.entries(sso.config?.group_map ?? {}).map(([idp, group], i) => ({ key: i, idp, group }))
  const [rules, setRules] = useState<Rule[]>(initial)
  const [nextKey, setNextKey] = useState(initial.length)
  const [touched, setTouched] = useState(false)
  const invalid = (r: Rule) => !r.idp.trim() || !GROUP.test(r.group.trim())
  const duplicate = new Set(rules.map((r) => r.idp.trim())).size !== rules.length
  const hasError = rules.some(invalid) || duplicate
  const add = () => {
    setRules((rs) => [...rs, { key: nextKey, idp: "", group: "" }])
    setNextKey((n) => n + 1)
  }
  const update = (key: number, patch: Partial<Rule>) =>
    setRules((rs) => rs.map((r) => (r.key === key ? { ...r, ...patch } : r)))
  const onSave = () => {
    setTouched(true)
    if (hasError) return
    save.mutate(Object.fromEntries(rules.map((r) => [r.idp.trim(), r.group.trim()])), {
      onSuccess: () => {
        setTouched(false)
        toast.success(t("Grup eşlemesi kaydedildi. Bir sonraki girişte uygulanır."))
      },
    })
  }
  return (
    <section aria-labelledby="sso-groups" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h2 id="sso-groups" className="text-base font-semibold">
          {t("Grup eşlemesi")}
        </h2>
        <p className="text-[13px] text-muted-foreground">
          {t(
            "Sağlayıcının gönderdiği grup ({{claim}}) → Fabreon grubu. Eşleme varsa SSO ile girenlerin grupları her girişte buradan gelir; eşleşmeyen gruplar yok sayılır. Entra ID grup kimliği (GUID) gönderir.",
            { claim: sso.config?.group_claim ?? "groups" }
          )}
        </p>
      </div>
      {rules.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t("Eşleme yok: SSO ile girenler grupsuz üye olur, grupları Kullanıcılar sayfasından verirsin.")}
        </p>
      ) : (
        <ul className="flex flex-col gap-2" aria-label={t("Eşleme kuralları")}>
          {rules.map((r, i) => (
            <li key={r.key} className="grid grid-cols-[1fr_auto] gap-2 sm:grid-cols-[1fr_1fr_auto]">
              <Input
                aria-label={t("{{n}}. kural: sağlayıcı grubu", { n: i + 1 })}
                placeholder={t("Sağlayıcı grubu")}
                value={r.idp}
                spellCheck={false}
                maxLength={200}
                aria-invalid={touched && !r.idp.trim()}
                onChange={(e) => update(r.key, { idp: e.target.value })}
                className="col-span-2 sm:col-span-1"
              />
              <Input
                aria-label={t("{{n}}. kural: Fabreon grubu", { n: i + 1 })}
                placeholder={t("hisar grubu, ör. finans")}
                value={r.group}
                spellCheck={false}
                maxLength={41}
                aria-invalid={touched && !GROUP.test(r.group.trim())}
                onChange={(e) => update(r.key, { group: e.target.value.toLowerCase() })}
              />
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("{{n}}. kuralı sil", { n: i + 1 })}
                onClick={() => setRules((rs) => rs.filter((x) => x.key !== r.key))}
              >
                <Trash2Icon aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
      {touched && hasError && (
        <p role="alert" className="text-sm text-destructive">
          {duplicate
            ? t("Aynı sağlayıcı grubu iki kez yazılmış. Birini sil.")
            : t("Her satırda sağlayıcı grubunu ve küçük harf, rakam, - ya da _ içeren bir Fabreon grubunu gir.")}
        </p>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="outline" size="sm" onClick={add} disabled={rules.length >= MAX_RULES}>
          <PlusIcon aria-hidden /> {t("Kural ekle")}
        </Button>
        <Button size="sm" onClick={onSave} disabled={save.isPending}>
          {save.isPending ? t("Kaydediliyor…") : t("Eşlemeyi kaydet")}
        </Button>
      </div>
    </section>
  )
}
