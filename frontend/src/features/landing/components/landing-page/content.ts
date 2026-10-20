/** Karşılama sayfasının içeriği (Ürün Manifestosu ve İş Planı, Ekim 2026): gezinme, sözler, platform katmanları,
 * servisler, Model Hub, agent'lar, araç kataloğu, hazır çözümler (marketplace), güvenlik, SSS. `soon`: yol haritasında
 * ("Yakında" rozeti); `onRequest`: talep üzerine. */
import {
  AudioLinesIcon,
  BlocksIcon,
  BotIcon,
  BrainCircuitIcon,
  CpuIcon,
  DatabaseIcon,
  EyeOffIcon,
  FlaskConicalIcon,
  GaugeIcon,
  KeyRoundIcon,
  LibraryIcon,
  NetworkIcon,
  ServerIcon,
  ShieldCheckIcon,
  StoreIcon,
  WaypointsIcon,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { k } from "@/lib/i18n"

export type Availability = { soon?: boolean; onRequest?: boolean }
type Card = Availability & { icon: LucideIcon; title: string; body: string }

export const NAV = [
  { href: "#platform", label: k("Platform") },
  { href: "#servisler", label: k("Servisler") },
  { href: "#agentlar", label: k("Agent'lar") },
  { href: "#cozumler", label: k("Çözümler") },
  { href: "#guvenlik", label: k("Güvenlik") },
  { href: "#sss", label: k("SSS") },
] as const

export const HIGHLIGHTS = [k("Modeller Türkiye'de çalışır"), k("Kişisel veri maskeleme"), k("Tek API, tek fatura")]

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

/** Platform yığını: yukarıdan aşağı (kurum en üstten bağlanır). */
export const LAYERS: { n: string; title: string; parts: string[] }[] = [
  { n: "6", title: k("Agent'lar"), parts: [k("Agent Harness"), k("Şablonlar"), k("Katalog"), k("Partner ajanları")] },
  { n: "5", title: k("Çerçeve katmanı"), parts: [k("Kimlik"), k("Kota"), k("Maliyet"), k("Denetim"), "KVKK"] },
  { n: "4", title: k("RAGaaS ve veri"), parts: ["RAGaaS", k("Knowledge Layer"), "GraphRAG", k("Vektör DB")] },
  { n: "3", title: k("Inference"), parts: [k("OpenAI uyumlu API"), "Serverless", k("Dedicated")] },
  { n: "2", title: k("Model Hub"), parts: ["Qwen", "Embedding", "Reranker", "Guardrail"] },
  { n: "1", title: k("Silikon"), parts: ["GPU (H200)", k("GPU havuzu")] },
]

export const SERVICES: Card[] = [
  { icon: CpuIcon, title: k("Model Hub"), body: k("Bulutpark GPU'larında hazır çalışan modeller.") },
  { icon: GaugeIcon, title: k("Inference API"), body: k("OpenAI uyumlu tek API; serverless, token başına.") },
  { icon: LibraryIcon, title: "RAGaaS", body: k("Kurumun dokümanlarıyla konuşan arama ve kaynaklı cevap.") },
  {
    icon: BotIcon,
    title: k("Agent Harness"),
    body: k("Kendi agent'ını tasarla; departman şablonlarıyla başla, sistemlerine bağla."),
  },
  {
    icon: ShieldCheckIcon,
    title: k("Çerçeve katmanı"),
    body: k("Bütün servisleri saran ortak katman: kimlik, kota, maliyet, denetim kaydı, KVKK, guardrail, gözlem."),
  },
  { icon: NetworkIcon, title: k("Knowledge Layer"), body: k("Kurum bilgisi, yetkiyle."), soon: true },
  { icon: WaypointsIcon, title: "GraphRAG", body: k("Graf tabanlı arama; ilişkileri izleyen cevap."), soon: true },
  { icon: AudioLinesIcon, title: k("Voice Assistants"), body: k("ASR, TTS ve sesli agent."), soon: true },
  { icon: BlocksIcon, title: k("Araç kataloğu"), body: k("Hazır açık kaynak araçlar, tek tıkla."), soon: true },
  { icon: StoreIcon, title: k("Partner marketplace"), body: k("Partner ajanları, sektörel çözümler."), soon: true },
  { icon: FlaskConicalIcon, title: k("FineTune Lab"), body: k("Kuruma özel model."), soon: true },
  {
    icon: ServerIcon,
    title: k("Ayrılmış kapasite"),
    body: k("Kuruma ayrılmış model; öngörülebilir kapasite ve gecikme."),
    soon: true,
  },
]

export const MODEL_MODES: (Availability & { title: string; body: string })[] = [
  { title: k("Paylaşımlı"), body: k("Serverless, token başına. Pilotlar ve değişken iş yükleri.") },
  { title: k("Ayrılmış"), body: k("Kuruma ayrılmış model, aylık kapasite, öngörülebilir gecikme."), soon: true },
  { title: k("Kurum içi"), body: k("Kurum GPU'yu alır, Hisar'ı biz kurar ve işletiriz."), onRequest: true },
]
export const MODEL_SHELF: (Availability & { name: string })[] = [
  { name: k("Qwen · ana model") },
  { name: "Embedding" },
  { name: "Reranker" },
  { name: "Guardrail" },
  { name: k("Ses modelleri"), soon: true },
  { name: k("Kod ve agent modelleri"), soon: true },
  { name: k("Kuruma özel modeller"), soon: true },
  { name: k("Claude · Gemini · GPT, kontrollü"), soon: true },
]

export const TEMPLATES: (Availability & { dept: string; name: string })[] = [
  { dept: k("Hukuk"), name: k("Sözleşme inceleme") },
  { dept: k("İnsan kaynakları"), name: k("İzin ve politika asistanı") },
  { dept: k("Finans"), name: k("Masraf ve fatura kontrolü"), soon: true },
  { dept: "IT", name: k("Yardım masası"), soon: true },
]
export const AGENT_POINTS = [
  {
    icon: BrainCircuitIcon,
    title: k("Agent tasarım platformu"),
    body: k("Kurum agent'ını kendisi kurar: araçlara bağlar, yetki ve onayı yönetir, her adım kayda geçer."),
  },
  {
    icon: NetworkIcon,
    title: k("Sistemlerine bağlan"),
    body: k("MCP ve REST ile İK, ERP, Jira; okuma serbest, yazma işlemleri onaylı ve kurallı."),
  },
  {
    icon: WaypointsIcon,
    title: k("Otonom görevler"),
    body: k("Zamanlanmış ya da olayla tetiklenen işler; güven kazandıkça kademe kademe kendisi yapar."),
  },
]
export const LEVERAGE = [
  { title: k("Hazır şablonla başlar"), body: k("Departman asistanı günler içinde devreye girer.") },
  { title: k("Kendi agent'ını tasarlar"), body: k("İlk sonuçtan sonra kendi süreçlerine yeni agent'lar kurar.") },
  { title: k("Kullanım büyür"), body: k("Her yeni agent daha fazla süreci otomatikleştirir.") },
  { title: k("Yeni servisler açılır"), body: k("Ses, GraphRAG gibi yeni yapı taşları ihtiyaçla gelir.") },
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

/** Marketplace: sektöre göre hazır çözümler (yol haritasında). */
export const SOLUTIONS: { sector: string; name: string }[] = [
  { sector: k("Bankacılık"), name: k("Kredi başvurusu ön inceleme") },
  { sector: k("Sigorta"), name: k("Hasar dosyası özeti") },
  { sector: k("Kamu"), name: k("Mevzuat ve resmî yazışma") },
  { sector: k("Üretim"), name: k("Bakım ve arıza bilgisi") },
  { sector: k("Perakende"), name: k("Müşteri talebi yönlendirme") },
  { sector: k("Enerji"), name: k("Saha raporu ve iş emri") },
]
export const SOLUTION_POINTS = [
  { title: k("Onaylı"), body: k("Her çözüm güvenlik ve KVKK incelemesinden geçer.") },
  { title: k("Hazır"), body: k("Birkaç tıkla kurumunuza eklenir, günler içinde devrede.") },
  { title: k("Sizin verinizle"), body: k("Kurumunuzun verisiyle, Türkiye'de çalışır.") },
]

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
    icon: KeyRoundIcon,
    title: k("Frontier modeller kurum kararı"),
    body: k("Varsayılan kapalı; kurum açarsa kişisel veri maskelenir, her çağrı kayda geçer."),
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
