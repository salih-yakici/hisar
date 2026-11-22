/**
 * Ön yüz kod standardı (ANAYASA §4.2 › Kod standardı, ADR-094; DZ2 C2): S1–S13, S16, S17, veri girişi formu,
 * saat dilimi, sıralanan tablo. S14 (satır içi `queryKey`) `architecture.test.ts`'te; S15 belge kuralı (docs/10).
 *
 * Bugünkü ihlaller `src/baselines/<kural>.json`'da; bulunan küme tabanla tam eşit (§15): yeni ihlal de,
 * giderilmiş ama tabandan silinmemiş ihlal de kırmızı. İzin listeleri kuralın parçasıdır, taban değildir; girdi
 * gerekçeli, tavanı ADR-094 ekinde (ekleme ADR eki + TL onayıyla). Her kural geçici dizinde ihlalli örnekle
 * kırmızıyı da ölçer. S11'in anlamsal kısmı (sayının kısıt kaynaklı olması) inceleme kapısındadır (docs/10).
 */
import { existsSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

import { type Hit, baselineDiff } from "@/baselines/check"
import { inSample } from "@/test/rules/sample"
import * as structure from "@/test/rules/structure"
import * as style from "@/test/rules/style"

const SRC = import.meta.dirname

/**
 * S5 izin listesi (ADR-094 eki, tavan 1): kaydedilmemiş değişiklik uyarısı gezinmeyi engelleyen bir onay değil,
 * yönlendirme sırasında açılan özel akış; `confirm-dialog` iskeletine (istek süren onay) uymaz (DZ5 adım 3).
 */
const DIALOG_ALLOWLIST = ["components/shared/unsaved-guard.tsx"]

/**
 * Veri girişi formu izin listesi (ADR-094 eki, tavan: 3 dosya + `ActionNote`; DZ5 adım 8). Ölçüt: tek alanlı
 * denetim ya da sohbet girişi; doğrulanacak alan kümesi yok, react-hook-form bir şey katmaz.
 */
const FORM_ALLOWLIST: { file: string; component?: string; reason: string }[] = [
  { file: "features/collections/components/search-panel.tsx", reason: "tek alanlı arama, role=search" },
  { file: "features/evaluations/components/record-panel.tsx", reason: "tek soru alanı, çalıştır denetimi" },
  { file: "components/shared/chat/chat-conversation.tsx", reason: "sohbet giriş kutusu: akış ve ek dosya" },
  { file: "components/shared/chat/action-edit.tsx", component: "ActionNote", reason: "tek alanlı not, tek düğme" },
]

const allowedForm = (h: Hit) =>
  FORM_ALLOWLIST.some((a) => a.file === h.file && (!a.component || h.item.startsWith(`${a.component} `)))

type Rule = (root: string) => Hit[]
interface Case {
  rule: Rule
  /** Taban dosyası (`src/baselines/<ad>.json`); yoksa kural tam yasak. */
  baseline?: string
  /** İhlalli örnek ağaç (src köküne göre yol → içerik) ve beklenen ihlal sayısı. */
  red: Record<string, string>
  redCount: number
}

const dup = Array.from({ length: structure.DUPLICATE_WINDOW }, (_, i) => `  const value${i} = compute(${i}, input)`)
const dupFile = `export function f(input: number) {\n${dup.join("\n")}\n}\n`

const CASES: Record<string, Case> = {
  "S1 keyfi yazı boyutu yok": {
    rule: style.arbitraryTextSizes,
    baseline: "s1-text-sizes",
    red: {
      "features/x/a.tsx": '<p className="text-[13px]" />',
      "features/landing/b.tsx": '<p className="text-[9px]" />',
    },
    redCount: 1,
  },
  "S2 renk değişmezi yalnızca CSS'te": {
    rule: style.colorLiterals,
    baseline: "s2-color-literals",
    red: { "features/x/a.tsx": 'const c = "#1a2b3c"\nconst d = "rgb(0 0 0)"\nconst link = "#abc-def"\n' },
    redCount: 2,
  },
  "S3 ham Tailwind paleti yok": {
    rule: style.rawPaletteClasses,
    baseline: "s3-raw-palette",
    red: { "features/x/a.tsx": '<p className="bg-slate-900 text-white text-muted-foreground" />' },
    redCount: 2,
  },
  "S4 role=alert yalnızca components/shared": {
    rule: style.alertRoles,
    baseline: "s4-alert-roles",
    red: { "features/x/a.tsx": '<p role="alert" />', "components/shared/b.tsx": '<p role="alert" />' },
    redCount: 1,
  },
  "S5 alert-dialog ve sheet tek bileşende": {
    rule: (root) => style.dialogImports(root).filter((h) => !DIALOG_ALLOWLIST.includes(h.file)),
    baseline: "s5-dialog-imports",
    red: {
      "features/x/a.tsx": 'import { Sheet } from "@/components/ui/sheet"\n',
      "components/shared/side-panel.tsx": 'import { Sheet } from "@/components/ui/sheet"\n',
      "components/shared/unsaved-guard.tsx": 'import { AlertDialog } from "@/components/ui/alert-dialog"\n',
    },
    redCount: 1,
  },
  "S6 biçim ve indirme yalnızca lib/format|dates|download": {
    rule: style.formatOutsideHelpers,
    baseline: "s6-format-helpers",
    red: {
      "features/x/a.ts":
        'export const f = (n: number) => new Intl.NumberFormat("tr-TR").format(n) + n.toLocaleString()\n',
      "lib/format.ts": "export const g = (n: number) => n.toLocaleString()\n",
    },
    redCount: 3,
  },
  "S7 zamanlayıcı süresi adlı sabitten": {
    rule: style.timingLiterals,
    baseline: "s7-timing-literals",
    red: {
      "features/x/api.ts": [
        "export const q = { staleTime: 30_000, refetchInterval: (d: boolean) => (d ? 2000 : false) }",
        "setTimeout(go, 1500)",
        "setTimeout(go, 0)",
        "setTimeout(go, POLL.active)",
      ].join("\n"),
    },
    redCount: 3,
  },
  "S8 depolama tek yardımcıda, anahtar STORAGE_KEYS'ten": {
    rule: style.storageAccess,
    baseline: "s8-storage",
    red: {
      "features/x/a.ts": 'localStorage.setItem(KEY, "1")\nuseSessionState("katalog:ara", "")\n',
      "lib/storage.ts": "export const read = (k: string) => localStorage.getItem(k)\n",
      "features/y/b.ts": "useSessionState(STORAGE_KEYS.catalogSearch, '')\n",
    },
    redCount: 2,
  },
  "S9 durum / ton haritası Record<string, değil": {
    rule: style.stringKeyedStatusMaps,
    baseline: "s9-status-maps",
    red: {
      "features/x/a.ts": [
        "const STATUS_TONE: Record<string, string> = {}",
        "const LABELS = {} satisfies Record<string, string>",
        "const SIZES: Record<string, number> = {}",
        'const TONES: Record<Status, string> = { ok: "" }',
      ].join("\n"),
    },
    redCount: 2,
  },
  "S10 durum alanı çıplak string değil": {
    rule: style.bareStringStatusFields,
    baseline: "s10-status-fields",
    red: {
      "features/x/a.ts": 'interface A { status: string; kind?: string | null; tone: "ok" | "bad"; name: string }\n',
    },
    redCount: 2,
  },
  "S11 kısıt mesajında sayı gömülmez (otomatik kısım)": {
    rule: style.embeddedLimitNumbers,
    baseline: "s11-limit-numbers",
    red: {
      "features/x/schemas.ts":
        'export const s = z.string().max(80, k("En fazla 80 karakter.")).min(n, k("{{max}} sınır"))\n',
      "features/x/a.ts":
        'const a = t("En fazla 5 araç.")\nconst b = t("En fazla {{max}} araç.")\nconst c = z.string().max(5)\n',
    },
    redCount: 3,
  },
  "S12 dosya adı = ana bileşen": {
    rule: structure.fileComponentNames,
    baseline: "s12-file-components",
    red: {
      "features/x/components/delete-key-dialog.tsx": "export function DeleteKeyButton() { return null }\n",
      "features/x/components/key-list.tsx": "export function KeyList() { return null }\nexport function KeyRow() {}\n",
    },
    redCount: 1,
  },
  "S13 features/<x>/ kök adları": {
    rule: structure.featureLayout,
    baseline: "s13-feature-layout",
    red: {
      "features/x/schema.ts": "export const s = 1\n",
      "features/x/components/format.ts": "export const f = 1\n",
      "features/x/components/use-thing.ts": "export const useThing = () => 1\n",
      "features/x/hooks.ts": "export const a = 1\n",
      "features/x/hooks/use-a.ts": "export const b = 1\n",
    },
    redCount: 3,
  },
  "S16 lib ve components/shared dışa aktarımı kullanılır": {
    rule: structure.unusedExports,
    baseline: "s16-unused-exports",
    red: {
      "lib/groups.ts": "export const used = 1\nexport const dead = 2\nexport function onlyTests() {}\n",
      "features/x/a.ts": 'import { used } from "@/lib/groups"\nexport const z = used\n',
      "lib/groups.test.ts": 'import { onlyTests } from "./groups"\n',
    },
    redCount: 2,
  },
  "S17 kopya blok (8 satırlık pencere, 3 ya da daha çok yer)": {
    rule: structure.duplicateBlocks,
    baseline: "s17-duplicate-blocks",
    red: { "features/x/a.ts": dupFile, "features/x/b.ts": dupFile, "features/y/c.ts": dupFile },
    redCount: 3,
  },
  "veri girişi formu react-hook-form ile": {
    rule: (root) => structure.formsWithoutHookForm(root).filter((h) => !allowedForm(h)),
    baseline: "forms",
    red: {
      "features/x/components/a.tsx": "export function A() { return <form onSubmit={save} /> }\n",
      "features/x/components/b.tsx":
        'import { useForm } from "react-hook-form"\nexport function B() { return <form /> }\n',
      "features/x/components/c.tsx": "export function C() { return <Child onSubmit={save} /> }\n",
    },
    redCount: 1,
  },
  "saat dilimi değişmezi ön yüzde yok": {
    rule: style.timezoneLiterals,
    red: { "features/x/a.ts": '// Europe/Istanbul yorumda sayılmaz\nexport const tz = "Europe/Istanbul"\n' },
    redCount: 1,
  },
  "sıralanan tablo TanStack Table ile": {
    rule: structure.handSortedTables,
    baseline: "sorted-tables",
    red: {
      "features/x/components/a.tsx": [
        "export function A({ rows }: { rows: number[] }) {",
        "  const sorted = [...rows].sort()",
        "  return <Table><TableHead onClick={flip}>x</TableHead>{sorted}</Table>",
        "}",
      ].join("\n"),
      "features/x/components/b.tsx":
        "export function B({ rows }: { rows: number[] }) { return <table>{rows.sort()}</table> }\n",
    },
    redCount: 1,
  },
}

describe("ön yüz kod standardı ve taban listeleri (DZ2 C2, ADR-094)", () => {
  for (const [title, { rule, baseline, red, redCount }] of Object.entries(CASES)) {
    it(`${title}: bulunan küme tabanla tam eşit`, () => {
      const hits = rule(SRC)
      if (baseline) expect(baselineDiff(baseline, hits)).toEqual([])
      else expect(hits).toEqual([])
    })

    it(`${title}: ihlalli örnek kırmızı`, () => {
      expect(inSample(red, rule)).toHaveLength(redCount)
    })
  }

  it("izin listeleri tavanı aşmaz (ADR-094 eki) ve girdilerin dosyası var", () => {
    expect(DIALOG_ALLOWLIST.length).toBeLessThanOrEqual(1)
    expect(FORM_ALLOWLIST.filter((a) => !a.component).length).toBeLessThanOrEqual(3)
    expect(FORM_ALLOWLIST.filter((a) => a.component).map((a) => a.component)).toEqual(["ActionNote"])
    const files = [...DIALOG_ALLOWLIST, ...FORM_ALLOWLIST.map((a) => a.file)]
    expect(files.filter((f) => !existsSync(join(SRC, f)))).toEqual([])
  })
})
