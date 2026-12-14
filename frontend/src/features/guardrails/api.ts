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
  GuardProtection,
  GuardRules,
  GuardStatus,
} from "./types"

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

/** Idempotency-Key: düzenleyiciden çift gönderim ikinci profil açmaz (docs/03). */
export const createProfile = ({ body, idempotencyKey }: { body: ProfileBody; idempotencyKey: string }) =>
  api.post<GuardProfile>("/guardrails/profiles", body, { headers: { "Idempotency-Key": idempotencyKey } })

export const updateProfile = ({ id, body }: { id: string; body: ProfileBody }) =>
  api.put<GuardProfile>(`/guardrails/profiles/${encodeURIComponent(id)}`, body)

export const deleteProfile = (id: string) => api.delete<void>(`/guardrails/profiles/${encodeURIComponent(id)}`)

export const setDefaultProfile = (id: string) =>
  api.post<GuardProfile>(`/guardrails/profiles/${encodeURIComponent(id)}/default`)

export const saveFloor = (rules: GuardRules) => api.put<GuardFloor>("/guardrails/floor", { rules })

/** Kurum anahtarı "Korumayı tamamen kapat" (KYR): `off: true` geçitte bütün korumayı kapatır; aynı değer etkisiz. */
export const setProtection = (off: boolean) => api.put<GuardProtection>("/guardrails/protection", { off })

/** Dene: kayıtlı profil ya da kaydedilmemiş taslak; metin saklanmaz, Etkinlik'e sayılmaz. */
export const checkText = (body: GuardCheckIn) => api.post<GuardCheck>("/guardrails/check", body)
