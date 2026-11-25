/**
 * Analitik › Kullanıcılar (KK): portal üyesi başına kullanım (sohbet, önizleme, görev) ve API son kullanıcıları.
 * Token, yaklaşık harcama (dönemin sohbet modeli fiyatıyla), bu ayki token ve aylık sınır çubuğu; arama, CSV.
 * İçerik yok. Kişi başına bütçe aynı bölümde (kurum sahibi değiştirir).
 */
import { useState } from "react"
import { DownloadIcon, SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { toCsv } from "@/lib/csv"
import { useFormatSpend } from "@/lib/currency-provider"
import { formatDateTime } from "@/lib/format"
import { oneOf } from "@/lib/lookup"
import { isRole, roleLabel } from "@/lib/roles"
import { matches } from "@/lib/text-search"
import { useEndUsers, useUsersUsage } from "../hooks/use-user-usage"
import { formatCompact } from "../metrics"
import type { RangeKey } from "../range"
import type { EndUserUsage, UserUsage, UsersUsage } from "../types"
import { downloadCsv } from "@/lib/csv"
import { UserBudget } from "./user-budget"

const VISIBLE = 20
const TABS = ["members", "api"] as const

export function UsersPanel({ range }: { range: RangeKey }) {
  const { t } = useTranslation()
  const [tab, setTab] = useState<(typeof TABS)[number]>("members")
  const users = useUsersUsage(range)
  const endUsers = useEndUsers(range, tab === "api")
  return (
    <section className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs" aria-labelledby="users-usage">
      <div className="flex flex-col gap-1">
        <h2 id="users-usage" className="text-base font-semibold">
          {t("Kullanıcılar")}
        </h2>
        <p className="text-label text-muted-foreground">
          {t(
            "Kim ne kadar kullanıyor: portal sohbeti, önizleme ve görevler kişi başına. Harcama yaklaşıktır (dönemin sohbet modeli token fiyatıyla). Soru ve cevap içeriği yok."
          )}
        </p>
      </div>
      <Tabs
        value={tab}
        onValueChange={(v) => {
          if (oneOf(TABS, v)) setTab(v)
        }}
      >
        <TabsList>
          <TabsTrigger value="members">{t("Portal üyeleri")}</TabsTrigger>
          <TabsTrigger value="api">{t("API son kullanıcıları")}</TabsTrigger>
        </TabsList>
        <TabsContent value="members" className="flex flex-col gap-4 pt-2">
          <UserBudget />
          {users.isPending ? (
            <LoadingSkeleton rows={4} />
          ) : users.isError ? (
            <ErrorState error={users.error} onRetry={() => void users.refetch()} />
          ) : (
            <Members data={users.data} />
          )}
        </TabsContent>
        <TabsContent value="api" className="pt-2">
          {endUsers.isPending ? (
            <LoadingSkeleton rows={3} />
          ) : endUsers.isError ? (
            <ErrorState error={endUsers.error} onRetry={() => void endUsers.refetch()} />
          ) : (
            <EndUsers rows={endUsers.data} />
          )}
        </TabsContent>
      </Tabs>
    </section>
  )
}

function Members({ data }: { data: UsersUsage }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const [query, setQuery] = useState("")
  const [all, setAll] = useState(false)
  const shown = data.users.filter((u) => matches(query, u.email ?? "", u.role ?? ""))
  const visible = all ? shown : shown.slice(0, VISIBLE)
  if (data.users.length === 0)
    return (
      <p className="text-sm text-muted-foreground">
        {t("Bu dönemde portal üyelerinin koşusu yok. Üyeler sohbet ettikçe burada görünür.")}
      </p>
    )
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-0 flex-1 sm:max-w-xs">
          <SearchIcon
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("E-postada ara…")}
            aria-label={t("Kullanıcılarda ara")}
            maxLength={100}
            className="h-8 pl-8 text-label"
          />
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => downloadCsv(`hisar-kullanicilar-${data.start}-${data.end}.csv`, usersCsv(data))}
        >
          <DownloadIcon aria-hidden /> {t("CSV")}
        </Button>
      </div>
      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Bu aramayla eşleşen kullanıcı yok.")}</p>
      ) : (
        <ul className="flex flex-col divide-y">
          {visible.map((u, i) => (
            <MemberRow
              key={u.user_id ?? `x-${i}`}
              user={u}
              limit={data.monthly_tokens}
              warnPct={data.warn_pct}
              spend={formatSpend(u.spend)}
            />
          ))}
        </ul>
      )}
      {!all && shown.length > VISIBLE && (
        <Button variant="ghost" size="sm" className="self-start" onClick={() => setAll(true)}>
          {t("Tümünü göster ({{count}})", { count: shown.length })}
        </Button>
      )}
    </div>
  )
}

function MemberRow({
  user,
  limit,
  warnPct,
  spend,
}: {
  user: UserUsage
  limit: number
  warnPct: number
  spend: string
}) {
  const { t } = useTranslation()
  const share = limit > 0 ? Math.min(1, user.month_tokens / limit) : 0
  const tone = share >= 1 ? "bg-destructive" : share * 100 >= warnPct ? "bg-warning" : "bg-primary"
  return (
    <li className="flex flex-col gap-1.5 py-2.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
        <span className="flex min-w-0 items-center gap-2">
          <span className="truncate">{user.email ?? t("Üyeliği kalkmış kişi")}</span>
          {user.role && (
            <StatusBadge tone="neutral">{isRole(user.role) ? t(roleLabel(user.role)) : user.role}</StatusBadge>
          )}
        </span>
        <span className="shrink-0 text-label text-muted-foreground tabular-nums">
          {t("{{tokens}} token · ~{{spend}}", { tokens: formatCompact(user.tokens), spend })}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground tabular-nums">
        <span>{t("{{count}} koşu", { count: user.runs })}</span>
        <span>{t("{{count}} asistan", { count: user.assistants })}</span>
        {user.errors > 0 && <span className="text-destructive">{t("{{count}} hata", { count: user.errors })}</span>}
        {user.last_at && <span>{t("Son: {{at}}", { at: formatDateTime(user.last_at) })}</span>}
      </div>
      {limit > 0 && (
        <div className="flex items-center gap-2 text-xs text-muted-foreground tabular-nums">
          <div
            className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
            role="progressbar"
            aria-label={t("Bu ayki kullanım")}
            aria-valuemin={0}
            aria-valuemax={limit}
            aria-valuenow={Math.min(user.month_tokens, limit)}
          >
            <div className={`h-full rounded-full ${tone}`} style={{ width: `${share * 100}%` }} />
          </div>
          <span>
            {t("Bu ay {{used}} / {{limit}}", { used: formatCompact(user.month_tokens), limit: formatCompact(limit) })}
          </span>
        </div>
      )}
    </li>
  )
}

function EndUsers({ rows }: { rows: EndUserUsage[] }) {
  const { t } = useTranslation()
  if (rows.length === 0)
    return (
      <p className="text-sm text-muted-foreground">
        {t(
          "Bu dönemde son kullanıcı bilgisiyle gelen API koşusu yok. Uygulaman isteğe metadata.user_id (ya da user) koyarsa kişi başına burada görünür."
        )}
      </p>
    )
  return (
    <ul className="flex flex-col divide-y">
      {rows.map((r) => (
        <li key={r.end_user} className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 py-2 text-sm">
          <code className="truncate text-label">{r.end_user}</code>
          <span className="text-label text-muted-foreground tabular-nums">
            {t("{{count}} koşu", { count: r.runs })} ·{" "}
            {t("{{tokens}} token", { tokens: formatCompact(r.prompt_tokens + r.completion_tokens) })}
            {r.errors > 0 && ` · ${t("{{count}} hata", { count: r.errors })}`}
          </span>
        </li>
      ))}
    </ul>
  )
}

/** Kişi kırılımı CSV'si (biçim lib/csv). */
export function usersCsv(d: UsersUsage): string {
  const head = ["eposta", "rol", "kosu", "girdi_token", "cikti_token", "harcama_yaklasik", "hata", "bu_ay_token"]
  const rows = d.users.map((u) => [
    u.email ?? "",
    u.role ?? "",
    u.runs,
    u.prompt_tokens,
    u.completion_tokens,
    u.spend.toFixed(4).replace(".", ","),
    u.errors,
    u.month_tokens,
  ])
  return toCsv(head, rows)
}
