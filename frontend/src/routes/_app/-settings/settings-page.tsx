import { useEffect, useRef, type ReactNode } from "react"
import { Link, useLocation } from "@tanstack/react-router"
import { ChevronRightIcon, SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import {
  AREA_LABELS,
  SETTINGS,
  SETTINGS_SECTIONS,
  searchSettings,
  visibleSections,
  visibleTo,
  type SettingEntry,
  type SettingsArea,
  type SettingsSection,
} from "@/app/settings-index"
import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { useMe } from "@/features/auth/hooks/use-me"
import type { Perm } from "@/lib/permissions"
import { AccessHistoryPanel } from "@/features/access/components/access-history-panel"
import { GroupsPanel } from "@/features/access/components/groups-panel"
import { RolesPanel } from "@/features/access/components/roles-panel"
import { PresentationTemplatesPanel } from "@/features/presentations/components/presentation-templates-panel"
import { TaskLimits } from "@/features/tasks/components/task-limits"
import { TaskOrg } from "@/features/tasks/components/task-org"
import { AgentInstructionsSettings } from "@/features/tenant/components/agent-instructions-settings"
import { WaitPhrasesSettings } from "@/features/tenant/components/wait-phrases-settings"
import { GeneralAssistantSettings } from "@/features/tenant/components/general-assistant-settings"
import { ImageInputSwitch } from "@/features/tenant/components/image-input-switch"
import { PublishRulesSettings } from "@/features/tenant/components/publish-rules-settings"
import { SsoWizard } from "@/features/tenant/components/sso-wizard"
import { TimezoneSettings } from "@/features/tenant/components/timezone-settings"
import { getRouteApi } from "@tanstack/react-router"
import { MyMemorySection } from "./my-memory-section"
import { useFocusShortcut } from "./use-focus-shortcut"

const route = getRouteApi("/_app/settings")

/** Arama kısayolunun gösterimi: Apple aygıtında ⌘K, diğerlerinde Ctrl+K. */
const SEARCH_SHORTCUT = /Mac|iPhone|iPad/.test(typeof navigator === "undefined" ? "" : navigator.userAgent)
  ? "⌘K"
  : "Ctrl+K"

/** Bağlantıyla gelinen bölümün vurgusu. */
const HIGHLIGHT_MS = 1_600
/** Merkezi ayarlar (MA): kurumun ayarları bölüm bölüm, üstte arama. Bileşenler kendi özelliklerinden; burada yalnızca
 * yerleşim (özellikler birbirini içe aktarmaz). Üye yalnızca bugün görebildiğini görür (koruma ve görev sınırları
 * salt okunur); yetki backend'de. */
export function SettingsPage() {
  const { t } = useTranslation()
  const me = useMe()
  const perms = me.permissions ?? []
  const { section: requested, q } = route.useSearch()
  const navigate = route.useNavigate()
  const hash = useLocation({ select: (l) => l.hash })
  const sections = visibleSections(perms)
  const section = sections.find((s) => s.id === requested)?.id ?? sections[0]?.id
  const query = q ?? ""
  const results = searchSettings(query, perms)
  const searchRef = useRef<HTMLInputElement>(null)

  useFocusShortcut(searchRef)

  useEffect(() => {
    if (!hash || query) return
    const frame = requestAnimationFrame(() => {
      const el = document.getElementById(hash)
      if (!el) return
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
      el.scrollIntoView({ block: "start", behavior: reduce ? "auto" : "smooth" })
      el.dataset.highlight = "1"
      window.setTimeout(() => delete el.dataset.highlight, HIGHLIGHT_MS)
    })
    return () => cancelAnimationFrame(frame)
  }, [hash, section, query])

  // Ayrı sayfadakiler (`to`) bağlantıyla açılır; burada yalnızca bu sayfanın bölümleri
  const open = (e: SettingEntry) =>
    e.section !== "guard" &&
    void navigate({ search: { section: e.section }, hash: e.id, replace: false, resetScroll: false })

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Ayarlar")}
        description={t(
          "Kurumun bütün ayarları tek yerde. Asistana ve göreve özgü ayarlar nesnenin kendisinde; aramada onlar da çıkar."
        )}
      />
      <div className="relative max-w-xl">
        <SearchIcon
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          ref={searchRef}
          type="search"
          aria-label={t("Ayarlarda ara")}
          aria-keyshortcuts="Control+K Meta+K"
          placeholder={t("Ayarlarda ara (ör. KVKK, SSO, tarayıcı) — {{keys}} ile odaklan", { keys: SEARCH_SHORTCUT })}
          value={query}
          maxLength={100}
          onChange={(e) => void navigate({ search: { section, q: e.target.value || undefined }, replace: true })}
          className="pl-9"
        />
      </div>
      {query ? (
        <SearchResults query={query} results={results} onOpen={open} />
      ) : !section ? (
        <EmptyState description={t("Bu hesapla değiştirebileceğin bir ayar yok.")} />
      ) : (
        <div className="grid gap-6 xl:grid-cols-[13rem_minmax(0,1fr)]">
          <nav aria-label={t("Ayar bölümleri")} className="xl:sticky xl:top-20 xl:self-start">
            <NativeSelect
              aria-label={t("Ayar bölümü")}
              className="max-w-xs xl:hidden"
              value={section}
              onChange={(e) => {
                const next = SETTINGS_SECTIONS.find((s) => s.id === e.target.value)
                if (next) void navigate({ search: { section: next.id } })
              }}
            >
              {sections.map((s) => (
                <option key={s.id} value={s.id}>
                  {t(s.label)}
                </option>
              ))}
            </NativeSelect>
            <ul className="hidden flex-col gap-0.5 xl:flex">
              {sections.map((s) => (
                <li key={s.id}>
                  <Link
                    to="/settings"
                    search={{ section: s.id }}
                    aria-current={s.id === section ? "page" : undefined}
                    className={cn(
                      "flex h-9 items-center rounded-md px-3 text-sm transition-[background-color,color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                      s.id === section
                        ? "bg-secondary font-medium text-foreground"
                        : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
                    )}
                  >
                    {t(s.label)}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <div className="flex min-w-0 flex-col gap-6">
            <Section
              section={section}
              perms={perms}
              email={me.email}
              presentations={me.features?.presentations ?? false}
              webSearch={me.features?.web_search ?? false}
            />
          </div>
        </div>
      )}
    </div>
  )
}
function Section({
  section,
  perms,
  email,
  presentations,
  webSearch,
}: {
  section: SettingsSection
  perms: readonly string[]
  email: string
  presentations: boolean
  webSearch: boolean
}) {
  const { t } = useTranslation()
  const history = route.useSearch()
  const navigate = route.useNavigate()
  const allowed = (perm: Perm) => perms.includes(perm)
  const links = SETTINGS.filter((e) => e.section === section && e.to && visibleTo(e, perms))
  let body: ReactNode = null
  if (section === "assistants")
    body = (
      <>
        <p className="max-w-3xl text-sm text-muted-foreground">
          {t(
            "Bu ayarlar kurumundaki bütün asistanlar için geçerli: her asistana eklenen kurum talimatı, yayın ve dört göz kuralları, sohbetteki genel asistan, bekleme ifadeleri."
          )}
        </p>
        <div className="grid items-start gap-4 xl:grid-cols-2">
          <Anchor id="org-instructions">
            <AgentInstructionsSettings />
          </Anchor>
          <Anchor id="publish-rules">
            <PublishRulesSettings />
          </Anchor>
        </div>
        <Anchor id="general-assistant">
          <GeneralAssistantSettings
            canEdit={allowed("studio.assistants.manage")}
            webSearchInstalled={webSearch}
            presentationsInstalled={presentations}
            canManagePresentations={allowed("docgen.templates.manage")}
          />
        </Anchor>
        <Anchor id="wait-phrases">
          <WaitPhrasesSettings canEdit={allowed("studio.assistants.manage")} />
        </Anchor>
      </>
    )
  else if (section === "tasks")
    body = (
      <>
        <Anchor id="full-autonomy">
          <TaskOrg canToggle={allowed("harness.tasks.full_autonomy")} canStop={allowed("harness.tasks.autonomy")} />
        </Anchor>
        <Anchor id="task-limits">
          <TaskLimits />
        </Anchor>
      </>
    )
  else if (section === "memory")
    body = (
      <Anchor id="my-memory">
        <MyMemorySection />
      </Anchor>
    )
  else if (section === "roles" && allowed("platform.roles.view"))
    body = (
      <Anchor id="tenant-roles">
        <RolesPanel actorPerms={perms} actorEmail={email} />
      </Anchor>
    )
  else if (section === "access-history" && allowed("platform.roles.view"))
    body = (
      <Anchor id="tenant-access-history">
        <AccessHistoryPanel
          filters={{
            user: history.historyUser,
            role: history.historyRole,
            group: history.historyGroup,
            since: history.historySince,
          }}
          onFilters={(f) =>
            void navigate({
              search: (s) => ({
                ...s,
                historyUser: f.user,
                historyRole: f.role,
                historyGroup: f.group,
                historySince: f.since,
              }),
              replace: true,
            })
          }
        />
      </Anchor>
    )
  else if (section === "groups" && allowed("platform.users.view"))
    body = (
      <Anchor id="tenant-groups">
        <GroupsPanel actorPerms={perms} actorEmail={email} />
      </Anchor>
    )
  else if (section === "org")
    body = (
      <>
        {allowed("platform.settings.manage") && (
          <>
            <Anchor id="tenant-timezone">
              <TimezoneSettings />
            </Anchor>
            <Anchor id="image-input">
              <ImageInputSwitch canEdit />
            </Anchor>
          </>
        )}
        {allowed("platform.sso.view") && (
          <Anchor id="enterprise-login" className="flex flex-col gap-4">
            <div>
              <h2 className="text-lg font-semibold">{t("Kurumsal giriş (SSO)")}</h2>
              <p className="text-sm text-muted-foreground">
                {t("Çalışanların Entra ID, AD FS, Google Workspace ya da Okta hesabıyla girsin.")}
              </p>
            </div>
            <SsoWizard isOwner={allowed("platform.sso.manage")} />
          </Anchor>
        )}
        {allowed("docgen.templates.manage") && (
          <Anchor id="presentation-templates">
            <PresentationTemplatesPanel installed={presentations} canEdit={allowed("docgen.templates.manage")} />
          </Anchor>
        )}
      </>
    )
  return (
    <>
      {body}
      {links.length > 0 && (
        <ul className="grid gap-3 sm:grid-cols-2" aria-label={t("İlgili sayfalar")}>
          {links.map((e) => (
            <li key={e.id} id={e.id}>
              <SettingLink entry={e} />
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
/** Dizindeki kimlik: arama sonucundan gelince kayılır ve kısa süre vurgulanır (data-highlight). */
function Anchor({ id, className, children }: { id: string; className?: string; children: ReactNode }) {
  return (
    <div id={id} className={cn("scroll-mt-20", className)}>
      {children}
    </div>
  )
}
function SettingLink({ entry }: { entry: SettingEntry }) {
  const { t } = useTranslation()
  if (!entry.to) return null
  return (
    <Link
      to={entry.to}
      className="flex items-center justify-between gap-3 rounded-xl border bg-card p-4 shadow-xs transition-[background-color] duration-150 outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{t(entry.title)}</span>
        <span className="text-xs text-muted-foreground">{t(entry.description)}</span>
      </span>
      <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
    </Link>
  )
}
function SearchResults({
  query,
  results,
  onOpen,
}: {
  query: string
  results: SettingEntry[]
  onOpen: (e: SettingEntry) => void
}) {
  const { t } = useTranslation()
  if (results.length === 0)
    return (
      <EmptyState
        description={t(
          "“{{query}}” için ayar bulunamadı. Başka bir sözcük dene: KVKK, SSO, tarayıcı, görev, anahtar.",
          {
            query,
          }
        )}
      />
    )
  const label = (id: SettingsArea) =>
    id === "guard" ? AREA_LABELS.guard : (SETTINGS_SECTIONS.find((s) => s.id === id)?.label ?? id)
  return (
    <ul className="flex max-w-3xl flex-col divide-y rounded-xl border bg-card" aria-label={t("Arama sonuçları")}>
      {results.map((e) => (
        <li key={e.id}>
          {e.to ? (
            <Link
              to={e.to}
              hash={e.to === "/guardrails" ? e.id : undefined}
              className="flex items-center justify-between gap-3 p-4 outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ResultText entry={e} section={t(label(e.section))} />
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => onOpen(e)}
              className="flex w-full items-center justify-between gap-3 p-4 text-left outline-none hover:bg-accent/50 focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ResultText entry={e} section={t(label(e.section))} />
            </button>
          )}
        </li>
      ))}
    </ul>
  )
}
function ResultText({ entry, section }: { entry: SettingEntry; section: string }) {
  const { t } = useTranslation()
  return (
    <>
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{t(entry.title)}</span>
        <span className="text-xs text-muted-foreground">
          {section} · {t(entry.description)}
        </span>
      </span>
      <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
    </>
  )
}
