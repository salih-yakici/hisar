/** Bağlantının kimlik kipi (ADR-072) ve kullanıcı / karma kipte isteğe bağlı OAuth istemci bilgisi (K4). */
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"

export type IdentityMode = "tenant" | "user" | "mixed"

export interface OAuthClientDraft {
  client_id: string
  client_secret: string
  authorization_endpoint: string
  token_endpoint: string
  scopes: string
}

export const EMPTY_CLIENT: OAuthClientDraft = {
  client_id: "",
  client_secret: "",
  authorization_endpoint: "",
  token_endpoint: "",
  scopes: "",
}

/** İstek gövdesi: boşsa `null` (keşif + otomatik kayıt). */
export function clientBody(d: OAuthClientDraft) {
  if (!d.client_id.trim()) return null
  return {
    client_id: d.client_id.trim(),
    client_secret: d.client_secret.trim() || null,
    authorization_endpoint: d.authorization_endpoint.trim() || null,
    token_endpoint: d.token_endpoint.trim() || null,
    scopes: d.scopes.split(/[\s,]+/).filter(Boolean),
  }
}

export function IdentityModeField({ value, onChange }: { value: IdentityMode; onChange: (v: IdentityMode) => void }) {
  const { t } = useTranslation()
  const help: Record<IdentityMode, string> = {
    tenant: t("Bütün kullanıcılar kurumun tek hesabıyla çalışır; kayıtlarda o hesap görünür."),
    user: t("Her kullanıcı kendi hesabını bir kez bağlar; işlemler onun yetkisiyle ve onun adına yapılır."),
    mixed: t("Okuma kurumun hesabıyla herkese açık; yazma işlemleri kullanıcının kendi hesabıyla yapılır."),
  }
  return (
    <FormField id="mcp-kip" label={t("Kimin hesabıyla çalışsın")} help={help[value]}>
      {(aria) => (
        <NativeSelect
          id="mcp-kip"
          {...aria}
          value={value}
          onChange={(e) => onChange(e.target.value as IdentityMode)}
        >
          <NativeSelectOption value="tenant">{t("Kurum hesabı")}</NativeSelectOption>
          <NativeSelectOption value="user">{t("Her kullanıcı kendi hesabı")}</NativeSelectOption>
          <NativeSelectOption value="mixed">{t("Karma: okuma kurum, yazma kullanıcı")}</NativeSelectOption>
        </NativeSelect>
      )}
    </FormField>
  )
}

export function OAuthClientFields({
  value,
  onChange,
}: {
  value: OAuthClientDraft
  onChange: (v: OAuthClientDraft) => void
}) {
  const { t } = useTranslation()
  const set = (k: keyof OAuthClientDraft) => (e: { target: { value: string } }) =>
    onChange({ ...value, [k]: e.target.value })
  return (
    <details className="rounded-lg border px-3 py-2 text-sm">
      <summary className="cursor-pointer font-medium select-none">{t("OAuth istemci bilgisi (isteğe bağlı)")}</summary>
      <p className="mt-1 text-[13px] text-muted-foreground">
        {t(
          "Boş bırak: sistem otomatik istemci kaydını destekliyorsa Hisar kendisi kaydolur. Desteklemiyorsa sistemde bir OAuth uygulaması aç ve bilgilerini buraya gir."
        )}
      </p>
      <div className="mt-3 flex flex-col gap-3">
        <FormField id="mcp-istemci" label={t("İstemci kimliği (client ID)")}>
          {(aria) => (
            <Input
              id="mcp-istemci"
              {...aria}
              autoComplete="off"
              spellCheck={false}
              value={value.client_id}
              maxLength={300}
              onChange={set("client_id")}
            />
          )}
        </FormField>
        <FormField id="mcp-istemci-sir" label={t("İstemci sırrı (client secret)")}>
          {(aria) => (
            <Input
              id="mcp-istemci-sir"
              {...aria}
              type="password"
              autoComplete="off"
              value={value.client_secret}
              maxLength={2000}
              onChange={set("client_secret")}
            />
          )}
        </FormField>
        <FormField
          id="mcp-yetki"
          label={t("Yetki adresi (isteğe bağlı)")}
          help={t("Sistem adresleri duyurmuyorsa yetki ve belirteç adreslerini gir.")}
        >
          {(aria) => (
            <Input
              id="mcp-yetki"
              {...aria}
              className="font-mono text-[13px]"
              placeholder="https://"
              value={value.authorization_endpoint}
              maxLength={500}
              onChange={set("authorization_endpoint")}
            />
          )}
        </FormField>
        <FormField id="mcp-belirtec-adresi" label={t("Belirteç adresi (isteğe bağlı)")}>
          {(aria) => (
            <Input
              id="mcp-belirtec-adresi"
              {...aria}
              className="font-mono text-[13px]"
              placeholder="https://"
              value={value.token_endpoint}
              maxLength={500}
              onChange={set("token_endpoint")}
            />
          )}
        </FormField>
        <FormField id="mcp-kapsam" label={t("Kapsamlar (isteğe bağlı)")} help={t("Boşlukla ayır (ör. read:jira-work).")}>
          {(aria) => (
            <Input
              id="mcp-kapsam"
              {...aria}
              className="font-mono text-[13px]"
              spellCheck={false}
              value={value.scopes}
              maxLength={600}
              onChange={set("scopes")}
            />
          )}
        </FormField>
      </div>
    </details>
  )
}
