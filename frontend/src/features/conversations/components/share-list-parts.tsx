/** Paylaş penceresinin parçaları (PPY maketi): "Tüm kurum" anahtarı ve kimlerin gördüğü listesi. Veri çekmez. */
import { useRef } from "react"
import { UsersIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { shareLevelValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { ShareLevel } from "../api"
import { isNew, type ShareDraft, type ShareSubject } from "../share-draft"

const LEVEL_LABEL = enumMap(shareLevelValues)<string>({ view: k("Görüntüleyebilir"), edit: k("Düzenleyebilir") })

/** Bütün kuruma aç (yalnızca görüntüleme). İzni olmayan sahip açamaz; açık projeyi kapatabilir. */
export function OrgSwitch({
  checked,
  disabled,
  onChange,
}: {
  checked: boolean
  disabled: boolean
  onChange: (on: boolean) => void
}) {
  const { t } = useTranslation()
  return (
    <div className="flex items-start gap-3 rounded-lg border p-3">
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <label htmlFor="share-org" className="font-medium">
          {t("Tüm kurum")}
        </label>
        <p id="share-org-help" className="text-xs text-muted-foreground">
          {disabled
            ? t(
                "Bir projeyi tüm kuruma açma iznin yok. Bu izni kurum yöneticin verebilir. Kişi ve departmanla paylaşabilirsin."
              )
            : t("Kurumdaki herkes projeyi “Kuruma açık” sekmesinde bulur ve görüntüler. Düzenleme yetkisi vermez.")}
        </p>
      </div>
      <Switch
        id="share-org"
        aria-describedby="share-org-help"
        checked={checked}
        disabled={disabled}
        onCheckedChange={onChange}
      />
    </div>
  )
}

/** E-postanın @ öncesinden en çok iki baş harf */
const initials = (email: string) =>
  email
    .split("@")[0]
    .split(/[._-]+/)
    .flatMap((part) => [...part].slice(0, 1))
    .slice(0, 2)
    .join("")
    .toUpperCase()

const AVATAR =
  "flex size-8 shrink-0 items-center justify-center rounded-full bg-secondary text-xs font-medium text-muted-foreground"

/** Sahip ve erişimi olanlar. Satır kaldırılınca odak başlığa geçer (düğme satırla gider). */
export function ShareList({
  owner,
  draft,
  base,
  onChange,
}: {
  /** Sahibin e-postası */
  owner: string
  draft: ShareDraft
  /** Kayıtlı liste: "yeni eklendi" buna göre */
  base: ShareDraft
  onChange: (next: ShareDraft) => void
}) {
  const { t } = useTranslation()
  const title = useRef<HTMLHeadingElement>(null)
  const remove = (next: ShareDraft) => {
    onChange(next)
    title.current?.focus()
  }
  return (
    <section aria-labelledby="share-list-title" className="flex flex-col gap-1">
      <h3
        ref={title}
        id="share-list-title"
        tabIndex={-1}
        className="rounded-sm font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {t("Kimler görüyor")}
      </h3>
      <ul className="flex flex-col divide-y">
        <li className="flex items-center gap-3 py-2">
          <span aria-hidden className={AVATAR}>
            {initials(owner)}
          </span>
          <span className="flex min-w-0 flex-col">
            <span className="break-all">{owner}</span>
            <span className="text-xs text-muted-foreground">{t("Sen, sahibi")}</span>
          </span>
        </li>
        {draft.users.map((u) => (
          <ShareRow
            key={u.user_id}
            subject={u}
            level={u.level}
            fresh={isNew(base, u)}
            onLevel={(level) => onChange({ ...draft, users: draft.users.map((x) => (x === u ? { ...x, level } : x)) })}
            onRemove={() => remove({ ...draft, users: draft.users.filter((x) => x !== u) })}
          />
        ))}
        {draft.groups.map((g) => (
          <ShareRow
            key={g.path}
            subject={g}
            level={g.level}
            fresh={isNew(base, g)}
            onLevel={(level) =>
              onChange({ ...draft, groups: draft.groups.map((x) => (x === g ? { ...x, level } : x)) })
            }
            onRemove={() => remove({ ...draft, groups: draft.groups.filter((x) => x !== g) })}
          />
        ))}
      </ul>
      {draft.users.length + draft.groups.length === 0 && (
        <p className="text-label text-muted-foreground">
          {draft.everyone
            ? t("Ayrıca eklediğin kişi ya da departman yok.")
            : t("Henüz kimseyle paylaşmadın. Yukarıdan bir kişi ya da departman ekle.")}
        </p>
      )}
    </section>
  )
}

function ShareRow({
  subject,
  level,
  fresh,
  onLevel,
  onRemove,
}: {
  subject: ShareSubject
  level: ShareLevel
  fresh: boolean
  onLevel: (level: ShareLevel) => void
  onRemove: () => void
}) {
  const { t } = useTranslation()
  const group = "path" in subject
  const name = group ? subject.path : subject.email
  const note = [group && t("Departman, alt gruplarıyla"), fresh && t("yeni eklendi")].filter(Boolean).join(" · ")
  return (
    // Dar ekranda yetki seçimi adın altında
    <li className="grid grid-cols-[2rem_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 py-2 sm:grid-cols-[2rem_minmax(0,1fr)_10.5rem_auto]">
      <span aria-hidden className={AVATAR}>
        {group ? <UsersIcon className="size-4" /> : initials(name)}
      </span>
      <span className="flex min-w-0 flex-col">
        <span className="break-all">{name}</span>
        {note && <span className="text-xs text-muted-foreground">{note}</span>}
      </span>
      <NativeSelect
        aria-label={t("{{name}} erişimi", { name })}
        value={level}
        onChange={(e) => onLevel(shareLevelValues.find((v) => v === e.target.value) ?? level)}
        className="max-sm:col-span-2 max-sm:col-start-2 max-sm:row-start-2"
      >
        {shareLevelValues.map((v) => (
          <NativeSelectOption key={v} value={v}>
            {t(LEVEL_LABEL[v])}
          </NativeSelectOption>
        ))}
      </NativeSelect>
      <Button
        variant="ghost"
        size="icon"
        className="size-11 max-sm:col-start-3 max-sm:row-start-1 sm:size-8"
        aria-label={t("{{name}} erişimini kaldır", { name })}
        onClick={onRemove}
      >
        <XIcon aria-hidden />
      </Button>
    </li>
  )
}
