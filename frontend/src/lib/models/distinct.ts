import type { AvailableModel } from "@/lib/models/api"

/** Seçim listesi: aynı modele giden roller tek satır (sunucuda strong ve medium aynı model). Seçili rol korunur
 * (o roldeki asistan değişmeden kaydedilebilsin); yoksa grubun ilk rolü. Rol doğrulaması arka uçta değişmez. */
export function distinctModels(models: AvailableModel[], selected: string): AvailableModel[] {
  const byName = new Map<string, AvailableModel>()
  for (const m of models) {
    const kept = byName.get(m.name)
    if (!kept || (m.role === selected && kept.role !== selected)) byName.set(m.name, m)
  }
  return models.filter((m) => byName.get(m.name) === m)
}
