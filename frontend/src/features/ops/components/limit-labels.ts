/** Kurum kısıtlarının okunur adı, birimi ve gösterimi (operatör konsolu). */
import { numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"

/** Kısıtın okunur adı ve birimi (anahtar backend'den; açıklama çeviri anahtarı). */
export const LABELS: Record<string, [string, "tokens" | "bytes" | "days" | "seconds" | "count"]> = {
  chat_history_tokens: [k("Sohbet geçmişi penceresi"), "tokens"],
  request_input_tokens: [k("İstek başına girdi"), "tokens"],
  request_output_tokens: [k("İstek başına çıktı"), "tokens"],
  agent_max_turns: [k("Ajan tur sınırı"), "count"],
  agent_tool_calls_per_run: [k("Koşu başına araç çağrısı (0 = sınırsız)"), "count"],
  agent_calls_per_tool: [k("Koşuda aynı aracın çağrısı (0 = sınırsız)"), "count"],
  memory_enabled: [k("Bellek açık (1/0)"), "count"],
  memory_items_per_scope: [k("Kullanıcı ya da asistan başına not"), "count"],
  memory_note_chars: [k("Notun uzunluğu (karakter)"), "count"],
  memory_recall_top_k: [k("Koşu başında bağlama giren not"), "count"],
  memory_min_score_pct: [k("Bellek benzerlik eşiği (%)"), "count"],
  memory_retention_days: [k("Notun saklama süresi"), "days"],
  context_summary_trigger_pct: [k("Özet eşiği: bağlam bütçesinin yüzdesi (0 = kapalı)"), "count"],
  context_summary_keep: [k("Özetten sonra kalan son ileti"), "count"],
  context_summary_tokens: [k("Özetin en çok uzunluğu"), "tokens"],
  agent_concurrency: [k("Eşzamanlı asistan"), "count"],
  agent_queue_wait_s: [k("Sırada bekleme (sohbet)"), "seconds"],
  agent_queue_wait_background_s: [k("Sırada bekleme (arka plan)"), "seconds"],
  tool_call_timeout_s: [k("Araç zaman aşımı"), "seconds"],
  context_chunks: [k("Aramada en çok parça"), "count"],
  conversation_messages_max: [k("Konuşma başına ileti"), "count"],
  conversation_retention_days: [k("Konuşma saklama"), "days"],
  team_tpm: [k("Dakikada token (kurum)"), "tokens"],
  team_rpm: [k("Dakikada istek (kurum)"), "count"],
  agent_calls_per_minute: [k("Dakikada asistan çağrısı (portal)"), "count"],
  search_per_minute: [k("Dakikada arama"), "count"],
  upload_per_hour: [k("Saatte yükleme"), "count"],
  eval_runs_per_day: [k("Günde değerlendirme"), "count"],
  collections_per_tenant: [k("Koleksiyon"), "count"],
  documents_per_collection: [k("Koleksiyon başına doküman"), "count"],
  document_max_bytes: [k("Doküman boyutu"), "bytes"],
  chunks_per_tenant: [k("Toplam parça"), "count"],
  assistants_per_tenant: [k("Asistan"), "count"],
  tools_per_assistant: [k("Asistan başına araç"), "count"],
  skills_per_assistant: [k("Asistan başına skill"), "count"],
  assistant_prompt_max_chars: [k("Asistan talimatı (karakter)"), "count"],
  mcp_connections_per_tenant: [k("MCP bağlantısı"), "count"],
  mcp_per_assistant: [k("Asistan başına bağlı sistem"), "count"],
  tools_selected_per_run: [k("Çalıştırmada modele verilen araç"), "count"],
  guardrail_rules_per_tenant: [k("Koruma kuralı"), "count"],
  eval_cases_per_assistant: [k("Asistan başına değerlendirme sorusu"), "count"],
  users_per_tenant: [k("Kullanıcı"), "count"],
  invites_per_day: [k("Günde davet"), "count"],
  keys_per_tenant: [k("API anahtarı"), "count"],
  key_create_per_day: [k("Günde anahtar oluşturma"), "count"],
  user_monthly_tokens: [k("Kişi başına aylık token (0 = sınırsız)"), "tokens"],
  user_budget_warn_pct: [k("Kişiye uyarı eşiği (%)"), "count"],
  value_minutes_per_run: [k("Değer raporu: bir işin önerilen kazancı (dk)"), "count"],
  tasks_per_tenant: [k("Görev (0 = kurumda kapalı)"), "count"],
  tasks_per_user: [k("Kullanıcı başına görev"), "count"],
  task_runs_per_day: [k("Günde görev koşusu"), "count"],
  task_triggers_per_hour: [k("Görev başına saatte olay"), "count"],
  task_approval_ttl_s: [k("Görev onayının ömrü"), "seconds"],
  task_failures_to_pause: [k("Kaç hatada görev dursun (1–5)"), "count"],
  task_auto_writes_per_run: [k("Kademe 3: koşu başına onaysız yazma"), "count"],
  task_auto_writes_per_day: [k("Kademe 3: günde onaysız yazma"), "count"],
  task_auto_dedupe_h: [k("Kademe 3: aynı işlem tekrar koruması (saat)"), "count"],
  subtasks_per_run: [k("Koşu başına alt görev (0 = sınırsız)"), "count"],
  run_token_budget: [k("Koşu başına jeton bütçesi (0 = sınırsız)"), "tokens"],
  subtask_output_chars: [k("Alt görev sonucunun uzunluğu (karakter)"), "count"],
  task_auto_failures_to_lower: [k("Kademe 3: kaç hatada iner"), "count"],
  task_autonomy_min_score: [k("Kademe 3: ölçüm en az (%)"), "count"],
  task_autonomy_max_unstable_pct: [k("Kademe 3: kararsız en çok (%)"), "count"],
  task_autonomy_min_repeats: [k("Kademe 3: ölçüm tekrarı en az"), "count"],
  task_autonomy_eval_max_age_days: [k("Kademe 3: ölçüm yaşı en çok"), "days"],
  task_autonomy_cases_per_tool: [k("Kademe 3: araç başına soru"), "count"],
  task_full_min_days: [k("Kademe 4: kademe 3'te en az"), "days"],
  task_full_min_auto_writes: [k("Kademe 4: en az onaysız yazma"), "count"],
  task_full_max_failure_pct: [k("Kademe 4: hata en çok (%)"), "count"],
  task_full_max_lowerings: [k("Kademe 4: iniş en çok"), "count"],
  task_full_min_score: [k("Kademe 4: ölçüm en az (%)"), "count"],
  task_full_autonomy_allowed: [k("Kademe 4 izinli (1/0)"), "count"],
  task_tpm: [k("Görev: dakikada token"), "tokens"],
  task_run_max_spend_cents: [k("Görev: harcama sınırı (kuruş)"), "count"],
  task_memory_items: [k("Görev belleği: en çok kayıt"), "count"],
}

export function show(key: string, value: number): string {
  const unit = LABELS[key]?.[1] ?? "count"
  const nf = numberFormat()
  if (value === 0 && (unit === "count" || unit === "tokens")) return translate("sınırsız")
  if (unit === "bytes") return `${nf.format(Math.round(value / 1024 / 1024))} MB`
  if (unit === "tokens") return translate("{{n}} token", { n: nf.format(value) })
  if (unit === "days") return translate("{{n}} gün", { n: nf.format(value) })
  if (unit === "seconds") return translate("{{n}} sn", { n: nf.format(value) })
  return nf.format(value)
}
