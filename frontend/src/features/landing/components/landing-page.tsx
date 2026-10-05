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

import { CodeBlock } from "@/components/shared/code-block"
import { ThemeToggle } from "@/components/shared/theme-toggle"
import { Button } from "@/components/ui/button"
import { loginUrl } from "@/lib/auth-urls"
import { PUBLIC_API_URL } from "@/lib/config"
import { FortressDiagram } from "./fortress-diagram"

const NAV = [
  { href: "#ozellikler", label: "Özellikler" },
  { href: "#nasil", label: "Nasıl çalışır" },
  { href: "#guvenlik", label: "Güvenlik" },
  { href: "#sss", label: "SSS" },
] as const

const FEATURES: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: CpuIcon,
    title: "OpenAI uyumlu model API'si",
    body: "Güçlü ve hızlı modeller kendi GPU'larımızda. Var olan kodun base_url değişikliğiyle çalışır.",
  },
  {
    icon: LibraryIcon,
    title: "Dokümanlarınla RAG",
    body: "PDF, Word, Excel, PowerPoint. Anlamsal ve kelime araması birlikte; her cevap kaynak numarasıyla.",
  },
  {
    icon: BotIcon,
    title: "Hazır asistanlar",
    body: "Katalogdan şablon seç, adım adım özelleştir: bilgi tabanı, araçlar, skill'ler, talimat. Playground'da dene.",
  },
  {
    icon: PlugIcon,
    title: "Sistemlerine bağlan (MCP)",
    body: "İK, ERP, Jira gibi sistemlerden canlı veri. Yalnızca okuma araçları, her bağlantı onaylı.",
  },
  {
    icon: ShieldCheckIcon,
    title: "KVKK koruması",
    body: "TCKN, IBAN, telefon, e-posta modele ulaşmadan maskelenir; kendi gizli kelime ve kalıplarını ekle.",
  },
  {
    icon: AppWindowIcon,
    title: "Uygulamana göm",
    body: "İK ya da ERP sayfana tek satır SDK ile. Anahtar tarayıcıya inmez, pencere yalnızca izinli adreslerde açılır.",
  },
  {
    icon: BarChart3Icon,
    title: "Kullanım ve maliyet",
    body: "Kurum bazında istek, token ve harcama; asistan ve anahtar kırılımı, ısı haritası, CSV.",
  },
  {
    icon: ZapIcon,
    title: "Yazıldıkça gelen cevap",
    body: "Cevap kelime kelime akar; asistanın hangi adımda olduğu görünür. Uzun cevapta bekleme yok.",
  },
]

const STEPS = [
  { title: "Başvur", body: "Hesap aç, kurum adını yaz. Pilot dönemde başvurular elle onaylanır." },
  { title: "Dokümanını yükle", body: "Koleksiyon oluştur, dosyaları sürükle. İşlenince aranabilir olur." },
  { title: "Asistanını kur", body: "Şablondan başla, bilgi tabanını ve sistemlerini bağla, Playground'da dene." },
  { title: "Uygulamana bağla", body: "API anahtarı al ya da asistanı İK, ERP sayfana göm." },
]

const SECURITY: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: ServerIcon,
    title: "Veri binadan çıkmaz",
    body: "Modeller, arama dizini ve dokümanlar aynı veri merkezinde. Hiçbir istek yurt dışındaki bir servise gitmez.",
  },
  {
    icon: DatabaseIcon,
    title: "Kurumlar birbirini göremez",
    body: "Her sorgu kurum filtreli; veritabanında satır düzeyinde güvenlik ikinci kilit olarak açık.",
  },
  {
    icon: EyeOffIcon,
    title: "İçerik kaydedilmez",
    body: "Sorular, cevaplar ve araç çıktıları loglara yazılmaz; izleme yalnızca süre, token ve hata görür.",
  },
  {
    icon: KeyRoundIcon,
    title: "Yetki bağlamayla gelir",
    body: "Asistan yalnızca bağlandığı koleksiyonları görür; yazma yapan araçlar kapalı, dış bağlantılar onaylı.",
  },
]

const FAQ = [
  {
    q: "Verilerimiz nerede tutuluyor?",
    a: "Türkiye'deki veri merkezimizde: dokümanlar S3 uyumlu nesne deposunda, arama dizini vektör veritabanında, modeller kendi GPU sunucularımızda. Bulut bir yapay zekâ servisine istek gitmez.",
  },
  {
    q: "OpenAI ile çalışan uygulamamız değişmeden çalışır mı?",
    a: "Evet. API OpenAI uyumlu; SDK'nda adres ve anahtarı değiştirmen yeter. Model adı olarak strong, medium ya da kendi asistanın (assistant:<ad>) kullanılır.",
  },
  {
    q: "Kişisel veriler modele gider mi?",
    a: "Koruma kurallarını açtığında TCKN, IBAN, telefon, e-posta gibi veriler modele ulaşmadan maskelenir ya da istek engellenir. Kuralları ve kendi gizli ifadelerini portaldan yönetirsin.",
  },
  {
    q: "Asistan uydurursa ne olur?",
    a: "Asistan önce dokümanlarında arar ve her iddiaya kaynak numarası koyar. Dayanak bulamazsa cevap uydurmak yerine bulamadığını söyler.",
  },
  {
    q: "Kendi sistemlerimize bağlanabilir mi?",
    a: "MCP ile İK, ERP, Jira gibi sistemlerine bağlanabilir. Her bağlantı operatör onayından geçer, yalnızca okuma yapan araçlar açılabilir; bulut servislerde verinin dışarı çıkacağı açıkça belirtilir.",
  },
  {
    q: "Nasıl başlarım?",
    a: "Hesap oluştur, kurumunu başvur. Pilot dönemde başvurular elle onaylanır; onaylanınca e-posta alırsın ve ilk koleksiyonunu birkaç dakikada kurarsın.",
  },
]

/** Herkese açık karşılama (docs/10 › Landing, 1.10.9): ne olduğu, nasıl çalıştığı, güvenlik, başlangıç. */
export function LandingPage({ next }: { next: string }) {
  const signup = loginUrl(next, true)
  const login = loginUrl(next)
  const snippet = `import os

from openai import OpenAI

client = OpenAI(base_url="${PUBLIC_API_URL}", api_key=os.environ["HISAR_API_KEY"])

cevap = client.chat.completions.create(
    model="assistant:ik-asistani",
    messages=[{"role": "user", "content": "Yıllık izin kaç gün?"}],
    stream=True,
)`

  return (
    <div className="flex min-h-svh flex-col bg-background">
      <a
        href="#icerik"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        İçeriğe atla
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
          <nav aria-label="Sayfa" className="hidden items-center gap-1 md:flex">
            {NAV.map((n) => (
              <a
                key={n.href}
                href={n.href}
                className="rounded-md px-3 py-2 text-sm text-muted-foreground transition-[color] duration-150 outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                {n.label}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
            <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
              <a href={login}>Oturum aç</a>
            </Button>
            <Button asChild size="sm">
              <a href={signup}>Başvur</a>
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
                KVKK · Türkiye'de barındırılır
              </span>
              <h1
                id="hero-baslik"
                className="text-[40px] leading-[1.08] font-bold tracking-tight text-balance sm:text-5xl lg:text-[58px]"
              >
                Yapay zekâ asistanların, <span className="text-primary">verin binadan çıkmadan.</span>
              </h1>
              <p className="max-w-xl text-[17px] leading-relaxed text-muted-foreground">
                Hisar; modelleri, dokümanlarını ve asistanlarını kendi veri merkezimizde çalıştırır. Dokümanını yükle,
                asistanını kur, İK ya da ERP uygulamana göm — OpenAI uyumlu API ile.
              </p>
              <div className="flex flex-col gap-3 sm:flex-row">
                <Button asChild size="lg" className="h-11 px-6 text-[15px]">
                  <a href={signup}>Hesap oluştur</a>
                </Button>
                <Button asChild size="lg" variant="outline" className="h-11 px-6 text-[15px]">
                  <a href={login}>Giriş yap</a>
                </Button>
              </div>
              <p className="text-[13px] text-muted-foreground">
                Bir kurumdan davet aldıysan e-postadaki bağlantıyı kullan; ayrıca başvuru gerekmez.
              </p>
              <ul className="flex flex-wrap gap-x-5 gap-y-2 text-[13px]" aria-label="Öne çıkanlar">
                {["Modeller kendi GPU'larımızda", "Kişisel veri maskeleme", "Kaynak numaralı cevap"].map((t) => (
                  <li key={t} className="flex items-center gap-1.5">
                    <CheckIcon aria-hidden className="size-4 text-primary" /> {t}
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
              eyebrow="Platform"
              id="ozellikler-baslik"
              title="Model, veri ve ajan aynı surların içinde"
              body="Kurumsal yapay zekâ için gereken her katman tek yerde ve birbirine bağlı: tek anahtar, tek adres, tek fatura."
            />
            <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {FEATURES.map((f) => (
                <li key={f.title} className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
                  <span className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <f.icon aria-hidden className="size-5" />
                  </span>
                  <h3 className="text-[15px] font-semibold">{f.title}</h3>
                  <p className="text-sm text-muted-foreground">{f.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Kod */}
        <section aria-labelledby="kod-baslik" className="border-t">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:items-center lg:py-20">
            <SectionHead
              eyebrow="Geliştiriciler için"
              id="kod-baslik"
              title="Mevcut kodun değişmeden çalışır"
              body="OpenAI SDK'n olduğu gibi kalır; adresi ve anahtarı değiştir, model adına asistanını yaz. Cevap yazıldıkça akar, son parçada kaynaklar gelir."
            />
            <div className="min-w-0 rounded-xl border bg-card p-3 shadow-md">
              <CodeBlock code={snippet} label="Python" />
            </div>
          </div>
        </section>

        {/* Nasıl çalışır */}
        <section id="nasil" aria-labelledby="nasil-baslik" className="scroll-mt-20 border-t bg-secondary/30">
          <div className="mx-auto flex max-w-6xl flex-col gap-10 px-4 py-16 sm:px-6 lg:py-20">
            <SectionHead eyebrow="Başlangıç" id="nasil-baslik" title="Dört adımda çalışan asistan" />
            <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((s, i) => (
                <li key={s.title} className="relative flex flex-col gap-2 rounded-xl border bg-card p-5 shadow-xs">
                  <span className="flex size-8 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground tabular-nums">
                    {i + 1}
                  </span>
                  <h3 className="mt-1 text-[15px] font-semibold">{s.title}</h3>
                  <p className="text-sm text-muted-foreground">{s.body}</p>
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
                  <LockIcon aria-hidden className="size-3.5" /> Güvenlik ve KVKK
                </span>
                <h2 id="guvenlik-baslik" className="max-w-2xl text-2xl font-semibold text-balance sm:text-3xl">
                  Satılan şey ucuz token değil; verinin binadan çıkmaması.
                </h2>
              </div>
              <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
                {SECURITY.map((s) => (
                  <li key={s.title} className="flex flex-col gap-2">
                    <s.icon aria-hidden className="size-5 text-background/80 dark:text-primary" />
                    <h3 className="text-[15px] font-semibold">{s.title}</h3>
                    <p className="text-sm text-background/70 dark:text-muted-foreground">{s.body}</p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        {/* SSS */}
        <section id="sss" aria-labelledby="sss-baslik" className="scroll-mt-20 border-t bg-secondary/30">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] lg:py-20">
            <SectionHead eyebrow="SSS" id="sss-baslik" title="Sık sorulanlar" />
            <div className="flex flex-col divide-y rounded-xl border bg-card shadow-xs">
              {FAQ.map((f) => (
                <details key={f.q} className="group px-5 py-4">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-sm text-[15px] font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
                    {f.q}
                    <span
                      aria-hidden
                      className="text-xl leading-none text-muted-foreground transition-[rotate] duration-150 group-open:rotate-45"
                    >
                      +
                    </span>
                  </summary>
                  <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{f.a}</p>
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
                İlk asistanını bugün kur
              </h2>
              <p className="text-muted-foreground">Başvurun onaylanınca dakikalar içinde ilk koleksiyonun hazır.</p>
            </div>
            <Button asChild size="lg" className="h-11 px-6 text-[15px]">
              <a href={signup}>Kurumunu başvur</a>
            </Button>
          </div>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-8 text-[13px] text-muted-foreground sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <span className="flex items-center gap-2">
            <CastleIcon aria-hidden className="size-4 text-primary" /> Hisar · Model, veri ve ajan aynı surların içinde
          </span>
          <span className="flex items-center gap-1.5">
            <ShieldCheckIcon aria-hidden className="size-4 text-success" /> Verin bu veri merkezinden çıkmaz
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
