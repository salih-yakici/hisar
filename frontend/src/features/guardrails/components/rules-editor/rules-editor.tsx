/** Kural düzenleyici (profil ve taban aynı ızgara, KS): kategoriler, KVKK varlıkları, yasak konular, kelime / kalıp
 * kuralları ve kapsam. `floor` verilirse tabandaki kurallar kilitli gösterilir (profil gevşetemez). Hedef `isFloor`:
 * tabanda konu eyleminde Yönlendir yok (KYR). */
import { useTranslation } from "react-i18next"

import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { GuardRules, GuardStatus } from "../../types"
import { CategoryGrid } from "./category-grid"
import { CustomRules } from "./custom-rules"
import { EntityList } from "./entity-list"
import { ScopeToggle } from "./scope-toggle"
import { TopicsEditor } from "./topics-editor"

export function RulesEditor({
  value,
  onChange,
  status,
  floor,
  canManage,
  errors,
  isFloor = false,
}: {
  value: GuardRules
  onChange: (next: GuardRules) => void
  status: GuardStatus
  floor?: GuardRules
  canManage: boolean
  /** Liste kısıtı hataları (şema) */
  errors?: { custom?: string; topics?: string }
  /** Tabanın kendisi düzenleniyor: doküman kapsamı yazılmamışsa kapalı (profilde açık) */
  isFloor?: boolean
}) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const disabled = !canManage
  // Tabanın açtığı kapsam profilde kapatılamaz (tabanda doküman kapsamı yazılmamışsa kapalı)
  const floorDocs = floor?.scan_documents === true
  const floorOutput = floor?.scan_output === true
  return (
    <div className="flex min-w-0 flex-col gap-8">
      <CategoryGrid value={value} floor={floor} onChange={onChange} disabled={disabled} />
      <EntityList
        pack={status.entities}
        packName={status.pack_name}
        value={value}
        floor={floor}
        onChange={onChange}
        disabled={disabled}
      />
      <TopicsEditor
        topics={value.topics ?? []}
        floorTopics={floor?.topics}
        max={limits.guard_topics_per_profile}
        onChange={(topics) => onChange({ ...value, topics })}
        canManage={canManage}
        error={errors?.topics}
        target={isFloor ? "floor" : "profile"}
      />
      <CustomRules
        rules={value.custom ?? []}
        floorRules={floor?.custom}
        max={limits.guardrail_rules_per_tenant}
        onChange={(custom) => onChange({ ...value, custom })}
        canManage={canManage}
        error={errors?.custom}
      />
      <section aria-labelledby="guard-scope" className="flex flex-col gap-3">
        <h3 id="guard-scope" className="text-base font-semibold">
          {t("Kapsam")}
        </h3>
        <ScopeToggle
          checked={floorDocs || (value.scan_documents ?? !isFloor)}
          onChange={(v) => onChange({ ...value, scan_documents: v })}
          disabled={disabled || floorDocs}
          locked={floorDocs}
          title={t("Doküman parçalarında da uygula")}
          body={t(
            "Asistanın dokümanlardan bulduğu metinler de modele gitmeden işlenir. Kapalıysa yalnızca kullanıcının yazdığı."
          )}
        />
        <ScopeToggle
          checked={floorOutput || value.scan_output}
          onChange={(v) => onChange({ ...value, scan_output: v })}
          disabled={disabled || floorOutput}
          locked={floorOutput}
          title={t("Model cevaplarını da tara")}
          body={t("Kişisel veri ve kelime kuralları cevap kullanıcıya dönmeden de uygulanır.")}
        />
        {!isFloor && (
          <p className="text-xs text-muted-foreground">
            {t(
              "Araç çağrılarına giden değerler maskelenmez; çıktı taraması açıksa yalnızca engel kuralları uygulanır."
            )}
          </p>
        )}
      </section>
    </div>
  )
}
