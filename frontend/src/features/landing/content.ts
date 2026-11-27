/** Karşılama sayfasının içeriği (Ürün Manifestosu, Ekim 2026; yeni tasarım ADR-090): gezinme, vizyon ve sözler,
 * platform, servisler, Model Hub ve katmanlar, agent'lar, araç kataloğu, hazır çözümler (marketplace), güvenlik, SSS.
 * İş planına ait konular (kaldıraç adımları, gelir modeli) sayfada yok. `soon`: yol haritasında ("Yakında");
 * `onRequest`: talep üzerine. */
import {
  ClipboardCheckIcon,
  CogIcon,
  DatabaseIcon,
  EyeOffIcon,
  FileTextIcon,
  KeyRoundIcon,
  LandmarkIcon,
  ServerIcon,
  ShieldCheckIcon,
  ShoppingBagIcon,
  VenetianMaskIcon,
  ZapIcon,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { k } from "@/lib/i18n"

export type Availability = { soon?: boolean; onRequest?: boolean }

export const NAV = [
  { href: "#platform", label: k("Platform") },
  { href: "#services", label: k("Servisler") },
  { href: "#models", label: k("Model Hub") },
  { href: "#agents", label: k("Agent'lar") },
  { href: "#solutions", label: k("Çözümler") },
  { href: "#security", label: k("Güvenlik") },
  { href: "#faq", label: k("SSS") },
] as const

export const VISION = k(
  "Türkiye'deki her kurum, verisini dışarı çıkarmadan kendi yapay zekâsını kurabilsin ve otonom agent'larla işletebilsin."
)

export const PROMISES = [
  {
    title: k("Veriniz Türkiye'de kalır"),
    body: k("Modeller Türkiye'de çalışır. Veri ancak kurum izin verirse ve kayıt altında dışarı çıkar."),
  },
  {
    title: k("Uçtan uca, modüler"),
    body: k("Modelden agent'a her şey tek platformda. İhtiyacınız olan servisi seçin, hemen çalıştırın."),
  },
  {
    title: k("Aylar değil, günler"),
    body: k("Hazır şablonlar ve tek API ile günler içinde devrede. Altyapıyı Bulutpark işletir."),
  },
]

export const MARKET = [k("GPU kapasitesi"), k("LLM as a service"), k("Yurt dışı platformlar")]
export const VALUES = [
  { title: k("Uçtan uca"), body: k("Model, veri, agent ve araçlar tek platformda; tek API, tek fatura.") },
  { title: k("Modüler"), body: k("Servisleri seç, bağla, çalıştır; ihtiyacın kadarını al.") },
  { title: k("Hazır olanı kullan"), body: k("Departman şablonları, hazır modeller ve araç kataloğu.") },
  { title: k("Türkiye'de, kontrol sizde"), body: k("Veri Türkiye'de; kota, maliyet ve denetim kurumun elinde.") },
]

/** Platform katmanları, yukarıdan aşağı (Model Hub bölümündeki animasyonlu yığın). */
export const LAYERS: { n: string; title: string; note: string; hub?: boolean }[] = [
  { n: "6", title: k("Agent'lar"), note: k("otonom ve sesli") },
  { n: "5", title: k("Çerçeve"), note: k("kimlik, kota, denetim") },
  { n: "4", title: "RAGaaS", note: k("kaynaklı cevap") },
  { n: "3", title: k("Inference"), note: k("OpenAI uyumlu API") },
  { n: "2", title: k("Model Hub"), note: "LLM · STT · TTS", hub: true },
  { n: "1", title: k("Silikon"), note: "GPU" },
]

/** Yayındaki servisler: her biri bento'da kendi mini görseliyle (`viz`). */
export type ServiceViz = "models" | "inference" | "rag" | "agents" | "voice" | "frame"
export const SERVICES: { viz: ServiceViz; title: string; body: string }[] = [
  { viz: "models", title: k("Model Hub"), body: k("Bulutpark GPU'larında hazır çalışan modeller: LLM, STT ve TTS.") },
  { viz: "inference", title: k("Inference API"), body: k("OpenAI uyumlu tek API; serverless, token başına.") },
  { viz: "rag", title: "RAGaaS", body: k("Kurumun dokümanlarıyla konuşan arama ve kaynaklı cevap.") },
  {
    viz: "agents",
    title: k("Agent Harness"),
    body: k("Kendi agent'ını tasarla; departman şablonlarıyla başla, sistemlerine bağla."),
  },
  { viz: "voice", title: k("Voice Assistants"), body: k("ASR, TTS ve sesli agent.") },
  {
    viz: "frame",
    title: k("Çerçeve katmanı"),
    body: k("Bütün servisleri saran ortak katman: kimlik, kota, maliyet, denetim kaydı, KVKK, guardrail, gözlem."),
  },
]
/** Çerçeve katmanının yetenekleri: kartın görselinde çerçevenin üst ve alt kenarındaki rozetler (CK). Aynı yedi yetenek
 * yukarıdaki "Çerçeve katmanı" kartının açıklamasında da sayılır; biri değişirse ikisi birlikte değişir. */
export const FRAME_CAPABILITIES = {
  top: [k("Kimlik"), k("Kota"), k("Maliyet"), k("Denetim kaydı")],
  bottom: [k("KVKK"), k("Guardrail"), k("Gözlem")],
} as const
/** Yol haritasındaki servisler (kayan şerit). */
export const ROADMAP: { title: string; body: string }[] = [
  { title: k("Knowledge Layer"), body: k("Kurum bilgisi, yetkiyle.") },
  { title: "GraphRAG", body: k("Graf tabanlı arama; ilişkileri izleyen cevap.") },
  { title: k("Araç kataloğu"), body: k("Hazır açık kaynak araçlar, tek tıkla.") },
  { title: k("Partner marketplace"), body: k("Partner ajanları, sektörel çözümler.") },
  { title: k("FineTune Lab"), body: k("Kuruma özel model.") },
  { title: k("Ayrılmış kapasite"), body: k("Kuruma ayrılmış model; öngörülebilir kapasite ve gecikme.") },
]

export const MODEL_MODES: (Availability & { title: string; body: string })[] = [
  { title: k("Paylaşımlı"), body: k("Serverless, token başına. Pilotlar ve değişken iş yükleri.") },
  { title: k("Ayrılmış"), body: k("Kuruma ayrılmış model, aylık kapasite, öngörülebilir gecikme."), soon: true },
  { title: k("Kurum içi"), body: k("Kurum GPU'yu alır, Fabreon'u biz kurar ve işletiriz."), onRequest: true },
]

export const TEMPLATES: (Availability & { dept: string; name: string })[] = [
  { dept: k("Hukuk"), name: k("Sözleşme inceleme") },
  { dept: k("İnsan kaynakları"), name: k("İzin ve politika asistanı") },
  { dept: k("Finans"), name: k("Masraf ve fatura kontrolü"), soon: true },
  { dept: "IT", name: k("Yardım masası"), soon: true },
]
export const AGENT_POINTS = [
  {
    title: k("Agent tasarım platformu"),
    body: k("Kurum agent'ını kendisi kurar: araçlara bağlar, yetki ve onayı yönetir, her adım kayda geçer."),
  },
  {
    title: k("Sistemlerine bağlan"),
    body: k("MCP ve REST ile İK, ERP, Jira; okuma serbest, yazma işlemleri onaylı ve kurallı."),
  },
  {
    title: k("Otonom görevler"),
    body: k("Zamanlanmış ya da olayla tetiklenen işler; güven kazandıkça kademe kademe kendisi yapar."),
  },
]

export const CATALOG: { tier: string; note: string; groups: { title: string; tools: string }[] }[] = [
  {
    tier: k("Yoğun kullanım"),
    note: k("Araç ücretsiz, token'a göre"),
    groups: [
      { title: k("Kod asistanları"), tools: "Continue · Cline · Aider · OpenHands" },
      { title: k("Otonom ajanlar"), tools: "OpenClaw · browser-use" },
      { title: k("Doküman işleme"), tools: "Docling · RAGFlow" },
      { title: k("Ses"), tools: "faster-whisper" },
    ],
  },
  {
    tier: k("Günlük kullanım"),
    note: k("Araç ücretsiz, token'a göre"),
    groups: [
      { title: k("Sohbet arayüzleri"), tools: "Open WebUI · LibreChat · AnythingLLM" },
      { title: k("Agent akışları"), tools: "Langflow · Flowise · n8n" },
      { title: k("Geliştirme ve test"), tools: "JupyterLab · promptfoo" },
    ],
  },
  {
    tier: k("Yönetilen veri servisleri"),
    note: k("Kaynak bazlı aylık bedel"),
    groups: [{ title: k("Veritabanı ve gözlem"), tools: "Qdrant · Milvus · pgvector · Neo4j · Langfuse" }],
  },
]

/** Marketplace: sektöre göre hazır çözümler (yol haritasında). Kartlar tek tonda; sektörü ikon taşır (ADR-090 Ek 5). */
export const SOLUTIONS: { sector: string; name: string; icon: LucideIcon }[] = [
  { sector: k("Bankacılık"), name: k("Kredi başvurusu ön inceleme"), icon: LandmarkIcon },
  { sector: k("Sigorta"), name: k("Hasar dosyası özeti"), icon: ShieldCheckIcon },
  { sector: k("Kamu"), name: k("Mevzuat ve resmî yazışma"), icon: FileTextIcon },
  { sector: k("Üretim"), name: k("Bakım ve arıza bilgisi"), icon: CogIcon },
  { sector: k("Perakende"), name: k("Müşteri talebi yönlendirme"), icon: ShoppingBagIcon },
  { sector: k("Enerji"), name: k("Saha raporu ve iş emri"), icon: ZapIcon },
]
export const SOLUTION_POINTS = [
  { title: k("Onaylı"), body: k("Her çözüm güvenlik ve KVKK incelemesinden geçer.") },
  { title: k("Hazır"), body: k("Birkaç tıkla kurumunuza eklenir, günler içinde devrede.") },
  { title: k("Sizin verinizle"), body: k("Kurumunuzun verisiyle, Türkiye'de çalışır.") },
]

/** Güvenlik ve KVKK yörüngesi (KT): sıra düğüm yerleşimidir — üst, sağ üst, sağ alt, alt, sol alt, sol üst. */
export const SECURITY: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: ServerIcon,
    title: k("Veri Türkiye'de kalır"),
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
    icon: VenetianMaskIcon,
    title: k("Kişisel veri maskelenir"),
    body: k("TCKN, IBAN, telefon, e-posta modele ulaşmadan maskelenir ya da istek engellenir."),
  },
  {
    icon: KeyRoundIcon,
    title: k("Frontier modeller kurum kararı"),
    body: k("Varsayılan kapalı; kurum açarsa kişisel veri maskelenir, her çağrı kayda geçer."),
  },
  {
    icon: ClipboardCheckIcon,
    title: k("Her işlem denetim kaydında"),
    body: k("Kim, ne zaman, hangi ayarı değiştirdi kayda geçer; sorunun ve cevabın içeriği yazılmaz."),
  },
]

export const FAQ = [
  {
    q: k("Verilerimiz nerede tutuluyor?"),
    a: k(
      "Türkiye'deki Bulutpark veri merkezinde: dokümanlar nesne deposunda, arama dizini vektör veritabanında, modeller kendi GPU'larımızda. Yurt dışındaki bir yapay zekâ servisine istek gitmez."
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
    q: k("Claude, Gemini ya da GPT kullanabilir miyiz?"),
    a: k(
      "Frontier modeller varsayılan kapalıdır. Kurum açmaya karar verirse kişisel veri modele gitmeden maskelenir ve her çağrı denetim kaydına geçer."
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
      "MCP ya da REST API ile İK, ERP, Jira gibi sistemlerine bağlanır. Okuma araçları serbest; yazma işlemleri onaya ve kurum kurallarına tabidir, her adım kayda geçer."
    ),
  },
  {
    q: k("Nasıl başlarım?"),
    a: k(
      "Hesap oluştur, kurumunu başvur. Pilot dönemde başvurular elle onaylanır; onaylanınca e-posta alırsın ve ilk asistanını günler değil dakikalar içinde kurarsın."
    ),
  },
]
