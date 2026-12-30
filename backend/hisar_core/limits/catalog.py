"""Kısıt anahtarları ve kapsamları. Değerler burada DEĞİL (ANAYASA §7.10): infra/limits.toml."""
from enum import StrEnum

from hisar_core.permissions import Perm


class Scope(StrEnum):
    TENANT = "tenant"   # kiracı bazında değiştirilebilir
    GLOBAL = "global"   # yalnızca platform varsayılanı


class Limit(StrEnum):
    # global
    ACTIVE_TENANTS = "active_tenants"
    CONCURRENT_INGEST_JOBS = "concurrent_ingest_jobs"
    EMBED_BATCH_SIZE = "embed_batch_size"
    EMBED_BATCH_PAUSE_MS = "embed_batch_pause_ms"
    INGEST_PAUSE_QUEUE_DEPTH = "ingest_pause_queue_depth"
    LOGIN_PER_MINUTE_PER_IP = "login_per_minute_per_ip"
    SIGNUP_PER_HOUR_PER_IP = "signup_per_hour_per_ip"
    ARCHIVE_MAX_UNPACKED_BYTES = "archive_max_unpacked_bytes"
    ARCHIVE_MAX_MEMBERS = "archive_max_members"
    DBOS_RETENTION_DAYS = "dbos_retention_days"                   # H17: biten DBOS iş kayıtlarının saklaması
    AGENT_PROTOCOL_PAGE_MAX = "agent_protocol_page_max"           # AP: Agent Protocol listelerinde sayfa üst sınırı
    IDENTITY_OUTAGE_GRACE_S = "identity_outage_grace_s"           # SG F2: Keycloak kesintisinde izinlerin ek süresi
    GUARD_JUDGE_TIMEOUT_MS = "guard_judge_timeout_ms"             # KS: yargıç üst süresi; aşılırsa denetlenmedi
    SANDBOX_ACTIVE_TOTAL = "sandbox_active_total"                 # CAK: platformda aynı anda açılan / çalışan alan
    # tenant
    COLLECTIONS_PER_TENANT = "collections_per_tenant"
    DOCUMENTS_PER_COLLECTION = "documents_per_collection"
    DOCUMENT_MAX_BYTES = "document_max_bytes"
    CHUNKS_PER_TENANT = "chunks_per_tenant"
    REQUEST_INPUT_TOKENS = "request_input_tokens"
    REQUEST_OUTPUT_TOKENS = "request_output_tokens"
    CHAT_HISTORY_TOKENS = "chat_history_tokens"     # ADR-032: modele giden geçmiş penceresi
    AGENT_MAX_TURNS = "agent_max_turns"
    AGENT_TOOL_CALLS_PER_RUN = "agent_tool_calls_per_run"   # AM: koşu başına araç çağrısı; 0 = sınırsız
    AGENT_CALLS_PER_TOOL = "agent_calls_per_tool"           # AM: koşuda aynı aracın çağrısı (döngü); 0 = sınırsız
    AGENT_CONCURRENCY = "agent_concurrency"
    AGENT_QUEUE_WAIT_S = "agent_queue_wait_s"                       # ADR-087: kapı doluysa sohbet / API sırada bekler
    AGENT_QUEUE_WAIT_BACKGROUND_S = "agent_queue_wait_background_s"   # ADR-087: arka plan / görev koşusu sırada bekler
    TOOL_CALL_TIMEOUT_S = "tool_call_timeout_s"
    CONTEXT_CHUNKS = "context_chunks"
    TOOLS_PER_ASSISTANT = "tools_per_assistant"
    SKILLS_PER_ASSISTANT = "skills_per_assistant"           # KA: kayıtta denetlenir; düşürmek asistanı bozmaz
    ASSISTANT_PROMPT_MAX_CHARS = "assistant_prompt_max_chars"   # asistan talimatı (her turda modele gider)
    ASSISTANTS_PER_TENANT = "assistants_per_tenant"
    GUARDRAIL_RULES_PER_TENANT = "guardrail_rules_per_tenant"   # KS: profil (ve taban) başına özel kural
    GUARD_PROFILES_PER_TENANT = "guard_profiles_per_tenant"       # KS: kurumun koruma profilleri
    GUARD_TOPICS_PER_PROFILE = "guard_topics_per_profile"         # KS: profil (ve taban) başına yasak konu
    GUARD_CHECK_MAX_CHARS = "guard_check_max_chars"               # KS: denetlenen metnin üst sınırı (Dene, dış API)
    GUARD_CHECKS_PER_MINUTE = "guard_checks_per_minute"           # KS: dış koruma API'sinde kurumun dakikalık denetimi
    # SM (ADR-108): kurum sunum şablonu ve çizim (docgen)
    PRESENTATION_TEMPLATE_MAX_BYTES = "presentation_template_max_bytes"                    # yüklenen şablon dosyası
    PRESENTATION_TEMPLATE_UNPACKED_MAX_BYTES = "presentation_template_unpacked_max_bytes"  # açılmış paket (bomba)
    PRESENTATION_TEMPLATES_PER_TENANT = "presentation_templates_per_tenant"                # kurumun şablonları
    PRESENTATION_LOGO_MAX_BYTES = "presentation_logo_max_bytes"                            # şablon logosu
    PRESENTATION_SLIDES_MAX = "presentation_slides_max"                                    # sunum başına slayt
    PRESENTATION_RENDER_TIMEOUT_S = "presentation_render_timeout_s"                        # tek çizimin üst süresi
    TENANT_LOGO_MAX_BYTES = "tenant_logo_max_bytes"   # IKK: kurum logosu, yüklenen ham dosya
    PRESENTATIONS_ALLOWED = "presentations_allowed"   # GY 9e: 1 → kurumun asistanları sunum hazırlar (kurumun kararı)
    MCP_CONNECTIONS_PER_TENANT = "mcp_connections_per_tenant"
    SKILLS_PER_TENANT = "skills_per_tenant"               # ADR-045: kurumun kendi skill'leri
    SKILL_BODY_MAX_CHARS = "skill_body_max_chars"         # görev skill'i gövdesi (biçim: 1500 sabit üst)
    SKILL_FILES_MAX = "skill_files_max"                   # skill başına ek dosya
    SKILL_TOTAL_MAX_BYTES = "skill_total_max_bytes"       # skill başına ek dosyaların toplamı
    # Sandbox (ADR-042): kiracı kısıtı; sandbox-service ve vekil ayrıca platform tavanı uygular
    SANDBOX_CPU_MILLIS = "sandbox_cpu_millis"
    SANDBOX_MEMORY_MB = "sandbox_memory_mb"
    SANDBOX_PIDS = "sandbox_pids"
    SANDBOX_DISK_MB = "sandbox_disk_mb"
    SANDBOX_EXEC_TIMEOUT_S = "sandbox_exec_timeout_s"
    SANDBOX_SESSION_TTL_S = "sandbox_session_ttl_s"
    SANDBOX_CONCURRENCY = "sandbox_concurrency"           # aynı anda açık alan
    SANDBOX_ACTIVE_PER_TENANT = "sandbox_active_per_tenant"   # CAK: kurumda aynı anda açılan / komut çalıştıran alan
    SANDBOX_QUEUE_WAIT_S = "sandbox_queue_wait_s"         # CAK: bir kod çağrısının bütün sıra beklemelerinin toplamı
    SANDBOX_OUTPUT_FILES_MAX = "sandbox_output_files_max"
    SANDBOX_OUTPUT_MAX_BYTES = "sandbox_output_max_bytes"
    SANDBOX_OUTPUT_RETENTION_DAYS = "sandbox_output_retention_days"
    CHAT_ATTACHMENT_RAW_TTL_H = "chat_attachment_raw_ttl_h"
    # Çalıştırma API'si (ADR-046)
    API_RUN_RETENTION_DAYS = "api_run_retention_days"
    API_RUN_FILES_MAX = "api_run_files_max"               # /v1/runs girdi dosyası (sandbox input/)
    API_RUN_FILE_MAX_BYTES = "api_run_file_max_bytes"
    # Ajan değerlendirmesi, alt asistan (ADR-047)
    EVAL_REPEATS_MAX = "eval_repeats_max"                 # DG: değerlendirmede setin en çok tekrarı
    TASKS_PER_TENANT = "tasks_per_tenant"                 # OT O1: kurumun otonom görevi (0 = görevler kapalı)
    TASK_RUNS_PER_DAY = "task_runs_per_day"               # OT O1: kurumun günlük görev koşusu
    EVAL_MOCKS_PER_CASE = "eval_mocks_per_case"
    EVAL_MOCK_BYTES_PER_CASE = "eval_mock_bytes_per_case"
    EVAL_PATTERN_MAX_CHARS = "eval_pattern_max_chars"
    DELEGATES_PER_ASSISTANT = "delegates_per_assistant"
    DELEGATE_TIMEOUT_S = "delegate_timeout_s"
    DELEGATE_DEPTH_MAX = "delegate_depth_max"             # ADR-054: alt asistan zinciri (en çok 2)
    # ADR-054: Aynı turda aynı anda koşan alt asistan ve alt görev (toplam; koşunun kendi yuvası, kiracı kapısından
    # yer almaz); yer yoksa sırayla
    DELEGATE_PARALLEL_MAX = "delegate_parallel_max"
    # Ölçek: araç kataloğu ve seçimi, webhook (ADR-048)
    MCP_PER_ASSISTANT = "mcp_per_assistant"
    TOOLS_SELECTED_PER_RUN = "tools_selected_per_run"
    TOOL_SELECT_MIN_SCORE = "tool_select_min_score"       # yüzde (0–100): kosinüs benzerliği eşiği
    MCP_CATALOG_REFRESH_H = "mcp_catalog_refresh_h"
    WEBHOOKS_PER_TENANT = "webhooks_per_tenant"
    TOOL_RULES_PER_TENANT = "tool_rules_per_tenant"       # ADR-049: bağlı sistem araç kuralları
    AGENT_EMPTY_RETRIES = "agent_empty_retries"           # ADR-050: boş / geçersiz cevapta yeniden deneme
    AGENT_FALLBACK_ENABLED = "agent_fallback_enabled"     # ADR-050: 1 → yedek model denenir
    # AM2 (ADR-082): bağlam özeti — konuşma bütçenin bu yüzdesini aşınca eski kısım özetlenir
    CONTEXT_SUMMARY_TRIGGER_PCT = "context_summary_trigger_pct"
    CONTEXT_SUMMARY_KEEP_PCT = "context_summary_keep_pct"  # BGD: özetten sonra aynen kalan kısım, eşiğin yüzdesi
    CONTEXT_SUMMARY_TOKENS = "context_summary_tokens"     # özetin tavanı (çıktı token)
    # AM3 (ADR-083): alt görev; 0 = sınırsız, kurum Ayarlar'dan koyar
    SUBTASKS_PER_RUN = "subtasks_per_run"
    # AM5 (ADR-084): kullanıcı ve asistan belleği
    MEMORY_ENABLED = "memory_enabled"                     # 1: bellek açık; asistan ayarı ayrıca gerekir
    MEMORY_ITEMS_PER_SCOPE = "memory_items_per_scope"     # kullanıcı başına ya da asistan başına not
    MEMORY_NOTE_CHARS = "memory_note_chars"
    MEMORY_RECALL_TOP_K = "memory_recall_top_k"           # koşu başında bağlama giren not (kapsam başına)
    MEMORY_MIN_SCORE_PCT = "memory_min_score_pct"         # kosinüs benzerliği eşiği (yüzde)
    MEMORY_RETENTION_DAYS = "memory_retention_days"       # 0 = süresiz
    RUN_TOKEN_BUDGET = "run_token_budget"                 # koşu başına toplam jeton; aşılınca yeni alt görev yok
    SUBTASK_OUTPUT_CHARS = "subtask_output_chars"         # alt görev sonucunun orkestratöre giden kısmı
    # PY (planla-yürüt): plan bütçesi; plan için 0 kabul edilmez (BOUNDS alt sınırı 1)
    PLAN_STEPS_PER_RUN = "plan_steps_per_run"             # koşuda yürütülen en çok plan adımı (yeniden plan dahil)
    PLAN_TIMEOUT_S = "plan_timeout_s"                     # planın en uzun süresi (sn); oturum ömrünü aşamaz
    PLAN_TOKEN_BUDGET = "plan_token_budget"               # planın toplam jetonu (planlayıcı + adımlar + gözden geçirme)
    PLAN_ESCALATE_AFTER_CALLS = "plan_escalate_after_calls"   # plansız işte bu kadar araçtan sonra plan; 0 = kapalı
    API_OPERATIONS_PER_CONNECTION = "api_operations_per_connection"   # ADR-051: REST bağlantısında işlem
    API_RESPONSE_MAX_BYTES = "api_response_max_bytes"     # ADR-051: köprünün okuduğu yanıt
    API_CALL_TIMEOUT_S = "api_call_timeout_s"             # ADR-051: tek REST çağrısı
    # ARC: bağlantı sağlığı (ADR-051 eki)
    CONNECTION_HEALTH_INTERVAL_MIN = "connection_health_interval_min"   # MCP yoklama aralığı (dk); 0 = kapalı
    CONNECTION_SLOW_MS = "connection_slow_ms"             # bundan uzun süren yanıt "yavaş"
    CONNECTION_CHECK_TIMEOUT_S = "connection_check_timeout_s"   # tek denetim çağrısının süresi
    CONNECTION_CHECKS_PER_HOUR = "connection_checks_per_hour"   # kurumun saatte "Şimdi denetle" sayısı
    SANDBOX_DOMAINS_PER_TENANT = "sandbox_domains_per_tenant"   # ADR-053: sandbox ağ izin listesi
    BROWSER_RESULT_CHARS = "browser_result_chars"               # TA: tarayıcı aracı sonucu (sayfa ağacı) modele
    # DZ4 adım 6 (K2): modelin bağlamına göre ayarlanan araç sonucu ve bağlam payları
    DOCUMENT_RESULT_CHARS = "document_result_chars"             # get_document sonucunun modele giden metni
    CODE_OUTPUT_CHARS = "code_output_chars"                     # run_code stdout'unun modele giden kısmı (stderr: yarı)
    ATTACHMENT_TOOL_RESERVE_TOKENS = "attachment_tool_reserve_tokens"   # ek varken doküman aracı çıktısına pay
    MCP_SCHEMA_BUDGET_PCT = "mcp_schema_budget_pct"             # bağlı sistem araç şemalarına girdi bütçesinden pay
    SEARCH_TOOLS_RESULTS = "search_tools_results"               # search_tools aramasının açtığı en çok araç
    BROWSER_STEPS_PER_RUN = "browser_steps_per_run"             # TA: bir koşuda en çok tarayıcı aracı çağrısı
    BROWSER_HISTORY_TOKENS = "browser_history_tokens"           # TA: konuşma bunu aşınca eski sayfa sonuçları silinir
    WEB_SEARCH_ALLOWED = "web_search_allowed"                   # WA: 1 → kurumda web araması açık (kurumun kararı)
    WEB_SEARCHES_PER_MONTH = "web_searches_per_month"           # WA: kurumun aylık web araması; 0 = sınırsız
    SANDBOX_WORKSPACE_MB = "sandbox_workspace_mb"         # ADR-053: sohbetin saklanan dosyaları (sıkıştırılmış)
    SANDBOX_WORKSPACE_TTL_MIN = "sandbox_workspace_ttl_min"   # ADR-053: son kullanımdan sonra saklama
    WEBHOOK_RETRIES = "webhook_retries"
    WEBHOOK_RETENTION_DAYS = "webhook_retention_days"
    MCP_ACTION_TTL_S = "mcp_action_ttl_s"   # ADR-040: onay bekleyen yazma işleminin ömrü
    FOUR_EYES_ACTION_TTL_S = "four_eyes_action_ttl_s"   # KK-B: ikinci onay bekleyen işlemin ömrü
    TASK_APPROVAL_TTL_S = "task_approval_ttl_s"   # OT O2: görevin onay bekleyen işleminin ömrü (sahibi sonra bakar)
    TASKS_PER_USER = "tasks_per_user"               # OT O2: üyenin kendi görevleri
    TASK_TRIGGERS_PER_HOUR = "task_triggers_per_hour"   # OT O2: görev başına gelen olay
    TASK_FAILURES_TO_PAUSE = "task_failures_to_pause"   # OT: üst üste bu kadar başarısız koşuda görev durur
    # OT O3 (ADR-075): kademe 3 — otomatik yazma bütçesi, tekrar koruması, ölçüm kapısı eşikleri
    TASK_AUTO_WRITES_PER_RUN = "task_auto_writes_per_run"
    TASK_AUTO_WRITES_PER_DAY = "task_auto_writes_per_day"
    TASK_AUTO_DEDUPE_H = "task_auto_dedupe_h"
    TASK_AUTO_FAILURES_TO_LOWER = "task_auto_failures_to_lower"
    TASK_AUTONOMY_MIN_SCORE = "task_autonomy_min_score"
    TASK_AUTONOMY_MAX_UNSTABLE_PCT = "task_autonomy_max_unstable_pct"
    TASK_AUTONOMY_MIN_REPEATS = "task_autonomy_min_repeats"
    TASK_AUTONOMY_EVAL_MAX_AGE_DAYS = "task_autonomy_eval_max_age_days"
    TASK_AUTONOMY_CASES_PER_TOOL = "task_autonomy_cases_per_tool"
    # OT O4 (ADR-076): kademe 4 — kapı eşikleri (pilot: kurum bazında iki yönde), platform anahtarı, bütçe, bellek
    TASK_FULL_MIN_DAYS = "task_full_min_days"
    TASK_FULL_MIN_AUTO_WRITES = "task_full_min_auto_writes"
    TASK_FULL_MAX_FAILURE_PCT = "task_full_max_failure_pct"
    TASK_FULL_MAX_LOWERINGS = "task_full_max_lowerings"
    TASK_FULL_MIN_SCORE = "task_full_min_score"
    TASK_FULL_AUTONOMY_ALLOWED = "task_full_autonomy_allowed"     # 0 → kurumda kademe 4 kapalı (operatör)
    TASK_TPM = "task_tpm"                                           # görev anahtarının dakikada token sınırı (LiteLLM)
    TASK_RUN_MAX_SPEND_CENTS = "task_run_max_spend_cents"           # görev anahtarı harcama sınırı (kuruş); 0 = yok
    TASK_MEMORY_ITEMS = "task_memory_items"                         # görev belleğinde en çok kayıt
    TASK_RESULT_EMAIL = "task_result_email"                         # TB3: 1 → görev sonucu maskeli e-postayla (kurum)
    UPLOAD_PER_HOUR = "upload_per_hour"
    SEARCH_PER_MINUTE = "search_per_minute"
    AGENT_CALLS_PER_MINUTE = "agent_calls_per_minute"
    TEAM_TPM = "team_tpm"                   # LiteLLM takımı: dakikada token (kurumun tüm anahtarları), 0 = sınırsız
    TEAM_RPM = "team_rpm"                   # LiteLLM takımı: dakikada istek, 0 = sınırsız
    KEY_CREATE_PER_DAY = "key_create_per_day"
    KEYS_PER_TENANT = "keys_per_tenant"
    INVITES_PER_DAY = "invites_per_day"
    USERS_PER_TENANT = "users_per_tenant"
    TENANT_ROLES_MAX = "tenant_roles_max"                 # YT2 K6: kurumun kendi rolleri (sistem rolleri hariç)
    TENANT_GROUPS_MAX = "tenant_groups_max"               # YT2 K6: kurumun Keycloak grupları
    ROLE_PERMISSIONS_MAX = "role_permissions_max"         # YT2 K6: kurum rolündeki izin (katalog boyu)
    GROUP_SSO_VALUES_MAX = "group_sso_values_max"         # YT2 K7: grup başına SSO grup değeri (IdP eşleyicisi)
    RESOURCE_GROUPS_MAX = "resource_groups_max"           # YT3 K11: kaynak başına kademe başına grup
    GROUP_DEPTH_MAX = "group_depth_max"                   # YT3 K11: grup ağacının derinliği (yol segmenti)
    GROUP_SSO_RULES_MAX = "group_sso_rules_max"           # YT3 K11: SSO kuralında koşul (VE)
    DELETED_RETENTION_DAYS = "deleted_retention_days"     # YT3 K12: Silinenler'de bekleme (sonra kalıcı)
    EVAL_CASES_PER_ASSISTANT = "eval_cases_per_assistant"
    EVAL_RUNS_PER_DAY = "eval_runs_per_day"
    CONVERSATION_RETENTION_DAYS = "conversation_retention_days"   # ADR-032: portal konuşma geçmişi saklama
    CONVERSATION_MESSAGES_MAX = "conversation_messages_max"       # bir konuşmada en çok ileti (soru + cevap)
    CONVERSATION_STEPS_CHARS = "conversation_steps_chars"         # KAY: cevabın saklanan araç adımları (0 = saklama)
    # KAY (ADR-112): koşu ayrıntısı; ilk ikisi kurumun kararı, kurulum anahtarı ayrı (RUN_DETAIL_ENABLED)
    RUN_DETAIL_ALLOWED = "run_detail_allowed"             # 1 → portal ve görev koşularının ayrıntısı saklanır
    RUN_DETAIL_RETENTION_DAYS = "run_detail_retention_days"
    RUN_DETAIL_TEXT_CHARS = "run_detail_text_chars"       # bir metnin saklanan ham uzunluğu
    RUN_DETAIL_RUN_CHARS = "run_detail_run_chars"         # koşu toplamı
    THREADS_PER_KEY = "threads_per_key"                           # AP: API anahtarı başına thread (Agent Protocol)
    BACKGROUND_RUNS_PER_TENANT = "background_runs_per_tenant"     # H20: kuyrukta + süren arka plan koşusu
    MARKETPLACE_ENABLED = "marketplace_enabled"                   # MP: 1 → kurum pazaryerini görür (varsayılan kapalı)
    INSTALLATIONS_PER_TENANT = "installations_per_tenant"         # MP: kurumun kurulu paketleri
    CHAT_ATTACHMENT_MAX_BYTES = "chat_attachment_max_bytes"       # ADR-038: sohbete eklenen dosya boyutu
    CHAT_ATTACHMENTS_PER_MESSAGE = "chat_attachments_per_message"
    CHAT_ATTACHMENT_CHARS = "chat_attachment_chars"               # konuşmanın eklerinin toplam metni (karakter)
    CHAT_MESSAGE_MAX_CHARS = "chat_message_max_chars"             # GSA: portal sohbetinde bir iletinin metni (karakter)
    CHAT_ATTACHMENTS_PER_HOUR = "chat_attachments_per_hour"
    IMAGE_INPUT_ALLOWED = "image_input_allowed"                   # GR K4: 1 → kurumda sohbette resim (kurumun kararı)
    PROJECTS_PER_USER = "projects_per_user"                       # KPA: kişinin projesi (0 = kurumda kapalı)
    PROJECT_INSTRUCTIONS_CHARS = "project_instructions_chars"     # KPA: proje talimatı (karakter; tavan 20.000)
    PROJECT_PROMPTS_MAX = "project_prompts_max"                   # PPY: projenin hazır prompt sayısı (0 = eklenemez)
    PROJECT_SHARES_MAX = "project_shares_max"                     # PPY: projenin kişi + grup paylaşımı (0 = kapalı)
    PROJECT_SHARE_SEARCH_PER_MINUTE = "project_share_search_per_minute"   # PPY: paylaşımda kişi araması (kişi başına)
    USER_MONTHLY_TOKENS = "user_monthly_tokens"                   # KK: kişi başına aylık token (0 = sınırsız)
    USER_BUDGET_WARN_PCT = "user_budget_warn_pct"                 # KK: kişiye uyarı eşiği (aylık sınırın yüzdesi)
    VALUE_MINUTES_PER_RUN = "value_minutes_per_run"               # KK-C: değer raporu, bir işin önerilen kazancı (dk)
    STT_FILE_MAX_BYTES = "stt_file_max_bytes"                     # ADR-088: ses API'sine yüklenen ses dosyası
    TTS_INPUT_CHARS = "tts_input_chars"                           # ADR-088: tek seslendirme isteğinin metni
    VOICE_LEXICON_ENTRIES_PER_TENANT = "voice_lexicon_entries_per_tenant"   # SES S3: kurum sözlüğü kaydı
    VOICE_PROFILES_PER_TENANT = "voice_profiles_per_tenant"       # SES S4: kurum sesi (klon; geri çekilen dahil değil)
    VOICE_SAMPLE_MIN_SECONDS = "voice_sample_min_seconds"         # SES S4: klon örnek kaydının en kısa süresi
    VOICE_SAMPLE_MAX_SECONDS = "voice_sample_max_seconds"         # SES S4: klon örnek kaydının en uzun süresi
    VOICE_CONSENT_LINK_HOURS = "voice_consent_link_hours"         # SES S4: rıza bağlantısının ömrü (saat)
    VOICE_SYNTHESIS_RETENTION_DAYS = "voice_synthesis_retention_days"   # SES S4b: seslendirme kaydı saklama (gün)
    VOICE_DESIGN_CANDIDATES_PER_HOUR = "voice_design_candidates_per_hour"   # ses tasarlama: saatte aday
    VOICE_PREVIEWS_PER_HOUR = "voice_previews_per_hour"           # GSS: kişinin saatte ses dinlemesi (seçicide "Dinle")
    VOICE_CALLS_CONCURRENT_PER_TENANT = "voice_calls_concurrent_per_tenant"   # SES S6: aynı anda sesli görüşme
    VOICE_CALL_MAX_MINUTES = "voice_call_max_minutes"             # SES S6: görüşme üst süresi (dk)
    VOICE_CALL_RETENTION_DAYS = "voice_call_retention_days"       # SES S6b: görüşme metni ve analizi saklama (gün)
    VOICE_CALL_ANALYSIS = "voice_call_analysis"                   # SES S6b: görüşme analizi (1 açık, 0 kapalı)
    VOICE_CALL_OUTCOME_RETENTION_DAYS = "voice_call_outcome_retention_days"   # GS: görüşme sonucu saklama (gün)
    VOICE_OUTCOMES_PAGE_MAX = "voice_outcomes_page_max"           # GS: dış sonuç listesinde sayfa başına en çok kayıt
    VOICE_CALL_TURNS_MAX = "voice_call_turns_max"                 # SES S6b (global): görüşmede saklanan en çok tur
    VOICE_CALL_TRANSCRIPT_CHARS = "voice_call_transcript_chars"   # SES S6b (global): saklanan metin (karakter)
    VOICE_SPEAKER_CHECK = "voice_speaker_check"                   # KV: konuşmacı doğrulama (1 açık, 0 kapalı)
    VOICE_SPEAKER_THRESHOLD_PCT = "voice_speaker_threshold_pct"   # KV: kabul için en az kosinüs benzerliği × 100
    VOICE_SPEAKER_ENROLL_MS = "voice_speaker_enroll_ms"           # KV: kayıt için toplanan kullanıcı konuşması (ms)
    VOICE_SPEAKER_WINDOW_MS = "voice_speaker_window_ms"           # KV: karar penceresi (ms); kesme bu kadar gecikir
    VOICE_SPEAKER_MIN_MS = "voice_speaker_min_ms"                 # KV: puanlanabilir en kısa parça (ms)
    VOICE_SPEAKER_REJECT_STREAK = "voice_speaker_reject_streak"   # KV: üst üste ret → görüşme boyunca pasif; 0 = kapalı
    VOICE_BATCH_FILES_MAX = "voice_batch_files_max"               # SES S5: toplu işte en çok kayıt
    VOICE_BATCHES_PER_TENANT = "voice_batches_per_tenant"         # SES S5: kurumda bitmemiş toplu iş
    VOICE_BATCH_RETENTION_DAYS = "voice_batch_retention_days"     # SES S5: ses, transkript ve analiz saklama (gün)
    VOICE_BATCH_CONCURRENCY = "voice_batch_concurrency"           # SES S5 (global): aynı anda işlenen toplu iş
    VOICE_BATCH_WINDOW_START = "voice_batch_window_start"         # SES S5 (global): gece penceresi başı (saat)
    VOICE_BATCH_WINDOW_END = "voice_batch_window_end"             # SES S5 (global): gece penceresi sonu (saat)
    VOICE_BATCH_ANALYSIS_CHARS = "voice_batch_analysis_chars"     # SES S5 (global): analize giden transkript (karakter)


_GLOBAL = {
    Limit.ACTIVE_TENANTS,
    Limit.CONCURRENT_INGEST_JOBS,
    Limit.EMBED_BATCH_SIZE,
    Limit.EMBED_BATCH_PAUSE_MS,
    Limit.INGEST_PAUSE_QUEUE_DEPTH,
    Limit.LOGIN_PER_MINUTE_PER_IP,
    Limit.SIGNUP_PER_HOUR_PER_IP,
    Limit.ARCHIVE_MAX_UNPACKED_BYTES,
    Limit.ARCHIVE_MAX_MEMBERS,
    Limit.DBOS_RETENTION_DAYS,
    Limit.AGENT_PROTOCOL_PAGE_MAX,
    Limit.IDENTITY_OUTAGE_GRACE_S,
    Limit.GUARD_JUDGE_TIMEOUT_MS,
    Limit.SANDBOX_ACTIVE_TOTAL,
    Limit.VOICE_BATCH_CONCURRENCY,
    Limit.VOICE_BATCH_WINDOW_START,
    Limit.VOICE_BATCH_WINDOW_END,
    Limit.VOICE_BATCH_ANALYSIS_CHARS,
    Limit.VOICE_CALL_TURNS_MAX,
    Limit.VOICE_CALL_TRANSCRIPT_CHARS,
}


# Açma / kapama bayrakları: yalnızca 0 ya da 1; iki kat kuralı uygulanmaz (0'ın iki katı 0, docs/11)
FLAGS = frozenset({Limit.AGENT_FALLBACK_ENABLED, Limit.MARKETPLACE_ENABLED, Limit.TASK_FULL_AUTONOMY_ALLOWED,
                   Limit.TASK_RESULT_EMAIL, Limit.VOICE_CALL_ANALYSIS, Limit.VOICE_SPEAKER_CHECK,
                   Limit.WEB_SEARCH_ALLOWED, Limit.PRESENTATIONS_ALLOWED, Limit.IMAGE_INPUT_ALLOWED,
                   Limit.RUN_DETAIL_ALLOWED})
# Kurumun kararı: yalnızca kurum kendi ayarından değiştirir (`within_bounds` / `by_tenant`); operatör değiştiremez
# (konsolda yok, `make limit-set` / `limit-reset` 403). WA, ADR-107 Karar 1: sorgunun yurt dışına gitmesi kurumun
# kararı; GY (ADR-108 GY eki): sunum hazırlamak kurumun kararı, operatörün kapısı kurulum bayrağı
# (`PRESENTATIONS_ENABLED`); GR (K4): sohbette resim kurumun kararı; KAY (ADR-112): koşu ayrıntısını kurum
# açar ve süresini kurum seçer, operatör açamaz ve uzatamaz
TENANT_DECIDED = frozenset({Limit.WEB_SEARCH_ALLOWED, Limit.PRESENTATIONS_ALLOWED, Limit.IMAGE_INPUT_ALLOWED,
                            Limit.RUN_DETAIL_ALLOWED, Limit.RUN_DETAIL_RETENTION_DAYS})
# Platformun izin verdiği aralık (alt, üst): kurum değeri ve varsayılan bunun dışına çıkamaz. Ör. görev hata sınırı:
# 0 "hiç durma" olurdu, 5'ten büyüğü hatalı görevin sürekli denemesi (TL, 2026-10-19).
# Kademe 3'ün koruyucu eşikleri: kurum yalnızca sıkılaştırır (TL, O3 K3) — alt sınır varsayılan (puan, tekrar, soru,
# tekrar koruması) ya da üst sınır varsayılan (kararsızlık, ölçüm yaşı).
BOUNDS: dict[Limit, tuple[int, int]] = {
    Limit.TASK_FAILURES_TO_PAUSE: (1, 5),
    Limit.IDENTITY_OUTAGE_GRACE_S: (0, 3600),     # eskimiş izin en çok 1 saat daha (geri alınan yetki geç düşer)
    Limit.VOICE_BATCH_WINDOW_START: (0, 23), Limit.VOICE_BATCH_WINDOW_END: (0, 23),
    Limit.TASK_AUTO_WRITES_PER_RUN: (1, 20), Limit.TASK_AUTO_WRITES_PER_DAY: (1, 500),
    Limit.TASK_AUTO_DEDUPE_H: (24, 168), Limit.TASK_AUTO_FAILURES_TO_LOWER: (1, 5),
    Limit.TASK_AUTONOMY_MIN_SCORE: (95, 100), Limit.TASK_AUTONOMY_MAX_UNSTABLE_PCT: (0, 5),
    Limit.TASK_AUTONOMY_MIN_REPEATS: (3, 10), Limit.TASK_AUTONOMY_EVAL_MAX_AGE_DAYS: (1, 30),
    Limit.TASK_AUTONOMY_CASES_PER_TOOL: (3, 20),
    # Kademe 4 kapısı: pilot için kurum bazında iki yönde (TL, 2026-10-19) — aralık geniş
    Limit.TASK_FULL_MIN_DAYS: (0, 90), Limit.TASK_FULL_MIN_AUTO_WRITES: (0, 200),
    Limit.TASK_FULL_MAX_FAILURE_PCT: (0, 20), Limit.TASK_FULL_MAX_LOWERINGS: (0, 10),
    Limit.TASK_FULL_MIN_SCORE: (50, 100), Limit.TASK_MEMORY_ITEMS: (0, 1000),
    Limit.TASK_RESULT_EMAIL: (0, 1),        # TB3: kurum sahibi açar (K-E, varsayılan kapalı)
    # KK: kişi başına aylık bütçe kurum sahibinin (iki yönde); 0 = sınırsız
    Limit.USER_MONTHLY_TOKENS: (0, 1_000_000_000), Limit.USER_BUDGET_WARN_PCT: (50, 100),
    # SES S6b: görüşme metni denetim izi; operatör uzatır (TL: ileride daha uzun saklanacak), 7 günden kısa olmaz
    Limit.VOICE_CALL_RETENTION_DAYS: (7, 3650),
    # GS (ADR-100): görüşme sonucu dökümden uzun yaşar (maskeli); 7 günden kısa olmaz. Liste tavanı 10–500
    Limit.VOICE_CALL_OUTCOME_RETENTION_DAYS: (7, 3650), Limit.VOICE_OUTCOMES_PAGE_MAX: (10, 500),
    # KV: konuşmacı doğrulama — aralık dışı değer kapıyı işlevsiz bırakır (eşik 0 her sesi, 100 hiçbir sesi kabul eder)
    Limit.VOICE_SPEAKER_THRESHOLD_PCT: (10, 90), Limit.VOICE_SPEAKER_ENROLL_MS: (1000, 15000),
    Limit.VOICE_SPEAKER_WINDOW_MS: (300, 2000), Limit.VOICE_SPEAKER_MIN_MS: (200, 2000),
    Limit.VOICE_SPEAKER_REJECT_STREAK: (0, 20),
    # YT2 K6: Keycloak'ta realm başına rol / grup; 0 = kurum rolü / grubu açılamaz. Roldeki izin katalogdan büyük olamaz
    Limit.TENANT_ROLES_MAX: (0, 500), Limit.TENANT_GROUPS_MAX: (0, 2000),
    Limit.GROUP_SSO_VALUES_MAX: (0, 200),
    # YT3 K11: 0 = kaynak gruba kısıtlanamaz / SSO kuralına koşul yazılamaz; derinlik tavanı yol biçiminde de (8)
    Limit.RESOURCE_GROUPS_MAX: (0, 200), Limit.GROUP_DEPTH_MAX: (1, 8), Limit.GROUP_SSO_RULES_MAX: (0, 20),
    Limit.DELETED_RETENTION_DAYS: (1, 365),
    Limit.ROLE_PERMISSIONS_MAX: (1, len(Perm)),
    # DZ4 adım 6: bağlam payları — 0 aracı / eki işlevsiz bırakırdı; üst sınır bağlam penceresinin makul payı
    Limit.DOCUMENT_RESULT_CHARS: (1000, 100_000), Limit.CODE_OUTPUT_CHARS: (1000, 100_000),
    Limit.ATTACHMENT_TOOL_RESERVE_TOKENS: (500, 32_000), Limit.MCP_SCHEMA_BUDGET_PCT: (10, 90),
    Limit.SEARCH_TOOLS_RESULTS: (1, 20),
    # BGD K1: kalan kısım eşiğin yüzdesi; azı bağlamı boşaltır, çoğu özeti her çağrıda yeniden tetikler
    Limit.CONTEXT_SUMMARY_KEEP_PCT: (10, 60),
    # WA (ADR-107): web araması kurum sahibinin kararı (varsayılan kapalı); aylık sınır operatörün, 0 = sınırsız
    Limit.WEB_SEARCH_ALLOWED: (0, 1), Limit.WEB_SEARCHES_PER_MONTH: (0, 100_000),
    # GY 9e (ADR-108 GY eki): kurum sunum anahtarı; docgen.templates.manage izinli kişi açar / kapatır
    Limit.PRESENTATIONS_ALLOWED: (0, 1),
    # GR (K4): kurumun sohbette resim anahtarı; platform.settings.manage izinli kişi açar / kapatır
    Limit.IMAGE_INPUT_ALLOWED: (0, 1),
    # PY: plan bütçesi zorunlu (0 = sınırsız yok); süre üst sınırı sandbox oturum ömrü (900 sn). Yükseltmede 0 = kapalı
    Limit.PLAN_STEPS_PER_RUN: (1, 20), Limit.PLAN_TIMEOUT_S: (1, 900), Limit.PLAN_TOKEN_BUDGET: (1, 5_000_000),
    Limit.PLAN_ESCALATE_AFTER_CALLS: (0, 64),
    # GSA (K4): portal ileti sınırı; üst sınır saklama CHECK'i ve agent-service ileti tavanı (100.000, göçsüz)
    Limit.CHAT_MESSAGE_MAX_CHARS: (1000, 100_000),
    # KAY: bir cevabın saklanan araç adımları; 0 = saklanmaz, üst sınır satırı şişirmesin
    Limit.CONVERSATION_STEPS_CHARS: (0, 200_000),
    # KAY (ADR-112): metin üst sınırı toplu maskenin yükünden (`/internal/mask-batch` `limit`, K5); koşu toplamı en az
    # bir tam metin, en çok 100 tam metin = 5 dolu maske isteği (istek 5 sn, koşu 30 sn)
    Limit.RUN_DETAIL_ALLOWED: (0, 1), Limit.RUN_DETAIL_RETENTION_DAYS: (7, 90),
    Limit.RUN_DETAIL_TEXT_CHARS: (200, 2_000), Limit.RUN_DETAIL_RUN_CHARS: (2_000, 200_000),
    # KPA (ADR-110): talimat tavanı saklama CHECK'i (göç 0130, PPY) ve `guard_check_max_chars` varsayılanı; 0 = yalnızca
    # adlı proje (talimat yazılamaz)
    Limit.PROJECT_INSTRUCTIONS_CHARS: (0, 20_000),
    Limit.PROJECT_PROMPTS_MAX: (0, 50), Limit.PROJECT_SHARES_MAX: (0, 200),
    # ARC: yoklama en seyrek günde bir, 0 = kapalı; eşik, süre ve saatlik denetim 0 olamaz (denetim işlevsiz kalırdı)
    Limit.CONNECTION_HEALTH_INTERVAL_MIN: (0, 1440), Limit.CONNECTION_SLOW_MS: (100, 60_000),
    Limit.CONNECTION_CHECK_TIMEOUT_S: (1, 30), Limit.CONNECTION_CHECKS_PER_HOUR: (1, 1000),
    # CAK: sohbet dosyaları arşivi sandbox-service'in tek dosya sınırını (25 MB) ve "en çok 24 saat" sözünü aşamaz
    Limit.SANDBOX_WORKSPACE_MB: (0, 25), Limit.SANDBOX_WORKSPACE_TTL_MIN: (60, 1440),
}
# Yalnızca kurumun kendi yazmasında geçerli aralık (DYS, ADR-076 eki): operatör dışına çıkabilir (0 = sınırsız, üst
# sınırdan büyüğü iki kat kuralıyla). Bir anahtar iki listede birden bulunmaz
TENANT_BOUNDS: dict[Limit, tuple[int, int]] = {
    Limit.AGENT_TOOL_CALLS_PER_RUN: (5, 100), Limit.AGENT_CALLS_PER_TOOL: (2, 50),
}
# Aralıktan önce kaydedilmiş kurum değeri okurken de aralığa kısılır (CAK); satır değişmez
_CLAMPED = frozenset({Limit.SANDBOX_WORKSPACE_MB, Limit.SANDBOX_WORKSPACE_TTL_MIN})

KNOWN_KEYS = frozenset(limit.value for limit in Limit)


def scope_of(limit: Limit) -> Scope:
    return Scope.GLOBAL if limit in _GLOBAL else Scope.TENANT


def tenant_range(limit: Limit) -> tuple[int, int] | None:
    """Kurumun yazabileceği aralık; yoksa anahtarı kurum değiştiremez."""
    return BOUNDS.get(limit) or TENANT_BOUNDS.get(limit)


def applied(limit: Limit, stored: int) -> int:
    """Kayıtlı kurum değerinin uygulanan hâli."""
    if limit not in _CLAMPED:
        return stored
    low, high = BOUNDS[limit]
    return min(max(stored, low), high)
