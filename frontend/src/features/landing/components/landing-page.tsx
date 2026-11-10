import { CastleIcon, LockIcon, ShieldCheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { BulutparkLogo } from "@/components/shared/bulutpark-logo"
import { CodeBlock } from "@/components/shared/code-block"
import { LanguageSwitcher } from "@/components/shared/language-switcher"
import { Button } from "@/components/ui/button"
import { loginUrl } from "@/lib/auth-urls"
import { PUBLIC_API_URL } from "@/lib/config"
import { Hero } from "./hero/hero"
import "./hero/landing.css"
import { FAQ, NAV, SECURITY, SOLUTIONS } from "./landing-page/content"
import { PlatformSection, PromisesSection } from "./landing-page/platform-sections"
import { SolutionsSection } from "./landing-page/solutions-section"
import { AgentsSection, CatalogSection, ModelHubSection, ServicesSection } from "./landing-page/product-sections"
import { SectionHead } from "./landing-page/section-head"

/** Örnekteki API adresi: yerel kurulumda localhost yerine üretim adresi gösterilir. */
const API_URL = /localhost/.test(PUBLIC_API_URL) ? "https://hisarapi.bulutpark.cloud/v1" : PUBLIC_API_URL

/** Herkese açık karşılama (docs/10 › Landing; Ürün Manifestosu ve İş Planı, Ekim 2026; yeni tasarım ADR-090): hero
 * (katmanlı levha yığını ve Türkiye), sektörler, vizyon ve üç söz, platform, servisler (yol haritasındakiler "Yakında"),
 * Model Hub, agent'lar, araç kataloğu, kod, hazır çözümler, güvenlik, SSS. Sayfa her zaman koyu tema (.landing-theme). */
export function LandingPage({ next }: { next: string }) {
  const { t } = useTranslation()
  const signup = loginUrl(next, true)
  const login = loginUrl(next)
  const snippet = `import os

from openai import OpenAI

client = OpenAI(base_url="${API_URL}", api_key=os.environ["HISAR_API_KEY"])

reply = client.chat.completions.create(
    model="assistant:ik-asistani",
    messages=[{"role": "user", "content": ${JSON.stringify(t("Yıllık izin kaç gün?"))}}],
    stream=True,
)`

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
            <span className="flex size-9 items-center justify-center rounded-[10px] bg-linear-140 from-primary to-[#3b7bff] text-primary-foreground shadow-[0_6px_24px_-4px_rgb(16_91_255/0.7)]">
              <CastleIcon aria-hidden className="size-5" />
            </span>
            <span className="text-[19px] font-semibold tracking-tight text-[#e9eaf0]">Hisar</span>
            <span aria-hidden className="hidden h-4 w-px bg-white/20 sm:block" />
            <BulutparkLogo className="hidden h-2.5 w-auto text-foreground/60 sm:block" />
          </a>
          <nav aria-label={t("Sayfa bölümleri")} className="ml-auto hidden items-center gap-1 xl:flex">
            {NAV.map((n) => (
              <a
                key={n.href}
                href={n.href}
                className="rounded-md px-3 py-2 text-[14.5px] whitespace-nowrap text-[#b4b7c4] transition-[color] duration-150 outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                {t(n.label)}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <LanguageSwitcher />
            <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
              <a href={login}>{t("Oturum aç")}</a>
            </Button>
            <a
              href={signup}
              className="lp-glass inline-flex h-10 items-center rounded-full px-5 text-sm font-medium transition-[background-color] duration-150 outline-none hover:bg-white/10 focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {t("Başvur")}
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

        <PromisesSection />
        <PlatformSection />
        <ServicesSection />
        <ModelHubSection />
        <AgentsSection />
        <CatalogSection />

        {/* Kod */}
        <section aria-labelledby="code-title" className="border-t">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:items-center lg:py-20">
            <SectionHead
              eyebrow={t("Geliştiriciler için")}
              id="code-title"
              title={t("Mevcut kodun değişmeden çalışır")}
              body={t(
                "OpenAI SDK'n olduğu gibi kalır; adresi ve anahtarı değiştir, model adına asistanını yaz. Cevap yazıldıkça akar, son parçada kaynaklar gelir."
              )}
            />
            <div className="min-w-0 rounded-xl border bg-card p-3 shadow-md">
              <CodeBlock code={snippet} label="Python" />
            </div>
          </div>
        </section>

        <SolutionsSection />

        {/* Güvenlik */}
        <section id="security" aria-labelledby="security-title" className="scroll-mt-20 border-t">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-20">
            <div className="flex flex-col gap-10 rounded-2xl bg-foreground p-6 text-background sm:p-10 dark:border dark:border-primary/30 dark:bg-primary/10 dark:text-foreground">
              <h2
                id="security-title"
                className="flex items-center gap-2 font-mono text-[11px] font-medium tracking-widest text-background/70 uppercase dark:text-primary"
              >
                <LockIcon aria-hidden className="size-3.5" /> {t("Güvenlik ve KVKK")}
              </h2>
              <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
                {SECURITY.map((s) => (
                  <li key={s.title} className="flex flex-col gap-2">
                    <s.icon aria-hidden className="size-5 text-background/80 dark:text-primary" />
                    <h3 className="text-[15px] font-semibold">{t(s.title)}</h3>
                    <p className="text-sm text-background/70 dark:text-muted-foreground">{t(s.body)}</p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* SSS */}
        <section id="faq" aria-labelledby="faq-title" className="scroll-mt-20 border-t bg-secondary/30">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] lg:py-20">
            <SectionHead eyebrow={t("SSS")} id="faq-title" title={t("Sık sorulanlar")} />
            <div className="flex flex-col divide-y rounded-xl border bg-card shadow-xs">
              {FAQ.map((f) => (
                <details key={f.q} className="group px-5 py-4">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-sm text-[15px] font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
                    {t(f.q)}
                    <span
                      aria-hidden
                      className="text-xl leading-none text-muted-foreground transition-[rotate] duration-150 group-open:rotate-45"
                    >
                      +
                    </span>
                  </summary>
                  <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{t(f.a)}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        {/* Son çağrı */}
        <section aria-labelledby="last-title" className="border-t">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-4 py-16 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:py-20">
            <div className="flex flex-col gap-2">
              <h2 id="last-title" className="text-2xl font-semibold sm:text-3xl">
                {t("Aylar değil, günler içinde devrede")}
              </h2>
              <p className="text-muted-foreground">{t("Pilot başvurun onaylanınca ilk asistanın aynı gün hazır.")}</p>
            </div>
            <Button asChild size="lg" className="h-11 px-6 text-[15px]">
              <a href={signup}>{t("Kurumunu başvur")}</a>
            </Button>
          </div>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-8 text-[13px] text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <span className="flex items-center gap-2">
            <CastleIcon aria-hidden className="size-4 text-primary" /> Hisar ·{" "}
            {t("Silikondan otonom agent'a, Türkiye'de")}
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
