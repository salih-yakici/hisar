import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { useGroupSso, useSetGroupSso } from "../hooks/use-access"
import { canMapGroupSso } from "../rules"
import type { GroupSso, TenantGroup } from "../types"

const MAX_VALUES = 20 // backend `MAX_GROUP_VALUES`

const parse = (text: string) => [...new Set(text.split("\n").map((v) => v.trim()))].filter(Boolean).sort()

/**
 * SSO eşlemesi (YT2 K7): kurum sağlayıcısının grup talebinde bu değerlerden biri olan kişi SSO girişinde gruba girer,
 * olmayan çıkar (Keycloak'ın IdP eşleyicisi). Kurumun canlı SSO'su yoksa açıklamalı devre dışı.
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
      key={sso.data.values.join("\n")}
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
  const [text, setText] = useState(sso.values.join("\n"))
  const values = parse(text)
  const block = !sso.available
    ? t("Kurumun etkin SSO bağlantısı yok. Kurumsal giriş onaylanınca sağlayıcının gruplarını buradan eşlersin.")
    : !canMapGroupSso(actorPerms)
      ? t("SSO eşlemesini değiştirmek için SSO grup eşlemesi ve grup yönetme yetkin olmalı.")
      : missing.length
        ? t("Bu grubun rollerinde senin taşımadığın izinler var; SSO eşlemesini değiştiremezsin.")
        : null
  const tooMany = values.length > MAX_VALUES
  const dirty = values.join("\n") !== [...sso.values].sort().join("\n")

  const onSave = () =>
    save.mutate(
      { name: group.name, values },
      { onSuccess: () => toast.success(t("SSO eşlemesi kaydedildi. Kişinin bir sonraki SSO girişinde uygulanır.")) }
    )

  return (
    <section aria-labelledby={`${id}-h`} className="flex flex-col gap-3">
      <h3 id={`${id}-h`} className="text-sm font-semibold">
        {t("SSO eşlemesi")}
      </h3>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={id}>
          {sso.claim
            ? t("Sağlayıcının “{{claim}}” talebindeki değerler (satır başına bir)", { claim: sso.claim })
            : t("Sağlayıcının grup değerleri (satır başına bir)")}
        </Label>
        <Textarea
          id={id}
          name="sso-values"
          rows={3}
          spellCheck={false}
          autoComplete="off"
          className="font-mono"
          translate="no"
          value={text}
          disabled={!!block}
          aria-invalid={tooMany}
          aria-describedby={`${id}-help`}
          placeholder={block ? undefined : t("ör. Finans-Ekibi ya da Entra grup kimliği…")}
          onChange={(e) => setText(e.target.value)}
        />
        <p id={`${id}-help`} className="text-xs text-muted-foreground">
          {block ??
            (tooMany
              ? t("Grup başına en fazla {{max}} değer.", { max: MAX_VALUES })
              : t(
                  "Bu değerlerden biri olan kişi SSO girişinde gruba girer, olmayan çıkar: eşlenen grubun SSO'lu üyeliğini sağlayıcı yönetir. Entra ID grup kimliği (GUID) gönderir."
                ))}
        </p>
      </div>
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      {!block && (
        <div className="flex justify-end">
          <Button type="button" onClick={onSave} disabled={!dirty || tooMany || save.isPending}>
            {save.isPending ? t("Kaydediliyor…") : t("Eşlemeyi kaydet")}
          </Button>
        </div>
      )}
    </section>
  )
}
