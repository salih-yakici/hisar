import { useTranslation } from "react-i18next"

import { AccessHistoryList } from "@/components/shared/access-history-list"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import type { AccessHistoryFilters } from "@/lib/access-history/api"
import { SYSTEM_ROLE_LABELS } from "@/lib/permission-labels"
import { useAccessUsers, useGroups, useRoles } from "../hooks/use-access"
import { lookup } from "@/lib/lookup"

/**
 * Ayarlar › Erişim geçmişi (EG): kim kime hangi rolü / grubu verdi, kişinin etkin erişimi nasıl değişti (giriş ve
 * eşitlemede yakalanan farklar dahil). Kaynak merkezi denetim kaydı; okuma `platform.roles.view`.
 */
export function AccessHistoryPanel({
  filters,
  onFilters,
}: {
  /** Süzgeçler rotanın arama parametrelerinde (TanStack Router): bağlantıyla paylaşılır, yenilemede kalır */
  filters: AccessHistoryFilters
  onFilters: (filters: AccessHistoryFilters) => void
}) {
  const { t } = useTranslation()
  const users = useAccessUsers()
  const roles = useRoles()
  const groups = useGroups()
  const set = (key: keyof AccessHistoryFilters) => (value: string) =>
    onFilters({ ...filters, [key]: value || undefined })
  const roleName = (key: string) => roles.data?.find((r) => r.key === key)?.display_name

  return (
    <section className="flex flex-col gap-4" aria-labelledby="access-history-title">
      <div className="flex max-w-3xl flex-col gap-1">
        <h2 id="access-history-title" className="text-lg font-semibold">
          {t("Erişim geçmişi")}
        </h2>
        <p className="text-sm text-muted-foreground">
          {t(
            "Rol ve grup değişiklikleri ile kişilerin kazandığı ya da kaybettiği izinler. Kurumsal girişte ya da eşitlemede fark edilen değişiklikler de burada."
          )}
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Filter id="history-user" label={t("Kişi")}>
          <NativeSelect id="history-user" value={filters.user ?? ""} onChange={(e) => set("user")(e.target.value)}>
            <NativeSelectOption value="">{t("Herkes")}</NativeSelectOption>
            {(users.data ?? []).map((u) => (
              <NativeSelectOption key={u.id} value={u.id}>
                {u.email}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </Filter>
        <Filter id="history-role" label={t("Rol")}>
          <NativeSelect id="history-role" value={filters.role ?? ""} onChange={(e) => set("role")(e.target.value)}>
            <NativeSelectOption value="">{t("Bütün roller")}</NativeSelectOption>
            {(roles.data ?? []).map((r) => (
              <NativeSelectOption key={r.key} value={r.key}>
                {r.system ? t(lookup(SYSTEM_ROLE_LABELS, r.key) ?? r.key) : r.display_name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </Filter>
        <Filter id="history-group" label={t("Grup")}>
          <NativeSelect id="history-group" value={filters.group ?? ""} onChange={(e) => set("group")(e.target.value)}>
            <NativeSelectOption value="">{t("Bütün gruplar")}</NativeSelectOption>
            {(groups.data ?? []).map((g) => (
              <NativeSelectOption key={g.name} value={g.name}>
                {g.name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </Filter>
        <Filter id="history-since" label={t("Başlangıç tarihi")}>
          <Input
            id="history-since"
            type="date"
            value={filters.since ?? ""}
            onChange={(e) => set("since")(e.target.value)}
          />
        </Filter>
      </div>
      <AccessHistoryList
        filters={filters}
        roleName={roleName}
        emptyText={
          Object.values(filters).some(Boolean)
            ? t("Bu süzgeçlere uyan bir değişiklik yok. Süzgeçleri genişlet.")
            : t("Henüz bir rol ya da yetki değişikliği yok. Rol verdiğinde ya da gruba üye eklediğinde burada görünür.")
        }
      />
    </section>
  )
}

function Filter({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  )
}
