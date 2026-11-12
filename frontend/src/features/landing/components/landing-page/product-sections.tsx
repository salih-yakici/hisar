/** Karşılama: servisler (yapı taşları), Model Hub, agent'lar ve araç kataloğu. Yol haritasındakiler "Yakında". */
import { cn } from "cn"
import { ArrowRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AvailabilityBadge } from "./availability"
import { AGENT_POINTS, CATALOG, LEVERAGE, MODEL_MODES, MODEL_SHELF, SERVICES, TEMPLATES } from "./content"
import { SectionHead } from "./section-head"

export function ServicesSection() {
  const { t } = useTranslation()
  return (
    <section id="services" aria-labelledby="services-title" className="scroll-mt-20 border-t">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <SectionHead
          eyebrow={t("Yapı taşları")}
          id="services-title"
          title={t("İhtiyacınız olan servisi seçin, hemen kullanın")}
          body={t("Her yapı taşı tek başına çalışır, birlikte daha güçlüdür: tek anahtar, tek adres, tek fatura.")}
        />
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {SERVICES.map((s) => (
            <li
              key={s.title}
              className={cn(
                "flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs",
                s.soon && "border-dashed bg-card/60"
              )}
            >
              <div className="flex items-start justify-between gap-2">
                <span
                  className={cn(
                    "flex size-10 items-center justify-center rounded-lg",
                    s.soon ? "bg-secondary text-muted-foreground" : "bg-primary/10 text-primary"
                  )}
                >
                  <s.icon aria-hidden className="size-5" />
                </span>
                <AvailabilityBadge soon={s.soon} onRequest={s.onRequest} />
              </div>
              <h3 className="text-[15px] font-semibold">{t(s.title)}</h3>
              <p className="text-sm text-muted-foreground">{t(s.body)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

export function ModelHubSection() {
  const { t } = useTranslation()
  return (
    <section id="models" aria-labelledby="model-title" className="scroll-mt-20 border-t bg-secondary/30">
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-20">
        <div className="flex flex-col gap-8">
          <SectionHead
            eyebrow={t("Model Hub")}
            id="model-title"
            title={t("Bulutpark'ın GPU'su, Fabreon'un hazır modelleri")}
            body={t(
              "Bulutpark GPU altyapısını sağlar; Fabreon onu kurumun hemen kullanabileceği modellere ve servislere çevirir."
            )}
          />
          <div className="flex flex-col gap-3">
            <h3 className="text-sm font-medium">{t("Model rafı")}</h3>
            <ul className="flex flex-wrap gap-2" aria-label={t("Model rafı")}>
              {MODEL_SHELF.map((m) => (
                <li
                  key={m.name}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border bg-card px-3 py-1.5 text-sm",
                    m.soon && "border-dashed text-muted-foreground"
                  )}
                >
                  {t(m.name)}
                  <AvailabilityBadge soon={m.soon} />
                </li>
              ))}
            </ul>
            <p className="text-[13px] text-muted-foreground">
              {t(
                "Bir model rafa, lisansı uygun, Türkçede fark yaratıyor ve kurumlar istiyorsa girer. Frontier modeller varsayılan kapalıdır; kurum açarsa kişisel veri maskelenir, her çağrı kayda geçer."
              )}
            </p>
          </div>
        </div>
        <ol className="flex flex-col gap-3 self-center" aria-label={t("Kullanım şekilleri")}>
          {MODEL_MODES.map((m) => (
            <li key={m.title} className="flex flex-col gap-1.5 rounded-xl border bg-card p-5 shadow-xs">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-[15px] font-semibold">{t(m.title)}</h3>
                <AvailabilityBadge soon={m.soon} onRequest={m.onRequest} />
              </div>
              <p className="text-sm text-muted-foreground">{t(m.body)}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

export function AgentsSection() {
  const { t } = useTranslation()
  return (
    <section id="agents" aria-labelledby="agent-title" className="scroll-mt-20 border-t">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <SectionHead
          eyebrow={t("Agent Harness")}
          id="agent-title"
          title={t("Kurum kendi agent'ını tasarlar, Fabreon onunla büyür")}
          body={t("Hazır departman şablonuyla başlayın, kendi süreçlerinize göre uyarlayın.")}
        />
        <div className="grid gap-4 lg:grid-cols-3">
          {AGENT_POINTS.map((a) => (
            <div key={a.title} className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
              <span className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <a.icon aria-hidden className="size-5" />
              </span>
              <h3 className="text-[15px] font-semibold">{t(a.title)}</h3>
              <p className="text-sm text-muted-foreground">{t(a.body)}</p>
            </div>
          ))}
        </div>
        <div className="flex flex-col gap-3">
          <h3 className="text-sm font-medium">{t("Hazır asistan şablonları")}</h3>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label={t("Hazır asistan şablonları")}>
            {TEMPLATES.map((s) => (
              <li
                key={s.name}
                className={cn(
                  "flex flex-col gap-1 rounded-xl border bg-card p-4 shadow-xs",
                  s.soon && "border-dashed bg-card/60"
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] tracking-widest text-muted-foreground uppercase">
                    {t(s.dept)}
                  </span>
                  <AvailabilityBadge soon={s.soon} />
                </div>
                <span className="text-[15px] font-semibold">{t(s.name)}</span>
              </li>
            ))}
          </ul>
        </div>
        <ol className="grid gap-3 rounded-xl border bg-secondary/40 p-5 sm:grid-cols-2 lg:grid-cols-4">
          {LEVERAGE.map((l, i) => (
            <li key={l.title} className="flex gap-3">
              <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground tabular-nums">
                {i + 1}
              </span>
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="flex items-center gap-1.5 text-sm font-semibold">
                  {t(l.title)}
                  {i < LEVERAGE.length - 1 && (
                    <ArrowRightIcon aria-hidden className="hidden size-3.5 text-muted-foreground lg:block" />
                  )}
                </span>
                <span className="text-[13px] text-muted-foreground">{t(l.body)}</span>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

export function CatalogSection() {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="catalog-title" className="border-t bg-secondary/30">
      <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
        <div className="flex flex-col gap-3">
          <AvailabilityBadge soon className="self-start" />
          <SectionHead
            eyebrow={t("Araç kataloğu")}
            id="catalog-title"
            title={t("Hazır açık kaynak araçlar, Fabreon'un modelleriyle")}
            body={t(
              "Her araç Fabreon'un modellerine, kotasına ve faturasına bağlı gelir; kataloğa lisans onayından geçerek girer."
            )}
          />
        </div>
        <div className="grid gap-4 lg:grid-cols-3">
          {CATALOG.map((c) => (
            <div key={c.tier} className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
              <div className="flex flex-col gap-0.5">
                <h3 className="text-[15px] font-semibold">{t(c.tier)}</h3>
                <span className="text-[13px] text-muted-foreground">{t(c.note)}</span>
              </div>
              <ul className="flex flex-col gap-3">
                {c.groups.map((g) => (
                  <li key={g.title} className="flex flex-col gap-0.5">
                    <span className="text-sm font-medium">{t(g.title)}</span>
                    <span className="text-[13px] text-muted-foreground" translate="no">
                      {g.tools}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
