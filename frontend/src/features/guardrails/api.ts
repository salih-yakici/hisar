import { queryOptions } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import { STALE } from "@/lib/query-timing"
import type {
  GuardActivity,
  GuardCheck,
  GuardCheckIn,
  GuardFloor,
  GuardPolicy,
  GuardProfile,
  GuardRules,
  GuardStatus,
  GuardrailPreview,
  Guardrails,
  GuardrailsInput,
} from "./types"

export const guardrailKeys = { all: ["guardrails"] as const }

export const guardrailsQueryOptions = queryOptions({
  queryKey: guardrailKeys.all,
  queryFn: ({ signal }) => api.get<Guardrails>("/guardrails", { signal }),
})

export const saveGuardrails = (body: GuardrailsInput) => api.put<Guardrails>("/guardrails", body)

/** Kaydedilmemiş ayarlarla "metni dene"; metin sunucuda saklanmaz. */
export const previewGuardrails = (vars: { settings: GuardrailsInput; text: string }) =>
  api.post<GuardrailPreview>("/guardrails/preview", vars)

// Koruma profilleri (KS, docs/03 › Koruma)
export const guardKeys = {
  all: ["guard"] as const,
  profiles: ["guard", "profiles"] as const,
  floor: ["guard", "floor"] as const,
  status: ["guard", "status"] as const,
  activity: (days: number) => ["guard", "activity", days] as const,
}

export const guardProfilesQueryOptions = queryOptions({
  queryKey: guardKeys.profiles,
  queryFn: ({ signal }) => api.get<GuardProfile[]>("/guardrails/profiles", { signal }),
})

export const guardFloorQueryOptions = queryOptions({
  queryKey: guardKeys.floor,
  queryFn: ({ signal }) => api.get<GuardFloor>("/guardrails/floor", { signal }),
})

/** Servis ve yargıç sağlığı (uyarı şeridi), tabanın zorladığı anlamsal kategoriler, paket ve kısıtlar. */
export const guardStatusQueryOptions = queryOptions({
  queryKey: guardKeys.status,
  queryFn: ({ signal }) => api.get<GuardStatus>("/guardrails/status", { signal }),
  staleTime: STALE.base,
})

export const guardActivityQueryOptions = (days: number) =>
  queryOptions({
    queryKey: guardKeys.activity(days),
    queryFn: ({ signal }) => api.get<GuardActivity>(`/guardrails/activity?days=${days}`, { signal }),
  })

export type ProfileBody = { name: string; policy: GuardPolicy }

export const createProfile = (body: ProfileBody) => api.post<GuardProfile>("/guardrails/profiles", body)

export const updateProfile = ({ id, body }: { id: string; body: ProfileBody }) =>
  api.put<GuardProfile>(`/guardrails/profiles/${encodeURIComponent(id)}`, body)

export const deleteProfile = (id: string) => api.delete<void>(`/guardrails/profiles/${encodeURIComponent(id)}`)

export const setDefaultProfile = (id: string) =>
  api.post<GuardProfile>(`/guardrails/profiles/${encodeURIComponent(id)}/default`)

export const saveFloor = (rules: GuardRules) => api.put<GuardFloor>("/guardrails/floor", { rules })

/** Dene: kayıtlı profil ya da kaydedilmemiş taslak; metin saklanmaz, Etkinlik'e sayılmaz. */
export const checkText = (body: GuardCheckIn) => api.post<GuardCheck>("/guardrails/check", body)
