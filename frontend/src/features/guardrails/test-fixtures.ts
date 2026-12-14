/** Koruma testlerinin ortak sahte yanıtları (KS): sayfa ve profil alanı testleri. */
import type { GuardFloor, GuardProfile, GuardRules, GuardStatus } from "./types"

export const RULES: GuardRules = {
  input: {},
  output: {},
  entities: { tckn: { enabled: true, action: "mask" }, iban: { enabled: false, action: "mask" } },
  custom: [],
  topics: [],
  scan_output: false,
  scan_documents: true,
}

export const profile = (over: Partial<GuardProfile> = {}): GuardProfile => ({
  id: "p-default",
  name: "Kurum varsayılanı",
  is_default: true,
  policy: { mode: "enforce", refusal: null, rules: RULES },
  created_at: "2026-12-01T09:00:00Z",
  updated_at: "2026-12-01T09:00:00Z",
  ...over,
})

export const floor = (rules: Partial<GuardRules> = {}): GuardFloor => ({
  rules: { input: {}, output: {}, entities: {}, custom: [], topics: [], scan_output: false, ...rules },
  updated_at: null,
})

export const status = (
  service: Partial<GuardStatus["service"]> = {},
  floorSemantic: GuardStatus["floor_semantic"] = []
): GuardStatus => ({
  service: {
    reachable: true,
    judge_model: "Qwen4",
    judge_healthy: true,
    judge_error_at: null,
    judge_error_reason: null,
    ...service,
  },
  floor_semantic: floorSemantic,
  categories: ["prompt_attack", "insult", "hate", "threat", "self_harm", "sexual", "special_category"],
  pack_name: "KVKK paketi",
  pack_version: 1,
  entities: [
    {
      slug: "tckn",
      name: "TC kimlik no",
      label: "TCKN",
      description: "11 hane",
      default_enabled: true,
      default_action: "mask",
    },
    {
      slug: "iban",
      name: "IBAN",
      label: "IBAN",
      description: "TR IBAN",
      default_enabled: true,
      default_action: "mask",
    },
  ],
  limits: {},
})
