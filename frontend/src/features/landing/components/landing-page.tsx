import { ShieldCheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { BulutparkLogo } from "@/components/shared/bulutpark-logo"
import { LanguageSwitcher } from "@/components/shared/language-switcher"
import { loginPageHref, loginUrl } from "@/lib/auth-urls"
import { FabreonMark } from "@/components/shared/fabreon-mark"
import { Hero } from "./hero/hero"
import "@/brand-theme.css"
import "./hero/landing.css"
import "./hero/hero-tones.css"
import { NAV, SOLUTIONS } from "@/features/landing/content"
import { CatalogSection, DevelopersSection } from "@/features/landing/components/sections/catalog-developers-sections"
import { AgentsSection } from "@/features/landing/components/sections/agents-section"
import { ModelHubSection } from "@/features/landing/components/sections/model-hub-section"
import { ServicesSection } from "@/features/landing/components/sections/services-sections"
import "./sections/sections.css"
import "./sections/tones.css"
import { ClosingSection, FaqSection } from "@/features/landing/components/sections/trust-sections"
import { SolutionsSection } from "@/features/landing/components/sections/solutions-section"
import { SecuritySection } from "@/features/landing/components/sections/security-section"
import { PlatformSection, VisionSection } from "@/features/landing/components/sections/vision-platform-sections"

/** Herkese açık karşılama (docs/10 › Landing; Ürün Manifestosu ve İş Planı, Ekim 2026; yeni tasarım ADR-090): hero
 * (katmanlı levha yığını ve Türkiye), sektörler, ardından alt bölümler (sections/): vizyon, platform, servis bento'su,
 * Model Hub ve katman yığını, agent akışı, araç kataloğu, kod, marketplace, güvenlik yörüngesi, SSS, son çağrı. Sayfa her zaman koyu tema (.landing-theme). */
export function LandingPage({ next }: { next: string }) {
  const { t } = useTranslation()
  const signup = loginUrl(next, true)
  const login = loginPageHref(next)
  return (
    <div className="dark landing-theme flex min-h-svh flex-col text-foreground">
      <a
        href="#content"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        {t("İçeriğe atla")}
      </a>
      <header className="sticky top-0 z-30 border-b border-white/5 bg-background/75 backdrop-blur-md">
        <div className="mx-auto flex h-[72px] max-w-[1320px] items-center gap-3 px-4 sm:gap-6 sm:px-8 lg:px-14">
          <a
            href="#content"
            className="flex shrink-0 items-center gap-2 rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50 sm:gap-2.5"
          >
            <FabreonMark size={36} className="lp-mark-glow" />
            <span className="text-[19px] font-semibold tracking-[-0.025em] text-(--lp-ink-1)">Fabreon</span>
            <span aria-hidden className="hidden h-4 w-px bg-white/20 sm:block" />
            <BulutparkLogo className="hidden h-2.5 w-auto text-foreground/60 sm:block" />
          </a>
          <nav aria-label={t("Sayfa bölümleri")} className="ml-auto hidden items-center gap-1 xl:flex">
            {NAV.map((n) => (
              <a
                key={n.href}
                href={n.href}
                className="rounded-md px-3 py-2 text-[14.5px] whitespace-nowrap text-(--lp-ink-5) transition-[color] duration-150 outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                {t(n.label)}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <LanguageSwitcher />
            <a
              href={login}
              className="hidden h-10 items-center rounded-full px-4 text-sm font-medium text-(--lp-ink-3) transition-[color] duration-150 outline-none hover:text-(--lp-label) focus-visible:ring-3 focus-visible:ring-ring/50 sm:inline-flex"
            >
              {t("Oturum aç")}
            </a>
            <a href={signup} className="lp-cta h-10 px-5 text-sm">
              {t("Başla")}
            </a>
          </div>
        </div>
      </header>

      <main id="content" tabIndex={-1} className="flex flex-col outline-none">
        <Hero signup={signup} />
        <ul
          aria-label={t("Sektörler")}
          className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-center gap-x-6 gap-y-3 px-4 pb-12 text-sm text-subtle sm:gap-x-10"
        >
          <li className="text-muted-foreground">{t("Kurumlar için, sektöre hazır:")}</li>
          {SOLUTIONS.map((s) => (
            <li key={s.sector}>{t(s.sector)}</li>
          ))}
        </ul>

        <VisionSection />
        <PlatformSection />
        <ServicesSection />
        <ModelHubSection />
        <AgentsSection />
        <CatalogSection />
        <DevelopersSection />
        <SolutionsSection />
        <SecuritySection />
        <FaqSection />
        <ClosingSection signup={signup} />
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-8 text-label text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <span className="flex items-center gap-2">
            <FabreonMark size={16} /> Fabreon · {t("Silikondan otonom agent'a, Türkiye'de")}
          </span>
          <span className="flex items-center gap-1.5">
            <ShieldCheckIcon aria-hidden className="size-4 text-success" /> {t("Verin bu veri merkezinden çıkmaz")}
          </span>
          <span className="flex items-center gap-2">
            {t("Powered by")}
            <BulutparkLogo className="h-3 w-auto text-foreground/80" />
          </span>
        </div>
      </footer>
    </div>
  )
}
