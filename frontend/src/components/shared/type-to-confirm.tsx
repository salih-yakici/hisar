import { useId } from "react"
import { useTranslation } from "react-i18next"

import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

/** Kalıcı silmede ad yazarak onay (YT3 K13): düğme yalnızca ad birebir yazılınca açılır (baş / son boşluk sayılmaz). */
export function TypeToConfirm({
  name,
  value,
  onChange,
  disabled = false,
}: {
  name: string
  value: string
  onChange: (value: string) => void
  disabled?: boolean
}) {
  const { t } = useTranslation()
  const id = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id} className="leading-snug font-normal">
        <span>
          {t("Onaylamak için adını yaz:")}{" "}
          <span className="font-medium break-all" translate="no">
            {name}
          </span>
        </span>
      </Label>
      <Input
        id={id}
        value={value}
        autoComplete="off"
        spellCheck={false}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}

export const confirmsName = (typed: string, name: string) => typed.trim() === name.trim()
