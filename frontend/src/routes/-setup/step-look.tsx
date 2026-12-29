import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { LOGO_ACCEPT, type useTenantLogo } from "@/features/tenant/hooks/use-tenant-logo"
import { GENERAL_ASSISTANT } from "@/lib/builtin-assistants"
import { FileDrop, StepActions, StepHead, type StepProps } from "./setup-parts"

/** İlki yerleşik simge: seçim yapılmazsa o görünür. */
const AVATARS = ["preset:spark-navy", "preset:orbit-teal", "preset:cpu-purple", "preset:network-graphite"]

export function StepLook({ form, org, onBack, onSkip, logo }: StepProps & { logo: ReturnType<typeof useTenantLogo> }) {
  const { t } = useTranslation()
  const [name, avatar] = useWatch({ control: form.control, name: ["name", "avatar"] })
  return (
    <>
      <StepHead
        step={2}
        title={t("Nasıl görünsün?")}
        lead={t("Asistanının simgesi sohbette, kurumunun logosu menüde görünür.")}
      />
      <div className="setup-card">
        <AssistantAvatar avatar={avatar} seed={GENERAL_ASSISTANT} name={name} className="size-11" />
        <div className="min-w-0">
          <b className="block font-semibold wrap-anywhere">{name}</b>
          <span className="text-label text-(--text-subtle)">{org}</span>
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <span id="setup-avatar" className="text-sm font-medium">
          {t("Simge")}
        </span>
        <Controller
          control={form.control}
          name="avatar"
          render={({ field, fieldState }) => (
            <>
              <div role="radiogroup" aria-labelledby="setup-avatar" className="setup-avatars">
                {AVATARS.map((preset, n) => (
                  <label key={preset}>
                    <input
                      type="radio"
                      name="setup-avatar"
                      aria-label={t("Simge {{n}}", { n: n + 1 })}
                      checked={(field.value ?? AVATARS[0]) === preset}
                      onChange={() => field.onChange(preset)}
                    />
                    <span aria-hidden>
                      <AssistantAvatar avatar={preset} seed={preset} name={name} className="size-11" />
                    </span>
                  </label>
                ))}
              </div>
              <InlineError>{fieldState.error?.message && t(fieldState.error.message)}</InlineError>
            </>
          )}
        />
      </div>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-medium">{t("Kurum logosu")}</span>
        {logo.url ? (
          <div className="setup-card">
            <img src={logo.url} alt={t("Kurum logosu")} className="h-10 max-w-32 object-contain" />
            <span className="min-w-0 flex-1 text-label text-(--text-subtle)">{t("Menüde görünecek")}</span>
            <Button
              type="button"
              variant="ghost"
              className="text-(--lp-label)"
              disabled={logo.pending}
              onClick={() => logo.remove()}
            >
              {t("Kaldır")}
            </Button>
          </div>
        ) : (
          <FileDrop
            title={logo.uploading ? t("Logo yükleniyor…") : t("Logo seç ya da buraya bırak")}
            hint={t("PNG, JPEG ya da WebP")}
            accept={LOGO_ACCEPT}
            disabled={logo.pending}
            onFiles={([file]) => logo.upload(file)}
          />
        )}
        <InlineError>{logo.error}</InlineError>
      </div>
      <StepActions next={t("Devam")} onBack={onBack} onSkip={onSkip} />
    </>
  )
}
