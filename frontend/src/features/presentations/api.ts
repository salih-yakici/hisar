/** Kurum sunum şablonları (SM, docs/03 › Sunum şablonları): liste, yükleme, ad / varsayılan, logo, silme; kurumun sunum
 * anahtarı (GY 9e, `PUT /tenants/me/presentations`; okuma `/tenants/me` kısıtlarından). Hepsi `docgen.templates.manage`;
 * yetki ve dosya denetimi backend'de (docgen-service). */
import { queryOptions } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"

export type PresentationTemplate = components["schemas"]["PresentationTemplateOut"]
export type PresentationTemplatePatch = components["schemas"]["PresentationTemplatePatch"]
export type PresentationsSetting = components["schemas"]["PresentationsSettingOut"]
export type PresentationsSettingInput = components["schemas"]["PresentationsSettingIn"]

const PATH = "/presentation-templates"
const one = (id: string) => `${PATH}/${encodeURIComponent(id)}`

export const presentationKeys = {
  templates: ["presentation-templates"] as const,
}

export const templatesQueryOptions = queryOptions({
  queryKey: presentationKeys.templates,
  queryFn: ({ signal }) => api.get<PresentationTemplate[]>(PATH, { signal }),
})

/** Ad verilmez: sunucu dosya adını (uzantısız) kullanır. Aynı anahtarla yineleme ikinci şablon açmaz. */
export const uploadTemplate = ({ file, idempotencyKey }: { file: File; idempotencyKey: string }) =>
  apiUpload<PresentationTemplate>(PATH, file, { headers: { "Idempotency-Key": idempotencyKey } })

export const updateTemplate = ({ id, body }: { id: string; body: PresentationTemplatePatch }) =>
  api.patch<PresentationTemplate>(one(id), body)

export const deleteTemplate = (id: string) => api.delete<void>(one(id))

export const setTemplateLogo = ({ id, file }: { id: string; file: File }) =>
  apiUpload<PresentationTemplate>(`${one(id)}/logo`, file, { method: "PUT" })

export const removeTemplateLogo = (id: string) => api.delete<PresentationTemplate>(`${one(id)}/logo`)

export const setPresentationsAllowed = (body: PresentationsSettingInput) =>
  api.put<PresentationsSetting>("/tenants/me/presentations", body)
