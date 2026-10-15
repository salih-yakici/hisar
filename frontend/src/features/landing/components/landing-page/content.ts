/** Karşılama sayfasının içeriği: gezinme, özellikler, adımlar, güvenlik, SSS (çeviri anahtarları). */
import {
  AppWindowIcon,
  BarChart3Icon,
  BotIcon,
  CpuIcon,
  DatabaseIcon,
  EyeOffIcon,
  KeyRoundIcon,
  LibraryIcon,
  PlugIcon,
  ServerIcon,
  ShieldCheckIcon,
  ZapIcon,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { k } from "@/lib/i18n"

export const NAV = [
  { href: "#ozellikler", label: k("Özellikler") },
  { href: "#nasil", label: k("Nasıl çalışır") },
  { href: "#guvenlik", label: k("Güvenlik") },
  { href: "#sss", label: k("SSS") },
] as const
export const FEATURES: { icon: LucideIcon; title: string; body: string }[] = [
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
export const HIGHLIGHTS = [k("Modeller kendi GPU'larımızda"), k("Kişisel veri maskeleme"), k("Kaynak numaralı cevap")]
export const STEPS = [
  { title: k("Başvur"), body: k("Hesap aç, kurum adını yaz. Pilot dönemde başvurular elle onaylanır.") },
  { title: k("Dokümanını yükle"), body: k("Koleksiyon oluştur, dosyaları sürükle. İşlenince aranabilir olur.") },
  { title: k("Asistanını kur"), body: k("Şablondan başla, bilgi tabanını ve sistemlerini bağla, Playground'da dene.") },
  { title: k("Uygulamana bağla"), body: k("API anahtarı al ya da asistanı İK, ERP sayfana göm.") },
]
export const SECURITY: { icon: LucideIcon; title: string; body: string }[] = [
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
export const FAQ = [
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
      "MCP ile İK, ERP, Jira gibi sistemlerine bağlanabilir. Yalnızca okuma yapan araçlar açılabilir; özel adresler ve verinin dışarı çıktığı bulut servisler operatör onayından geçer."
    ),
  },
  {
    q: k("Nasıl başlarım?"),
    a: k(
      "Hesap oluştur, kurumunu başvur. Pilot dönemde başvurular elle onaylanır; onaylanınca e-posta alırsın ve ilk koleksiyonunu birkaç dakikada kurarsın."
    ),
  },
]
