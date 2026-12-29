/** Kurumun ilk kurulumu (IKK): kim doldurur, portal ne zaman kurulum ekranına döner. Yalnız ekran akışıdır, yetki sınırı
 * değildir: uçların hepsi kendi iznini ister. */
import type { QueryClient } from "@tanstack/react-query"

import { can } from "@/lib/permissions"
import { SECOND_MS } from "@/lib/query-timing"
import { tenantQueryOptions, type TenantMe } from "@/lib/tenant-limits/api"

/** Durum bu sürede gelmezse portal beklemeden açılır; sonradan "pending" gelirse kabuk yönlendirir (`app-layout`). */
const STATE_WAIT_MS = SECOND_MS / 2

type Permitted = Parameters<typeof can>[0]

/** Kurulumu dolduran: asistanı, kurum ayarını ve koleksiyonları yönetebilen kişi. Bugünkü talimatı `chat.use` okur; o da
 * yoksa form açılamaz, kişi bekleme ekranını görür. */
export const canSetUp = (me: Permitted): boolean =>
  can(me, "studio.assistants.manage") &&
  can(me, "platform.settings.manage") &&
  can(me, "knowledge.collections.manage") &&
  can(me, "conversations.chat.use")

/** Var olan kurumda hatırlatma: metni yazılmamış, genel asistanı açık kurumun yöneticisine. */
export const needsReminder = (me: Permitted, tenant: TenantMe | undefined): boolean =>
  tenant?.setup_state === "reminder" && tenant.general_assistant && canSetUp(me)

/** Kurum bilgisi; okunamazsa `undefined` (kilit yok). */
export const readTenant = (queryClient: QueryClient): Promise<TenantMe | undefined> =>
  queryClient.ensureQueryData(tenantQueryOptions).catch(() => undefined)

/** Portal kilitli mi: kurulum bitmemişse evet; durum okunamaz ya da gecikirse hayır. Yalnız ilk girişte beklenir. */
export async function setupPending(queryClient: QueryClient): Promise<boolean> {
  if (queryClient.getQueryState(tenantQueryOptions.queryKey))
    return queryClient.getQueryData(tenantQueryOptions.queryKey)?.setup_state === "pending"
  const late = new Promise<undefined>((resolve) => setTimeout(() => resolve(undefined), STATE_WAIT_MS))
  return (await Promise.race([readTenant(queryClient), late]))?.setup_state === "pending"
}
