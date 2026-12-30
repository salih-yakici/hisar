/**
 * Önerilen varsayılan kısıtlar (`infra/limits.toml`): kurumun değeri `/tenants/me` yüklenene kadar kullanılır; asıl
 * denetim sunucuda. Tek dosya (DZ5 adım 1).
 */
import type { components } from "@/lib/api-types.gen"

export type TenantLimits = components["schemas"]["TenantLimitsOut"]

export const TENANT_LIMITS_DEFAULT: TenantLimits = {
  assistant_prompt_max_chars: 20000,
  resource_groups_max: 20,
  group_depth_max: 4,
  group_sso_rules_max: 5,
  tools_per_assistant: 6,
  delegates_per_assistant: 3,
  skills_per_assistant: 20,
  mcp_per_assistant: 25,
  skill_body_max_chars: 20000,
  skill_files_max: 10,
  // Ek dosyaların toplamı (DYS): skill düzenleyici; yanıtta ek alan
  skill_total_max_bytes: 262144,
  voice_call_analysis: 1,
  skill_format_body_max_chars: 1500,
  // Koruma (KS): yanıtta ek alan; profil, kural, konu ve Dene metni sınırları
  guard_profiles_per_tenant: 20,
  guardrail_rules_per_tenant: 30,
  guard_topics_per_profile: 10,
  guard_check_max_chars: 20000,
  // Sunum şablonları (SM): Ayarlar › Kurum › Sunum şablonları; yanıtta ek alan
  presentation_templates_per_tenant: 10,
  presentation_template_max_bytes: 20971520,
  presentation_logo_max_bytes: 2097152,
  // Kurum logosu (IKK): kurulum ve Ayarlar › Kurum; yanıtta ek alan
  tenant_logo_max_bytes: 2097152,
  // Kurumda sunum hazırlama (GY 9e, K4): 1 açık; sihirbaz kartı ve genel sohbet notu okur
  presentations_allowed: 1,
  // Sohbette resim (GR, K4): 1 açık; Ayarlar › Kurum anahtarı ve sohbet ek notu okur
  image_input_allowed: 1,
  // Plan (PY): sihirbazda iş akışı satır sınırı
  plan_steps_per_run: 8,
  // Portal sohbetinde bir iletinin metni (GSA K4): yazma alanının sayacı ve aşımı; yanıtta ek alan
  chat_message_max_chars: 60000,
  // Kişisel projeler (KPA): kişi başına proje (0 = kurumda kapalı), talimat uzunluğu ve projedeki hazır prompt (PPY;
  // 0 = eklenemez), proje başına paylaşım (0 = paylaşım kapalı); yanıtta ek alan
  projects_per_user: 20,
  project_instructions_chars: 20000,
  project_prompts_max: 20,
  project_shares_max: 50,
  // Koşu ayrıntısı kaydı (KAY): Ayarlar kartında önerilen süre ve görev kaydının süresi; yanıtta ek alan
  run_detail_retention_days: 30,
  api_run_retention_days: 30,
}
