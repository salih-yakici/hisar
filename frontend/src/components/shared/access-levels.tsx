import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { GroupPicker } from "@/components/shared/group-picker"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { errorMessage } from "@/lib/errors"
import type { AccessLevels } from "@/lib/groups"
import { k } from "@/lib/i18n"

type LevelKey = keyof AccessLevels

const LEVELS: { key: LevelKey; label: string; help: Record<"assistant" | "collection", string> }[] = [
  {
    key: "allowed",
    label: k("Kullananlar"),
    help: {
      assistant: k(
        "Sohbet eder, sesli görüşür, göreve verir; ayarları görmez. Boş bırakırsan kurumdaki herkes kullanır."
      ),
      collection: k(
        "Koleksiyona soru sorar, asistanlarda kullanır; dokümanları görmez. Boşsa kurumdaki herkes kullanır."
      ),
    },
  },
  {
    key: "view",
    label: k("Görenler"),
    help: {
      assistant: k("Talimatı, ayarları ve sürümleri salt okunur görür; kullanmayı da kapsar."),
      collection: k("Doküman listesini ve içeriğini görür; kullanmayı da kapsar."),
    },
  },
  {
    key: "edit",
    label: k("Düzenleyenler"),
    help: {
      assistant: k("Taslağı düzenler, dener, yayınlar, arşivler; görmeyi de kapsar."),
      collection: k("Doküman yükler, Silinenler'e taşır, arşivler; görmeyi de kapsar."),
    },
  },
  {
    key: "delete",
    label: k("Silebilenler"),
    help: {
      assistant: k("Arşivdeki asistanı kalıcı siler; düzenlemeyi de kapsar. Seyrek ver."),
      collection: k("Arşivdeki koleksiyonu kalıcı siler; düzenlemeyi de kapsar. Seyrek ver."),
    },
  },
]

/** Dört liste: "Kullananlar / Görenler / Düzenleyenler / Silebilenler". Erişimi yalnızca modül izni değiştirir. */
export function AccessLevelsFields({
  kind,
  value,
  onChange,
  disabled = false,
}: {
  kind: "assistant" | "collection"
  value: AccessLevels
  onChange: (next: AccessLevels) => void
  disabled?: boolean
}) {
  const { t } = useTranslation()
  const id = useId()
  return (
    <fieldset className="flex flex-col gap-4" disabled={disabled}>
      <legend className="mb-1 text-sm font-medium">{t("Erişim")}</legend>
      <p className="text-xs text-muted-foreground">
        {t("Bir gruba verilen erişim alt gruplarını da kapsar (departman/finans → departman/finans/muhasebe).")}
      </p>
      {LEVELS.map((level) => (
        <GroupPicker
          key={level.key}
          id={`${id}-${level.key}`}
          label={t(level.label)}
          help={t(level.help[kind])}
          value={value[level.key]}
          disabled={disabled}
          onChange={(groups) => onChange({ ...value, [level.key]: groups })}
        />
      ))}
    </fieldset>
  )
}

export const sameGroups = (a: readonly string[], b: readonly string[]) =>
  a.length === b.length && [...a].sort().join("\n") === [...b].sort().join("\n")

/**
 * Yalnızca "Kullananlar" taşıyan kaynakların erişim penceresi (kurulu ajan, bağlantı, ses; YT3 K9). İçerik pencereyle
 * birlikte söküldüğü için her açılışta kayıtlı değerle başlar.
 */
export function UseGroupsDialog({
  open,
  onOpenChange,
  title,
  description,
  initial,
  onSave,
  pending,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description: string
  initial: readonly string[]
  onSave: (groups: string[]) => Promise<unknown>
  pending: boolean
}) {
  return (
    <Dialog open={open} onOpenChange={(next) => !pending && onOpenChange(next)}>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto">
        <UseGroupsForm
          title={title}
          description={description}
          initial={initial}
          pending={pending}
          onSave={onSave}
          onDone={() => onOpenChange(false)}
        />
      </DialogContent>
    </Dialog>
  )
}

function UseGroupsForm({
  title,
  description,
  initial,
  pending,
  onSave,
  onDone,
}: {
  title: string
  description: string
  initial: readonly string[]
  pending: boolean
  onSave: (groups: string[]) => Promise<unknown>
  onDone: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const [groups, setGroups] = useState<string[]>([...initial])
  const [error, setError] = useState<unknown>(null)
  const save = async () => {
    try {
      await onSave(groups)
    } catch (e) {
      setError(e)
      return
    }
    onDone()
  }
  return (
    <div className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle className="break-words">{title}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
      </DialogHeader>
      <GroupPicker
        id={`${id}-use`}
        label={t("Kullananlar")}
        help={t("Boş bırakırsan kurumdaki herkes kullanır. Bir gruba verilen erişim alt gruplarını da kapsar.")}
        value={groups}
        onChange={setGroups}
      />
      {error != null && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
      <DialogFooter>
        <Button type="button" onClick={() => void save()} disabled={pending || sameGroups(groups, initial)}>
          {pending ? t("Kaydediliyor…") : t("Kaydet")}
        </Button>
      </DialogFooter>
    </div>
  )
}
