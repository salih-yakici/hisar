/** İşlem seçimi: okuma / yazma / yıkıcı rozeti, seçerek içe aktarma. */
import { useTranslation } from "react-i18next"
import { StatusBadge } from "@/components/shared/status-badge"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { operationKindValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { oneOf } from "@/lib/lookup"
import type { ApiKind, ApiOperation, ApiPreview } from "../../types"

/** İşlem sınıfı: etiket, ton ve `rank` (büyüdükçe daha yetkili; sınıf yalnızca yükseltilebilir). */
export const KINDS = enumMap(operationKindValues)<{
  label: string
  tone: "success" | "warning" | "danger"
  rank: number
}>({
  read: { label: k("Okuma"), tone: "success", rank: 1 },
  write: { label: k("Yazma · onaylı"), tone: "warning", rank: 2 },
  destructive: { label: k("Yıkıcı · açılamaz"), tone: "danger", rank: 3 },
})

/** Özgün sınıfı `kind` olan işlemin seçilebilir sınıfları: `rank`'ı küçük olmayanlar, `rank` sırasıyla. */
export const kindOptions = (kind: ApiKind): ApiKind[] =>
  operationKindValues.filter((kk) => KINDS[kk].rank >= KINDS[kind].rank).sort((a, b) => KINDS[a].rank - KINDS[b].rank)
export function OperationPicker({
  preview,
  selected,
  kinds,
  onSelected,
  onKind,
}: {
  preview: ApiPreview
  selected: string[]
  kinds: Record<string, ApiKind>
  onSelected: (names: string[]) => void
  onKind: (name: string, kind: ApiKind) => void
}) {
  const { t } = useTranslation()
  const toggle = (name: string, on: boolean) =>
    onSelected(on ? [...selected, name] : selected.filter((x) => x !== name))
  return (
    <section aria-label={t("İşlemler")} className="flex flex-col gap-2">
      <h3 className="text-sm font-medium">
        {preview.title
          ? t("{{title}}: {{count}} işlem", { title: preview.title, count: preview.operations.length })
          : t("{{count}} işlem", { count: preview.operations.length })}
      </h3>
      {preview.warnings.length > 0 && (
        <ul className="flex flex-col gap-1 rounded-lg border border-warning/30 bg-warning/10 p-3 text-label">
          {preview.warnings.map((w) => (
            <li key={w} className="break-words">
              {w}
            </li>
          ))}
        </ul>
      )}
      <ul className="flex max-h-80 flex-col gap-2 overflow-y-auto">
        {preview.operations.map((op: ApiOperation) => {
          const kind = kinds[op.name] ?? op.kind
          return (
            <li key={op.name} className="flex flex-wrap items-start gap-3 rounded-lg border p-3">
              <input
                type="checkbox"
                className="mt-1 size-4 accent-[var(--primary)]"
                checked={selected.includes(op.name)}
                onChange={(e) => toggle(op.name, e.target.checked)}
                aria-label={t("{{name}} işlemini al", { name: op.name })}
              />
              <span className="flex min-w-0 flex-1 basis-48 flex-col gap-1">
                <span className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="font-mono font-medium break-all" translate="no">
                    {op.name}
                  </span>
                  <StatusBadge tone={KINDS[kind].tone}>{t(KINDS[kind].label)}</StatusBadge>
                </span>
                <span className="font-mono text-xs break-all text-muted-foreground" translate="no">
                  {op.method.toUpperCase()} {op.path}
                </span>
                <span className="text-xs break-words text-muted-foreground">{op.description}</span>
              </span>
              {op.kind !== "destructive" && (
                <NativeSelect
                  aria-label={t("{{name}} sınıfı", { name: op.name })}
                  value={kind}
                  onChange={(e) => {
                    const next = e.target.value
                    if (oneOf(operationKindValues, next)) onKind(op.name, next)
                  }}
                  className="w-full sm:w-36"
                >
                  {kindOptions(op.kind).map((kk) => (
                    <NativeSelectOption key={kk} value={kk}>
                      {t(KINDS[kk].label)}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              )}
            </li>
          )
        })}
      </ul>
      <p className="text-label text-muted-foreground">
        {t(
          "Sınıf yalnızca daraltılabilir (okuma → yazma). Yazma işlemleri asistanda yalnızca kullanıcı onayıyla çalışır; araçları bağlantı onaylandıktan sonra ayrıca açarsın."
        )}
      </p>
    </section>
  )
}
