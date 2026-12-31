/** Asistan formu › Davranış › Koruma profili (KS): profil seçimi (boş = kurum varsayılanı), "Koruma kapalı" seçeneği
 * (KYR: profil kuralları yok, kurum tabanı kalır) ve "Anlamsal denetim" anahtarı. Denetimli bileşen; değerleri asistan
 * formu tutar, rota katmanı `guard` yuvasıyla bağlar (özellikler birbirini import etmez). Taban anlamsal kategori
 * zorluyorsa anahtar kilitli ve açık, nedeni yazılı. Kurum anahtarı kapalıysa seçimin şu an etkisiz olduğu yazılır. */
import { useEffect, useId } from "react"
import { Link } from "@tanstack/react-router"
import { ExternalLinkIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { CATEGORY } from "@/lib/guard-categories"
import { useGuardProfiles, useGuardStatus } from "../hooks/use-guard"
import { MODE } from "../labels"
import { sameAsDefaultLabel } from "../rules"

/** Seçicide "Koruma kapalı"nın değeri (profil kimlikleri UUID, çakışmaz). */
const GUARD_OFF = "off"

export function GuardProfileField({
  profile,
  onProfile,
  enabled,
  onEnabled,
  semantic,
  onSemantic,
  onSemanticSync,
  profileError,
  semanticError,
}: {
  /** Profil kimliği; `""` kurum varsayılanı */
  profile: string
  onProfile: (id: string) => void
  /** false: "Koruma kapalı" (seçilince profil boşalır, formun işi) */
  enabled: boolean
  onEnabled: (on: boolean) => void
  semantic: boolean
  onSemantic: (on: boolean) => void
  /** Kilit düzeltmesi: değeri formu kirletmeden yazar (kullanıcı değiştirmedi) */
  onSemanticSync: (on: boolean) => void
  profileError?: string
  semanticError?: string
}) {
  const { t } = useTranslation()
  const switchId = useId()
  const profiles = useGuardProfiles()
  const status = useGuardStatus()
  const forced = status.data?.floor_semantic ?? []
  const locked = forced.length > 0
  // Taban sonradan anlamsal kategori kazandıysa kayıtlı "kapalı" değer açık gösterilir ve öyle kaydedilir
  useEffect(() => {
    if (locked && !semantic) onSemanticSync(true)
  }, [locked, semantic, onSemanticSync])

  const failed = profiles.isError ? profiles : status.isError ? status : null
  if (failed) return <ErrorState error={failed.error} onRetry={() => void failed.refetch()} />
  if (!profiles.data || !status.data) return <LoadingSkeleton rows={2} />

  const fallback = profiles.data.find((p) => p.is_default)
  const choices = profiles.data.filter((p) => !p.is_default || p.id === profile)
  const selected = profiles.data.find((p) => p.id === profile) ?? (profile ? undefined : fallback)
  const missing = profile !== "" && !profiles.data.some((p) => p.id === profile)
  const modeLabel = (mode: keyof typeof MODE) => t(MODE[mode].label)
  const choose = (value: string) => {
    if (value === GUARD_OFF) return onEnabled(false)
    if (!enabled) onEnabled(true)
    onProfile(value)
  }
  return (
    <div className="flex flex-col gap-4">
      {status.data.protection_off && (
        <p className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm">
          {t("Koruma kurum genelinde kapalı; bu asistanın seçimi şu an etkisiz.")}
        </p>
      )}
      <FormField
        id="wz-guard-profile"
        label={t("Koruma profili")}
        error={profileError}
        help={
          enabled
            ? t("Bu asistanın mesajları ve cevapları bu profile göre denetlenir. Taban kuralları her zaman geçerli.")
            : t("Bu asistanda profil kuralları uygulanmaz. Kurum tabanı yine uygulanır.")
        }
      >
        {(aria) => (
          <NativeSelect
            id="wz-guard-profile"
            {...aria}
            value={enabled ? profile : GUARD_OFF}
            onChange={(e) => choose(e.target.value)}
          >
            <NativeSelectOption value="">
              {fallback && sameAsDefaultLabel(fallback.name, t("Kurum varsayılanı"))
                ? t("Kurum varsayılanı · {{mode}}", { mode: modeLabel(fallback.policy.mode) })
                : fallback
                  ? t("Kurum varsayılanı ({{name}} · {{mode}})", {
                      name: fallback.name,
                      mode: modeLabel(fallback.policy.mode),
                    })
                  : t("Kurum varsayılanı")}
            </NativeSelectOption>
            {choices.map((p) => (
              <NativeSelectOption key={p.id} value={p.id}>
                {t("{{name}} · {{mode}}", { name: p.name, mode: modeLabel(p.policy.mode) })}
              </NativeSelectOption>
            ))}
            {missing && <NativeSelectOption value={profile}>{t("Silinmiş profil")}</NativeSelectOption>}
            <NativeSelectOption value={GUARD_OFF}>{t("Koruma kapalı")}</NativeSelectOption>
          </NativeSelect>
        )}
      </FormField>
      {enabled && missing && (
        <p className="text-sm text-muted-foreground">
          {t("Seçili profil artık yok; kurum varsayılanı uygulanır. Listeden bir profil seç.")}
        </p>
      )}
      {enabled && selected && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <StatusBadge tone={MODE[selected.policy.mode].tone}>{modeLabel(selected.policy.mode)}</StatusBadge>
          <Link
            to="/guardrails"
            search={{ profile: selected.id }}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 underline underline-offset-2"
          >
            {t("Koruma sayfasında düzenle")}
            <ExternalLinkIcon aria-hidden className="size-3.5" />
          </Link>
        </div>
      )}
      {enabled && (
        <div className="flex flex-col gap-1.5 rounded-lg border bg-card p-4">
          <div className="flex items-start justify-between gap-4">
            <label htmlFor={switchId} className="flex min-w-0 flex-col gap-0.5">
              <span className="text-sm font-medium">{t("Anlamsal denetim")}</span>
              <span className="text-xs text-muted-foreground">
                {t("Kapalıyken yargıç modeli çağrılmaz, maliyet oluşmaz; KVKK ve kelime kuralları sürer.")}
              </span>
            </label>
            <Switch
              id={switchId}
              checked={locked || semantic}
              disabled={locked}
              aria-invalid={!!semanticError}
              onCheckedChange={onSemantic}
              aria-describedby={locked ? `${switchId}-locked` : undefined}
            />
          </div>
          {locked && (
            <p id={`${switchId}-locked`} className="text-xs text-muted-foreground">
              {t("Kurum tabanı anlamsal denetim istiyor: {{categories}}", {
                categories: forced.map((c) => t(CATEGORY[c])).join(", "),
              })}
            </p>
          )}
          {semanticError && <p className="text-xs text-destructive">{semanticError}</p>}
        </div>
      )}
    </div>
  )
}
