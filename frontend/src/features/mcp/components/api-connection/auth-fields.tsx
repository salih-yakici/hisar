/** REST API kimlik doğrulama alanları (ADR-051): yok, bearer, API anahtarı (başlık / sorgu), basic. */
import { useId } from "react"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { apiConnectInAuthValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { oneOf } from "@/lib/lookup"
import type { ApiAuth } from "../../types"

const AUTHS = enumMap(apiConnectInAuthValues)<string>({
  none: k("Kimlik yok"),
  bearer: k("Bearer belirteci"),
  api_key_header: k("API anahtarı (başlıkta)"),
  api_key_query: k("API anahtarı (sorguda)"),
  basic: k("Kullanıcı adı ve parola (basic)"),
})
/** Kimlik alanları: bağlarken ve kimliği yenilerken ortak. */
export function AuthFields({
  auth,
  name,
  secret,
  onChange,
  errors,
}: {
  auth: ApiAuth
  name: string
  secret: string
  onChange: (next: { auth?: ApiAuth; name?: string; secret?: string }) => void
  /** Alan hataları (form doğrulaması ya da sunucu). */
  errors?: { name?: string; secret?: string }
}) {
  const { t } = useTranslation()
  const uid = useId()
  return (
    <>
      <FormField id={`${uid}-auth`} label={t("Kimlik doğrulama")}>
        {(aria) => (
          <NativeSelect
            id={`${uid}-auth`}
            value={auth}
            onChange={(e) => {
              const auth = e.target.value
              if (oneOf(apiConnectInAuthValues, auth)) onChange({ auth })
            }}
            {...aria}
          >
            {apiConnectInAuthValues.map((a) => (
              <NativeSelectOption key={a} value={a}>
                {t(AUTHS[a])}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        )}
      </FormField>
      {(auth === "api_key_header" || auth === "api_key_query") && (
        <FormField
          id={`${uid}-name`}
          label={auth === "api_key_header" ? t("Başlık adı") : t("Sorgu parametresinin adı")}
          error={errors?.name}
        >
          {(aria) => (
            <Input
              id={`${uid}-name`}
              value={name}
              placeholder={auth === "api_key_header" ? "X-API-Key" : "api_key"}
              maxLength={64}
              className="font-mono"
              translate="no"
              onChange={(e) => onChange({ name: e.target.value })}
              {...aria}
            />
          )}
        </FormField>
      )}
      {auth !== "none" && (
        <FormField
          id={`${uid}-secret`}
          label={auth === "basic" ? t("kullanici:parola") : t("Anahtar ya da belirteç")}
          error={errors?.secret}
          help={t("Şifreli saklanır; yalnızca köprü çözer, ekranda ve kayıtlarda görünmez.")}
        >
          {(aria) => (
            <Input
              id={`${uid}-secret`}
              type="password"
              autoComplete="off"
              value={secret}
              maxLength={4000}
              onChange={(e) => onChange({ secret: e.target.value })}
              {...aria}
            />
          )}
        </FormField>
      )}
    </>
  )
}
