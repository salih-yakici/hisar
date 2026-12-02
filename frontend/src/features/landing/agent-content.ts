/** Karşılama › Agent Harness bölümünün içeriği (KH): akış şemasının tetikleyicileri, koruma ve hafıza öğeleri, araçlar,
 * Agent Studio adımları, örnek koşu izi ve hazır şablonlar. `content.ts` büyümesin diye ayrı dosya. Araç adları
 * (`search_documents`, `jira_search` …) kod adıdır, çevrilmez. Kademe adları `lib/task-levels.ts`'ten. */
import {
  AppWindowIcon,
  ArrowUpIcon,
  BracesIcon,
  ChartColumnIcon,
  Clock3Icon,
  CodeXmlIcon,
  FileSearchIcon,
  MessageCircleIcon,
  NetworkIcon,
  PencilLineIcon,
  PlayIcon,
  PlugIcon,
  SquareTerminalIcon,
  ZapIcon,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { k } from "@/lib/i18n"
import type { TASK_LEVELS } from "@/lib/task-levels"

/** `time`: zamanlanmış tetikleyicinin saati (mono, çevrilmez). */
export const AGENT_TRIGGERS: { icon: LucideIcon; name: string; note: string; time?: string }[] = [
  { icon: MessageCircleIcon, name: k("Sohbet"), note: k("portal ve gömülü pencere") },
  { icon: CodeXmlIcon, name: k("API"), note: k("kendi uygulamanızdan") },
  { icon: Clock3Icon, name: k("Zamanlanmış"), note: k("her gün"), time: "08:00" },
  { icon: ZapIcon, name: k("Olay"), note: k("webhook ile tetiklenir") },
]

/** Guardrail halkasındaki rozetler; ilki halkanın kendisi (ikonlu, vurgulu). */
/** Rozet listesinin erişilebilir adı. */
export const AGENT_GUARDS_LABEL = k("Koruma katmanları")

export const AGENT_GUARDS = [k("Guardrail halkası"), k("Kişisel veri maskesi"), k("Kurum araç kuralları")]

export const AGENT_MEMORY = [k("Bellek"), k("Skill'ler"), k("Bağlam özeti")]

export const AGENT_TOOLS: { icon: LucideIcon; name: string; note: string }[] = [
  { icon: PlugIcon, name: k("MCP sunucuları"), note: k("Jira, ERP, İK; katalogdan tek tıkla") },
  { icon: BracesIcon, name: k("REST API"), note: k("OpenAPI tanımından araç üretilir") },
  { icon: FileSearchIcon, name: k("Doküman arama"), note: k("kurum bilgisinden kaynaklı cevap") },
  { icon: SquareTerminalIcon, name: k("Kod sandbox'ı"), note: k("izole ortamda kod çalıştırma") },
  { icon: AppWindowIcon, name: k("Tarayıcı oturumu"), note: k("web sayfasında işlem, denetimli çıkış") },
  { icon: NetworkIcon, name: k("Alt asistanlar"), note: k("şef asistan işi uzmanlara böler") },
]

/** `code`: adımın sonunda gösterilen kod parçası (yayın adı). `accent`: son adım lime. */
export const STUDIO_STEPS: { icon: LucideIcon; name: string; body: string; code?: string; accent?: boolean }[] = [
  {
    icon: PencilLineIcon,
    name: k("Kur"),
    body: k("Şablondan sihirbazla: talimat, bilgi tabanı, araçlar, arama kipi."),
  },
  { icon: PlayIcon, name: k("Dene"), body: k("Playground'da gerçek araçlarla; her adımı koşu izinde görün.") },
  {
    icon: ChartColumnIcon,
    name: k("Ölç"),
    body: k("Değerlendirme setiyle kalite puanı; değişiklik öncesi ve sonrası."),
  },
  {
    icon: ArrowUpIcon,
    name: k("Yayınla"),
    body: k("Sürümlü yayın; portalda, gömülü pencerede ve API'de"),
    code: k("assistant:<ad>"),
    accent: true,
  },
]

/** Örnek koşu izi (K1: "Örnek koşu" rozetiyle gösterilir; ölçüm değil). `ms`: koşu başından süre. `tone`: nokta rengi;
 * `write`: onaylı yazma satırı (lime vurgulu). `name` kod adıysa çevrilmez (`translate: false`). */
export const SAMPLE_TRACE: {
  ms: number
  tone: "label" | "teal" | "lime" | "ink"
  name: string
  translate?: boolean
  detail: string
  write?: boolean
}[] = [
  { ms: 400, tone: "label", name: "route", detail: k("belge gerekli · auto") },
  { ms: 1200, tone: "teal", name: "search_documents", detail: k("4 kaynak") },
  { ms: 2900, tone: "teal", name: "mcp · jira_search", detail: k("2 kayıt, okuma") },
  { ms: 3100, tone: "lime", name: "mcp · jira_create_issue", detail: k("onaylandı · yazma"), write: true },
  { ms: 5600, tone: "ink", name: k("cevap"), translate: true, detail: k("3 alıntı, kaynaklı") },
]

/** Kademe çubuğu genişlikleri (%; dekoratif, metin kesilmez); anahtar kümesi `TASK_LEVELS` ile aynı (eksik / fazla
 * kademe derleme hatası). */
export const LEVEL_BAR_WIDTHS = { 0: 38, 1: 52, 2: 68, 3: 84, 4: 100 } as const satisfies Record<
  keyof typeof TASK_LEVELS,
  number
>

/** Katalogdaki doğrulanmış şablonlar (catalog/contract-review, hr-policy, it-help-desk, vulnerability-impact-analysis). */
export const AGENT_TEMPLATES: { dept: string; name: string }[] = [
  { dept: k("Hukuk"), name: k("Sözleşme inceleme") },
  { dept: k("İnsan kaynakları"), name: k("İzin ve politika asistanı") },
  { dept: "IT", name: k("Yardım masası") },
  { dept: k("Güvenlik"), name: k("Zafiyet etki analizi") },
]
