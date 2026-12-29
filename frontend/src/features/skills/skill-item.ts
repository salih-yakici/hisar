import type { components } from "@/lib/api-types.gen"
import type { PlatformSkill, TenantSkill } from "./api"

export type SkillSource = components["schemas"]["SkillOut"]["source"] | "all"

/** Skill'ler sayfasının süzgeci (adreste tutulur). */
export interface SkillsQuery {
  q: string
  source: SkillSource
  /** "" = bütün türler */
  kind: components["schemas"]["SkillKind"] | ""
  category: string
}

/** Platform ve kurum skill'leri tek biçimde (kart, önizleme, süzgeç). */
export interface SkillItem {
  key: string
  source: components["schemas"]["SkillOut"]["source"]
  slug: string
  name: string
  description: string
  kind: components["schemas"]["SkillKind"]
  category: string
  body: string
  files: string[]
  platform?: PlatformSkill
  tenant?: TenantSkill
}

export const fromPlatform = (s: PlatformSkill): SkillItem => ({
  key: `p:${s.slug}`,
  source: "platform",
  slug: s.slug,
  name: s.name,
  description: s.description,
  kind: s.kind,
  category: s.category,
  body: s.body,
  files: [...s.files, ...s.scripts.filter((x) => !s.files.includes(x))],
  platform: s,
})
export const fromTenant = (s: TenantSkill): SkillItem => ({
  key: `o:${s.slug}`,
  source: "org",
  slug: s.slug,
  name: s.title,
  description: s.description,
  kind: s.kind,
  category: s.category,
  body: s.body,
  files: Object.keys(s.files ?? {}),
  tenant: s,
})
