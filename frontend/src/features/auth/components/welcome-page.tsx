import { Button } from "@/components/ui/button"
import { loginUrl } from "@/lib/auth-urls"

const STEPS = [
  { title: "Hesap aç", body: "E-posta adresinle kayıt ol, gelen doğrulama bağlantısına tıkla." },
  {
    title: "Kurumunu başvur",
    body: "Kurum adını yaz. Pilot dönemde başvurular elle onaylanır; onaylanınca e-posta alırsın.",
  },
  { title: "Kullanmaya başla", body: "API anahtarını oluştur, dokümanlarını yükle, asistanını seç." },
]

const VALUES = [
  {
    title: "Veri binadan çıkmaz",
    body: "Modeller, dokümanlar ve arama dizini aynı veri merkezinde çalışır. Hiçbir istek yurt dışındaki bir servise gitmez.",
  },
  {
    title: "Kendi dokümanlarınla",
    body: "PDF, Word, Excel ve PowerPoint yükle; asistan cevap verirken hangi dokümanın hangi bölümüne dayandığını gösterir.",
  },
  {
    title: "Uygulamana bağla",
    body: "OpenAI uyumlu API: var olan kodun yalnızca adres ve anahtar değişikliğiyle çalışır. İstersen portaldan sohbet et.",
  },
]

/** Oturumu olmayan ziyaretçinin ilk ekranı: ne olduğu, nasıl başlanacağı, kayıt ve giriş (docs/10). */
export function WelcomePage({ next }: { next: string }) {
  return (
    <div className="flex flex-col gap-12">
      <section aria-labelledby="hos-geldin-baslik" className="flex flex-col gap-4">
        <h1 id="hos-geldin-baslik" className="max-w-2xl text-2xl leading-snug font-medium text-balance">
          Kurumunun dokümanlarıyla çalışan yapay zekâ asistanları — verin binadan çıkmadan.
        </h1>
        <p className="max-w-2xl text-muted-foreground">
          Hisar; modelleri, dokümanlarını ve asistanları kendi veri merkezimizde çalıştırır. Dokümanlarını yükle, hazır
          bir asistan seç; portaldan ya da kendi uygulamandan API ile kullan.
        </p>
        <div className="flex flex-col gap-3 sm:flex-row">
          <Button asChild size="lg">
            <a href={loginUrl(next, true)}>Hesap oluştur</a>
          </Button>
          <Button asChild size="lg" variant="outline">
            <a href={loginUrl(next)}>Giriş yap</a>
          </Button>
        </div>
        <p className="text-[13px] text-muted-foreground">
          Bir kurumdan davet aldıysan e-postadaki bağlantıyı kullan; ayrıca başvuru yapman gerekmez.
        </p>
      </section>

      <section aria-labelledby="adimlar-baslik" className="flex flex-col gap-4">
        <h2 id="adimlar-baslik" className="text-lg font-medium">
          Nasıl başlarsın
        </h2>
        <ol className="grid gap-3 sm:grid-cols-3">
          {STEPS.map((step, n) => (
            <li key={step.title} className="flex flex-col gap-2 rounded-lg border bg-card p-5">
              <span className="text-[13px] text-muted-foreground tabular-nums">{n + 1}. adım</span>
              <h3 className="text-[15px] font-medium">{step.title}</h3>
              <p className="text-sm text-muted-foreground">{step.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="neden-baslik" className="flex flex-col gap-4">
        <h2 id="neden-baslik" className="text-lg font-medium">
          Neden Hisar
        </h2>
        <ul className="grid gap-x-8 gap-y-5 sm:grid-cols-3">
          {VALUES.map((v) => (
            <li key={v.title} className="flex flex-col gap-1.5">
              <h3 className="text-[15px] font-medium">{v.title}</h3>
              <p className="text-sm text-muted-foreground">{v.body}</p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
