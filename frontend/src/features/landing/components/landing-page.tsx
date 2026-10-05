import {
  AppWindowIcon,
  BarChart3Icon,
  BotIcon,
  CastleIcon,
  CheckIcon,
  CpuIcon,
  DatabaseIcon,
  EyeOffIcon,
  KeyRoundIcon,
  LibraryIcon,
  LockIcon,
  PlugIcon,
  ServerIcon,
  ShieldCheckIcon,
  ZapIcon,
  type LucideIcon,
} from "lucide-react"
import { Trans, useTranslation } from "react-i18next"

import { CodeBlock } from "@/components/shared/code-block"
import { LanguageSwitcher } from "@/components/shared/language-switcher"
import { ThemeToggle } from "@/components/shared/theme-toggle"
import { Button } from "@/components/ui/button"
import { loginUrl } from "@/lib/auth-urls"
import { PUBLIC_API_URL } from "@/lib/config"
import { k } from "@/lib/i18n"
import { FortressDiagram } from "./fortress-diagram"

const NAV = [
  { href: "#ozellikler", label: k("Özellikler") },
  { href: "#nasil", label: k("Nasıl çalışır") },
  { href: "#guvenlik", label: k("Güvenlik") },
  { href: "#sss", label: k("SSS") },
] as const

const FEATURES: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: CpuIcon,
    title: k("OpenAI uyumlu model API'si"),
    body: k("Güçlü ve hızlı modeller kendi GPU'larımızda. Var olan kodun base_url değişikliğiyle çalışır."),
  },
  {
    icon: LibraryIcon,
    title: k("Dokümanlarınla RAG"),
    body: k("PDF, Word, Excel, PowerPoint. Anlamsal ve kelime araması birlikte; her cevap kaynak numarasıyla."),
  },
  {
    icon: BotIcon,
    title: k("Hazır asistanlar"),
    body: k(
      "Katalogdan şablon seç, adım adım özelleştir: bilgi tabanı, araçlar, skill'ler, talimat. Playground'da dene."
    ),
  },
  {
    icon: PlugIcon,
    title: k("Sistemlerine bağlan (MCP)"),
    body: k("İK, ERP, Jira gibi sistemlerden canlı veri. Yalnızca okuma araçları, her bağlantı onaylı."),
  },
  {
    icon: ShieldCheckIcon,
    title: k("KVKK koruması"),
    body: k("TCKN, IBAN, telefon, e-posta modele ulaşmadan maskelenir; kendi gizli kelime ve kalıplarını ekle."),
  },
  {
    icon: AppWindowIcon,
    title: k("Uygulamana göm"),
    body: k(
      "İK ya da ERP sayfana tek satır SDK ile. Anahtar tarayıcıya inmez, pencere yalnızca izinli adreslerde açılır."
    ),
  },
  {
    icon: BarChart3Icon,
    title: k("Kullanım ve maliyet"),
    body: k("Kurum bazında istek, token ve harcama; asistan ve anahtar kırılımı, ısı haritası, CSV."),
  },
  {
    icon: ZapIcon,
    title: k("Yazıldıkça gelen cevap"),
    body: k("Cevap kelime kelime akar; asistanın hangi adımda olduğu görünür. Uzun cevapta bekleme yok."),
  },
]

const HIGHLIGHTS = [k("Modeller kendi GPU'larımızda"), k("Kişisel veri maskeleme"), k("Kaynak numaralı cevap")]

const STEPS = [
  { title: k("Başvur"), body: k("Hesap aç, kurum adını yaz. Pilot dönemde başvurular elle onaylanır.") },
  { title: k("Dokümanını yükle"), body: k("Koleksiyon oluştur, dosyaları sürükle. İşlenince aranabilir olur.") },
  { title: k("Asistanını kur"), body: k("Şablondan başla, bilgi tabanını ve sistemlerini bağla, Playground'da dene.") },
  { title: k("Uygulamana bağla"), body: k("API anahtarı al ya da asistanı İK, ERP sayfana göm.") },
]

const SECURITY: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: ServerIcon,
    title: k("Veri binadan çıkmaz"),
    body: k(
      "Modeller, arama dizini ve dokümanlar aynı veri merkezinde. Hiçbir istek yurt dışındaki bir servise gitmez."
    ),
  },
  {
    icon: DatabaseIcon,
    title: k("Kurumlar birbirini göremez"),
    body: k("Her sorgu kurum filtreli; veritabanında satır düzeyinde güvenlik ikinci kilit olarak açık."),
  },
  {
    icon: EyeOffIcon,
    title: k("İçerik kaydedilmez"),
    body: k("Sorular, cevaplar ve araç çıktıları loglara yazılmaz; izleme yalnızca süre, token ve hata görür."),
  },
  {
    icon: KeyRoundIcon,
    title: k("Yetki bağlamayla gelir"),
    body: k("Asistan yalnızca bağlandığı koleksiyonları görür; yazma yapan araçlar kapalı, dış bağlantılar onaylı."),
  },
]

const FAQ = [
  {
    q: k("Verilerimiz nerede tutuluyor?"),
    a: k(
      "Türkiye'deki veri merkezimizde: dokümanlar S3 uyumlu nesne deposunda, arama dizini vektör veritabanında, modeller kendi GPU sunucularımızda. Bulut bir yapay zekâ servisine istek gitmez."
    ),
  },
  {
    q: k("OpenAI ile çalışan uygulamamız değişmeden çalışır mı?"),
    a: k(
      "Evet. API OpenAI uyumlu; SDK'nda adres ve anahtarı değiştirmen yeter. Model adı olarak portaldaki model listesinde gördüğün ad ya da kendi asistanın (assistant:<ad>) kullanılır."
    ),
  },
  {
    q: k("Kişisel veriler modele gider mi?"),
    a: k(
      "Koruma kurallarını açtığında TCKN, IBAN, telefon, e-posta gibi veriler modele ulaşmadan maskelenir ya da istek engellenir. Kuralları ve kendi gizli ifadelerini portaldan yönetirsin."
    ),
  },
  {
    q: k("Asistan uydurursa ne olur?"),
    a: k(
      "Asistan önce dokümanlarında arar ve her iddiaya kaynak numarası koyar. Dayanak bulamazsa cevap uydurmak yerine bulamadığını söyler."
    ),
  },
  {
    q: k("Kendi sistemlerimize bağlanabilir mi?"),
    a: k(
      "MCP ile İK, ERP, Jira gibi sistemlerine bağlanabilir. Her bağlantı operatör onayından geçer, yalnızca okuma yapan araçlar açılabilir; bulut servislerde verinin dışarı çıkacağı açıkça belirtilir."
    ),
  },
  {
    q: k("Nasıl başlarım?"),
    a: k(
      "Hesap oluştur, kurumunu başvur. Pilot dönemde başvurular elle onaylanır; onaylanınca e-posta alırsın ve ilk koleksiyonunu birkaç dakikada kurarsın."
    ),
  },
]

/** Herkese açık karşılama (docs/10 › Landing, 1.10.9): ne olduğu, nasıl çalıştığı, güvenlik, başlangıç. */
export function LandingPage({ next }: { next: string }) {
  const { t } = useTranslation()
  const signup = loginUrl(next, true)
  const login = loginUrl(next)
  const snippet = `import os

from openai import OpenAI

client = OpenAI(base_url="${PUBLIC_API_URL}", api_key=os.environ["HISAR_API_KEY"])

reply = client.chat.completions.create(
    model="assistant:ik-asistani",
    messages=[{"role": "user", "content": ${JSON.stringify(t("Yıllık izin kaç gün?"))}}],
    stream=True,
)`

  return (
    <div className="flex min-h-svh flex-col bg-background">
      <a
        href="#icerik"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        {t("İçeriğe atla")}
      </a>
      <header className="sticky top-0 z-30 border-b bg-background/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-6 px-4 sm:px-6">
          <a
            href="#icerik"
            className="flex items-center gap-2.5 rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <span className="flex size-8 items-center justify-center rounded-md bg-primary text-primary-foreground shadow-md">
              <CastleIcon aria-hidden className="size-4.5" />
            </span>
            <span className="text-[15px] font-semibold">Hisar</span>
          </a>
          <nav aria-label={t("Sayfa bölümleri")} className="hidden items-center gap-1 md:flex">
            {NAV.map((n) => (
              <a
                key={n.href}
                href={n.href}
                className="rounded-md px-3 py-2 text-sm text-muted-foreground transition-[color] duration-150 outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                {t(n.label)}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <LanguageSwitcher />
            <ThemeToggle />
            <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
              <a href={login}>{t("Oturum aç")}</a>
            </Button>
            <Button asChild size="sm">
              <a href={signup}>{t("Başvur")}</a>
            </Button>
          </div>
        </div>
      </header>

      <main id="icerik" tabIndex={-1} className="flex flex-col outline-none">
        {/* Hero */}
        <section aria-labelledby="hero-baslik" className="relative overflow-hidden">
          <div
            aria-hidden
            className="pointer-events-none absolute -top-40 left-1/2 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-primary/15 blur-3xl"
          />
          <div className="relative mx-auto grid max-w-6xl gap-10 px-4 pt-14 pb-16 sm:px-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] lg:items-center lg:pt-20 lg:pb-24">
            <div className="flex flex-col gap-6">
              <span className="w-fit rounded-full border bg-card/70 px-3 py-1 font-mono text-[11px] font-medium tracking-widest text-muted-foreground uppercase">
                {t("KVKK · Türkiye'de barındırılır")}
              </span>
              <h1
                id="hero-baslik"
                className="text-[40px] leading-[1.08] font-bold tracking-tight text-balance sm:text-5xl lg:text-[58px]"
              >
                <Trans
                  i18nKey="Yapay zekâ asistanların, <hl>verin binadan çıkmadan.</hl>"
                  components={{ hl: <span className="text-primary" /> }}
                />
              </h1>
              <p className="max-w-xl text-[17px] leading-relaxed text-muted-foreground">
                {t(
                  "Hisar; modelleri, dokümanlarını ve asistanlarını kendi veri merkezimizde çalıştırır. Dokümanını yükle, asistanını kur, İK ya da ERP uygulamana göm — OpenAI uyumlu API ile."
                )}
              </p>
              <div className="flex flex-col gap-3 sm:flex-row">
                <Button asChild size="lg" className="h-11 px-6 text-[15px]">
                  <a href={signup}>{t("Hesap oluştur")}</a>
                </Button>
                <Button asChild size="lg" variant="outline" className="h-11 px-6 text-[15px]">
                  <a href={login}>{t("Giriş yap")}</a>
                </Button>
              </div>
              <p className="text-[13px] text-muted-foreground">
                {t("Bir kurumdan davet aldıysan e-postadaki bağlantıyı kullan; ayrıca başvuru gerekmez.")}
              </p>
              <ul className="flex flex-wrap gap-x-5 gap-y-2 text-[13px]" aria-label={t("Öne çıkanlar")}>
                {HIGHLIGHTS.map((h) => (
                  <li key={h} className="flex items-center gap-1.5">
                    <CheckIcon aria-hidden className="size-4 text-primary" /> {t(h)}
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-2xl border bg-card/60 p-3 shadow-lg backdrop-blur-sm sm:p-5">
              <FortressDiagram />
            </div>
          </div>
        </section>

        {/* Özellikler */}
        <section id="ozellikler" aria-labelledby="ozellikler-baslik" className="scroll-mt-20 border-t bg-secondary/30">
          <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
            <SectionHead
              eyebrow={t("Platform")}
              id="ozellikler-baslik"
              title={t("Model, veri ve ajan aynı surların içinde")}
              body={t(
                "Kurumsal yapay zekâ için gereken her katman tek yerde ve birbirine bağlı: tek anahtar, tek adres, tek fatura."
              )}
            />
            <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {FEATURES.map((f) => (
                <li key={f.title} className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
                  <span className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <f.icon aria-hidden className="size-5" />
                  </span>
                  <h3 className="text-[15px] font-semibold">{t(f.title)}</h3>
                  <p className="text-sm text-muted-foreground">{t(f.body)}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Kod */}
        <section aria-labelledby="kod-baslik" className="border-t">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:items-center lg:py-20">
            <SectionHead
              eyebrow={t("Geliştiriciler için")}
              id="kod-baslik"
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

        {/* Nasıl çalışır */}
        <section id="nasil" aria-labelledby="nasil-baslik" className="scroll-mt-20 border-t bg-secondary/30">
          <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
            <SectionHead eyebrow={t("Başlangıç")} id="nasil-baslik" title={t("Dört adımda çalışan asistan")} />
            <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((s, i) => (
                <li key={s.title} className="relative flex flex-col gap-2 rounded-xl border bg-card p-5 shadow-xs">
                  <span className="flex size-8 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground tabular-nums">
                    {i + 1}
                  </span>
                  <h3 className="mt-1 text-[15px] font-semibold">{t(s.title)}</h3>
                  <p className="text-sm text-muted-foreground">{t(s.body)}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Güvenlik */}
        <section id="guvenlik" aria-labelledby="guvenlik-baslik" className="scroll-mt-20 border-t">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-20">
            <div className="flex flex-col gap-10 rounded-2xl bg-foreground p-6 text-background sm:p-10 dark:border dark:border-primary/30 dark:bg-primary/10 dark:text-foreground">
              <div className="flex flex-col gap-3">
                <span className="flex items-center gap-2 font-mono text-[11px] font-medium tracking-widest text-background/70 uppercase dark:text-primary">
                  <LockIcon aria-hidden className="size-3.5" /> {t("Güvenlik ve KVKK")}
                </span>
                <h2 id="guvenlik-baslik" className="max-w-2xl text-2xl font-semibold text-balance sm:text-3xl">
                  {t("Satılan şey ucuz token değil; verinin binadan çıkmaması.")}
                </h2>
              </div>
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
        <section id="sss" aria-labelledby="sss-baslik" className="scroll-mt-20 border-t bg-secondary/30">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] lg:py-20">
            <SectionHead eyebrow={t("SSS")} id="sss-baslik" title={t("Sık sorulanlar")} />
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
        <section aria-labelledby="son-baslik" className="border-t">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-4 py-16 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:py-20">
            <div className="flex flex-col gap-2">
              <h2 id="son-baslik" className="text-2xl font-semibold sm:text-3xl">
                {t("İlk asistanını bugün kur")}
              </h2>
              <p className="text-muted-foreground">
                {t("Başvurun onaylanınca dakikalar içinde ilk koleksiyonun hazır.")}
              </p>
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
            {t("Model, veri ve ajan aynı surların içinde")}
          </span>
          <span className="flex items-center gap-1.5">
            <ShieldCheckIcon aria-hidden className="size-4 text-success" /> {t("Verin bu veri merkezinden çıkmaz")}
          </span>
        </div>
      </footer>
    </div>
  )
}

function SectionHead({ eyebrow, id, title, body }: { eyebrow: string; id: string; title: string; body?: string }) {
  return (
    <div className="flex max-w-2xl flex-col gap-3">
      <span className="font-mono text-[11px] font-medium tracking-widest text-primary uppercase">{eyebrow}</span>
      <h2 id={id} className="text-2xl font-semibold text-balance sm:text-3xl">
        {title}
      </h2>
      {body && <p className="text-[15px] leading-relaxed text-muted-foreground">{body}</p>}
    </div>
  )
}
