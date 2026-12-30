/**
 * Kurum kısıtlarının okunur adı, birimi ve tek biçimleyicisi (docs/11). Operatör konsolu bütün kısıtları, kurum
 * ayarları yalnızca `CUSTOMER_LIMITS`'i gösterir (platform iç ayarları — GPU, giriş sınırı — müşteriye gösterilmez).
 * 0 değeri "sınırsız" (sayı ve token kısıtları), bayt `formatBytes`, açma / kapama bayrağı (`flag`) "açık" / "kapalı";
 * 0'ı "kapalı" olan sayı (`count_off`, ör. plana geçiş eşiği) "kapalı".
 */
import { formatBytes, formatNumber } from "@/lib/format"
import { k, translate } from "@/lib/i18n"

type LimitUnit =
  "count" | "count_off" | "tokens" | "bytes" | "per_minute" | "per_hour" | "per_day" | "days" | "seconds" | "flag"

const LIMIT_LABELS = {
  chat_history_tokens: { label: k("Sohbet geçmişi penceresi"), unit: "tokens" },
  chat_message_max_chars: { label: k("Sohbette bir iletinin uzunluğu (karakter)"), unit: "count" },
  request_input_tokens: { label: k("İstek başına girdi"), unit: "tokens" },
  request_output_tokens: { label: k("İstek başına çıktı"), unit: "tokens" },
  agent_max_turns: { label: k("Ajan tur sınırı"), unit: "count" },
  agent_tool_calls_per_run: { label: k("Koşu başına araç çağrısı (0 = sınırsız)"), unit: "count" },
  agent_calls_per_tool: { label: k("Koşuda aynı aracın çağrısı (0 = sınırsız)"), unit: "count" },
  memory_enabled: { label: k("Bellek açık (1/0)"), unit: "count" },
  memory_items_per_scope: { label: k("Kullanıcı ya da asistan başına not"), unit: "count" },
  memory_note_chars: { label: k("Notun uzunluğu (karakter)"), unit: "count" },
  memory_recall_top_k: { label: k("Koşu başında bağlama giren not"), unit: "count" },
  memory_min_score_pct: { label: k("Bellek benzerlik eşiği (%)"), unit: "count" },
  memory_retention_days: { label: k("Notun saklama süresi"), unit: "days" },
  context_summary_trigger_pct: { label: k("Özet eşiği: bağlam bütçesinin yüzdesi (0 = kapalı)"), unit: "count" },
  context_summary_keep_pct: { label: k("Özetten sonra aynen kalan kısım: özet eşiğinin yüzdesi"), unit: "count" },
  context_summary_tokens: { label: k("Özetin en çok uzunluğu"), unit: "tokens" },
  agent_concurrency: { label: k("Eşzamanlı asistan"), unit: "count" },
  agent_queue_wait_s: { label: k("Sırada bekleme (sohbet)"), unit: "seconds" },
  agent_queue_wait_background_s: { label: k("Sırada bekleme (arka plan)"), unit: "seconds" },
  // Kod çalıştırma sırası (CAK): aynı anda komut çalıştıran sandbox; açık bekleyen sandbox `sandbox_concurrency`
  sandbox_active_per_tenant: { label: k("Aynı anda çalışan kod (kurum)"), unit: "count" },
  sandbox_active_total: { label: k("Aynı anda çalışan kod (platform)"), unit: "count" },
  sandbox_queue_wait_s: { label: k("Sırada bekleme (kod çalıştırma)"), unit: "seconds" },
  tool_call_timeout_s: { label: k("Araç zaman aşımı"), unit: "seconds" },
  context_chunks: { label: k("Aramada en çok parça"), unit: "count" },
  conversation_messages_max: { label: k("Konuşma başına ileti"), unit: "count" },
  conversation_steps_chars: { label: k("Cevabın saklanan araç adımları (karakter, 0 = saklanmaz)"), unit: "count_off" },
  conversation_retention_days: { label: k("Konuşma saklama"), unit: "days" },
  team_tpm: { label: k("Dakikada token (kurum)"), unit: "tokens" },
  team_rpm: { label: k("Dakikada istek (kurum)"), unit: "count" },
  agent_calls_per_minute: { label: k("Dakikada asistan çağrısı (portal)"), unit: "per_minute" },
  search_per_minute: { label: k("Dakikada arama (kurum geneli; portal ve API birlikte)"), unit: "per_minute" },
  upload_per_hour: { label: k("Saatte yükleme"), unit: "per_hour" },
  eval_runs_per_day: { label: k("Günde değerlendirme"), unit: "count" },
  collections_per_tenant: { label: k("Koleksiyon"), unit: "count" },
  documents_per_collection: { label: k("Koleksiyon başına doküman"), unit: "count" },
  document_max_bytes: { label: k("Doküman boyutu"), unit: "bytes" },
  chunks_per_tenant: { label: k("Toplam parça"), unit: "count" },
  assistants_per_tenant: { label: k("Asistan"), unit: "count" },
  tools_per_assistant: { label: k("Asistan başına araç"), unit: "count" },
  skills_per_assistant: { label: k("Asistan başına skill"), unit: "count" },
  assistant_prompt_max_chars: { label: k("Asistan talimatı (karakter)"), unit: "count" },
  mcp_connections_per_tenant: { label: k("MCP bağlantısı"), unit: "count" },
  mcp_per_assistant: { label: k("Asistan başına bağlı sistem"), unit: "count" },
  tools_selected_per_run: { label: k("Çalıştırmada modele verilen araç"), unit: "count" },
  browser_result_chars: { label: k("Tarayıcı sonucunun modele giden metni (karakter)"), unit: "count" },
  document_result_chars: { label: k("Doküman okumasının modele giden metni (karakter)"), unit: "count" },
  code_output_chars: { label: k("Kod çıktısının modele giden kısmı (karakter)"), unit: "count" },
  attachment_tool_reserve_tokens: { label: k("Ek varken doküman araçlarına bırakılan pay"), unit: "tokens" },
  mcp_schema_budget_pct: { label: k("Bağlı sistem araç şemalarının girdi bütçesindeki payı (%)"), unit: "count" },
  search_tools_results: { label: k("Araç aramasının açtığı en çok araç"), unit: "count" },
  guardrail_rules_per_tenant: { label: k("Koruma kuralı"), unit: "count" },
  eval_cases_per_assistant: { label: k("Asistan başına değerlendirme sorusu"), unit: "count" },
  deleted_retention_days: { label: k("Silinenler'de bekleme"), unit: "days" },
  users_per_tenant: { label: k("Kullanıcı"), unit: "count" },
  invites_per_day: { label: k("Günde davet"), unit: "per_day" },
  tenant_roles_max: { label: k("Kurum rolü"), unit: "count" },
  tenant_groups_max: { label: k("Grup"), unit: "count" },
  role_permissions_max: { label: k("Rol başına izin"), unit: "count" },
  group_sso_values_max: { label: k("Grup başına SSO değeri"), unit: "count" },
  group_sso_rules_max: { label: k("SSO kuralında koşul"), unit: "count" },
  group_depth_max: { label: k("Grup ağacının derinliği"), unit: "count" },
  resource_groups_max: { label: k("Kaynak başına kademe başına grup"), unit: "count" },
  keys_per_tenant: { label: k("API anahtarı"), unit: "count" },
  key_create_per_day: { label: k("Günde anahtar oluşturma"), unit: "per_day" },
  user_monthly_tokens: { label: k("Kişi başına aylık token (0 = sınırsız)"), unit: "tokens" },
  user_budget_warn_pct: { label: k("Kişiye uyarı eşiği (%)"), unit: "count" },
  value_minutes_per_run: { label: k("Değer raporu: bir işin önerilen kazancı (dk)"), unit: "count" },
  stt_file_max_bytes: { label: k("Ses API'si: ses dosyası boyutu"), unit: "bytes" },
  tts_input_chars: { label: k("Ses API'si: seslendirme metni (karakter)"), unit: "count" },
  voice_lexicon_entries_per_tenant: { label: k("Ses sözlüğü kaydı"), unit: "count" },
  voice_profiles_per_tenant: { label: k("Kurum sesi (klon)"), unit: "count" },
  voice_sample_min_seconds: { label: k("Klon örnek kaydı en az"), unit: "seconds" },
  voice_sample_max_seconds: { label: k("Klon örnek kaydı en çok"), unit: "seconds" },
  voice_consent_link_hours: { label: k("Rıza bağlantısının ömrü (saat)"), unit: "count" },
  voice_synthesis_retention_days: { label: k("Seslendirme kaydı saklama"), unit: "days" },
  voice_calls_concurrent_per_tenant: { label: k("Aynı anda sesli görüşme"), unit: "count" },
  voice_call_max_minutes: { label: k("Sesli görüşme üst süresi (dk)"), unit: "count" },
  voice_call_retention_days: { label: k("Sesli görüşme metni saklama"), unit: "days" },
  voice_call_analysis: { label: k("Sesli görüşme analizi (1 açık, 0 kapalı)"), unit: "count" },
  voice_call_outcome_retention_days: { label: k("Görüşme sonucu saklama"), unit: "days" },
  voice_outcomes_page_max: { label: k("Görüşme sonucu listesinde sayfa başına kayıt"), unit: "count" },
  voice_call_turns_max: { label: k("Sesli görüşmede saklanan en çok tur"), unit: "count" },
  voice_call_transcript_chars: { label: k("Sesli görüşmenin saklanan metni (karakter)"), unit: "count" },
  voice_speaker_check: { label: k("Konuşmacı doğrulama (1 açık, 0 kapalı)"), unit: "count" },
  voice_speaker_threshold_pct: { label: k("Konuşmacı doğrulama eşiği (yüzde)"), unit: "count" },
  voice_speaker_enroll_ms: { label: k("Konuşmacı kaydı süresi (ms)"), unit: "count" },
  voice_speaker_window_ms: { label: k("Konuşmacı karar penceresi (ms)"), unit: "count" },
  voice_speaker_min_ms: { label: k("Denetlenen en kısa konuşma (ms)"), unit: "count" },
  voice_speaker_reject_streak: { label: k("Konuşmacı doğrulamayı kapatan art arda ret"), unit: "count" },
  voice_design_candidates_per_hour: { label: k("Ses tasarlama: saatte aday"), unit: "count" },
  voice_previews_per_hour: { label: k("Ses dinleme: kişi başına saatte örnek"), unit: "count" },
  voice_batch_files_max: { label: k("Toplu işte en çok kayıt"), unit: "count" },
  voice_batches_per_tenant: { label: k("Bitmemiş toplu iş"), unit: "count" },
  voice_batch_retention_days: { label: k("Toplu iş saklama"), unit: "days" },
  voice_batch_concurrency: { label: k("Aynı anda toplu iş (platform)"), unit: "count" },
  voice_batch_window_start: { label: k("Gece penceresi başı (saat)"), unit: "count" },
  voice_batch_window_end: { label: k("Gece penceresi sonu (saat)"), unit: "count" },
  voice_batch_analysis_chars: { label: k("Analize giden transkript (karakter)"), unit: "count" },
  tasks_per_tenant: { label: k("Görev (0 = kurumda kapalı)"), unit: "count" },
  tasks_per_user: { label: k("Kullanıcı başına görev"), unit: "count" },
  task_runs_per_day: { label: k("Günde görev koşusu"), unit: "count" },
  task_triggers_per_hour: { label: k("Görev başına saatte olay"), unit: "count" },
  task_approval_ttl_s: { label: k("Görev onayının ömrü"), unit: "seconds" },
  task_failures_to_pause: { label: k("Kaç hatada görev dursun (1–5)"), unit: "count" },
  task_auto_writes_per_run: { label: k("Kademe 3: koşu başına onaysız yazma"), unit: "count" },
  task_auto_writes_per_day: { label: k("Kademe 3: günde onaysız yazma"), unit: "count" },
  task_auto_dedupe_h: { label: k("Kademe 3: aynı işlem tekrar koruması (saat)"), unit: "count" },
  subtasks_per_run: { label: k("Koşu başına alt görev (0 = sınırsız)"), unit: "count" },
  run_token_budget: { label: k("Koşu başına jeton bütçesi (0 = sınırsız)"), unit: "tokens" },
  subtask_output_chars: { label: k("Alt görev sonucunun uzunluğu (karakter)"), unit: "count" },
  // Plan (PY): bütçe ve plana geçiş; plan kısıtlarında 0 kabul edilmez (alt sınır 1), geçişte 0 = kapalı
  plan_steps_per_run: { label: k("Koşu başına plan adımı (yeniden plan dahil)"), unit: "count" },
  plan_timeout_s: { label: k("Planın en uzun süresi"), unit: "seconds" },
  plan_token_budget: { label: k("Planın jeton bütçesi"), unit: "tokens" },
  plan_escalate_after_calls: {
    label: k("Plansız işte plana geçmeden önceki araç çağrısı (0 = kapalı)"),
    unit: "count_off",
  },
  task_auto_failures_to_lower: { label: k("Kademe 3: kaç hatada iner"), unit: "count" },
  task_autonomy_min_score: { label: k("Kademe 3: ölçüm en az (%)"), unit: "count" },
  task_autonomy_max_unstable_pct: { label: k("Kademe 3: kararsız en çok (%)"), unit: "count" },
  task_autonomy_min_repeats: { label: k("Kademe 3: ölçüm tekrarı en az"), unit: "count" },
  task_autonomy_eval_max_age_days: { label: k("Kademe 3: ölçüm yaşı en çok"), unit: "days" },
  task_autonomy_cases_per_tool: { label: k("Kademe 3: araç başına soru"), unit: "count" },
  task_full_min_days: { label: k("Kademe 4: kademe 3'te en az"), unit: "days" },
  task_full_min_auto_writes: { label: k("Kademe 4: en az onaysız yazma"), unit: "count" },
  task_full_max_failure_pct: { label: k("Kademe 4: hata en çok (%)"), unit: "count" },
  task_full_max_lowerings: { label: k("Kademe 4: iniş en çok"), unit: "count" },
  task_full_min_score: { label: k("Kademe 4: ölçüm en az (%)"), unit: "count" },
  task_full_autonomy_allowed: { label: k("Kademe 4 izinli (1/0)"), unit: "count" },
  task_tpm: { label: k("Görev: dakikada token"), unit: "tokens" },
  task_run_max_spend_cents: { label: k("Görev: harcama sınırı (kuruş)"), unit: "count" },
  task_memory_items: { label: k("Görev belleği: en çok kayıt"), unit: "count" },
  web_search_allowed: { label: k("Asistanlar internette arayabilir"), unit: "flag" },
  web_searches_per_month: { label: k("Aylık web araması (kurum geneli)"), unit: "count" },
  presentations_allowed: { label: k("Asistanlar sunum hazırlayabilir"), unit: "flag" },
  image_input_allowed: { label: k("Sohbette resim açık"), unit: "flag" },
  presentation_template_max_bytes: { label: k("Sunum şablonu dosyası en çok"), unit: "bytes" },
  presentation_template_unpacked_max_bytes: { label: k("Sunum şablonunun açılmış boyutu en çok"), unit: "bytes" },
  presentation_templates_per_tenant: { label: k("Sunum şablonu (kurum)"), unit: "count" },
  tenant_logo_max_bytes: { label: k("Kurum logosu en çok"), unit: "bytes" },
  presentation_logo_max_bytes: { label: k("Şablon logosu en çok"), unit: "bytes" },
  presentation_slides_max: { label: k("Sunumda en çok slayt"), unit: "count" },
  presentation_render_timeout_s: { label: k("Sunum çiziminin üst süresi"), unit: "seconds" },
  // Kişisel proje alanı (KPA): kullanıcı başına proje, 0 = kurumda kapalı; talimatın uzunluğu, 0 = talimat yazılamaz
  // (ikisi de count_off: 0 "sınırsız" değil)
  projects_per_user: { label: k("Kullanıcı başına proje (0 = kurumda kapalı)"), unit: "count_off" },
  project_instructions_chars: { label: k("Proje talimatı (karakter; 0 = talimat yazılamaz)"), unit: "count_off" },
  // Hazır prompt'lar (PPY): proje başına; 0 = eklenemez
  project_prompts_max: { label: k("Proje başına hazır prompt (0 = eklenemez)"), unit: "count_off" },
  // Proje paylaşımı (PPY): 0 = bütün paylaşımlar etkisiz (silinmez); "tüm kurum" sayıya girmez
  project_shares_max: { label: k("Proje başına paylaşım: kişi ve grup (0 = paylaşım kapalı)"), unit: "count_off" },
  project_share_search_per_minute: {
    label: k("Proje paylaşımında kişi araması: kişi başına dakikada"),
    unit: "per_minute",
  },
  // Bağlantı sağlığı (ARC): aralıkta 0 = otomatik yoklama kapalı (count_off)
  connection_health_interval_min: {
    label: k("Bağlı sistemlerin otomatik denetim aralığı (dk; 0 = kapalı)"),
    unit: "count_off",
  },
  connection_slow_ms: { label: k("Bağlı sistem bundan geç cevap verirse yavaş sayılır (ms)"), unit: "count" },
  connection_check_timeout_s: { label: k("Bağlantı denetiminde tek çağrının üst süresi"), unit: "seconds" },
  connection_checks_per_hour: { label: k("Kurumun saatte bağlantı denetimi"), unit: "per_hour" },
  // Koşu ayrıntısı kaydı (KAY): ilk ikisi kurumun kararı; kurulum anahtarı ayrı (RUN_DETAIL_ENABLED)
  run_detail_allowed: { label: k("Koşu ayrıntısı kaydı açık"), unit: "flag" },
  run_detail_retention_days: { label: k("Koşu ayrıntısı saklama"), unit: "days" },
  run_detail_text_chars: { label: k("Koşu ayrıntısında bir metnin uzunluğu (karakter)"), unit: "count" },
  run_detail_run_chars: { label: k("Koşu başına saklanan ayrıntı (karakter)"), unit: "count" },
} as const

export type LimitKey = keyof typeof LIMIT_LABELS

const isLimitKey = (key: string): key is LimitKey => key in LIMIT_LABELS

/** Kısıtın okunur adı (çevrilmiş); bilinmeyen anahtar olduğu gibi. */
export const limitLabel = (key: string) => (isLimitKey(key) ? translate(LIMIT_LABELS[key].label) : key)

/** Müşteriye gösterilen kısıtlar; sıra = ekrandaki sıra. */
const CUSTOMER_LIMITS: readonly LimitKey[] = [
  "request_output_tokens",
  "request_input_tokens",
  "keys_per_tenant",
  "key_create_per_day",
  "users_per_tenant",
  "invites_per_day",
  "agent_calls_per_minute",
  "agent_concurrency",
  "search_per_minute",
  "collections_per_tenant",
  "documents_per_collection",
  "document_max_bytes",
  "upload_per_hour",
  "web_search_allowed",
  "web_searches_per_month",
  "presentations_allowed",
  "image_input_allowed",
]

/** Tek biçimleyici: birimiyle, seçili dilde; 0 sayı / token kısıtında "sınırsız". */
export function formatLimit(key: string, value: number): string {
  const unit: LimitUnit = isLimitKey(key) ? LIMIT_LABELS[key].unit : "count"
  if (unit === "flag") return value ? translate("açık") : translate("kapalı")
  if (unit === "count_off" && value === 0) return translate("kapalı")
  if (value === 0 && (unit === "count" || unit === "tokens")) return translate("sınırsız")
  const n = formatNumber(value)
  switch (unit) {
    case "tokens":
      return `${n}\u00a0${translate("token")}`
    case "bytes":
      return formatBytes(value)
    case "per_minute":
      return `${n}\u00a0/\u00a0${translate("dakika")}`
    case "per_hour":
      return `${n}\u00a0/\u00a0${translate("saat")}`
    case "per_day":
      return `${n}\u00a0/\u00a0${translate("gün")}`
    case "days":
      return translate("{{n}} gün", { n })
    case "seconds":
      return translate("{{n}} sn", { n })
    default:
      return n
  }
}

/** Kısıt satırları: yalnızca istenen (varsayılan: kurum ayarlarında müşteriye açık olanlar) ve yanıtta olanlar. */
export function customerLimits(limits: Record<string, number>, keys: readonly LimitKey[] = CUSTOMER_LIMITS) {
  return keys
    .filter((key) => key in limits)
    .map((key) => ({
      key,
      label: LIMIT_LABELS[key].label,
      value: formatLimit(key, limits[key]),
    }))
}
