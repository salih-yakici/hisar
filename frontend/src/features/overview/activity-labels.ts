import { k } from "@/lib/i18n"

/** Denetim eylemi → cümle (çeviri anahtarı) ve gezinme hedefi (panel › son etkinlikler). */
export const ACTIVITY: Record<string, { text: string; to?: string }> = {
  "collection.created": { text: k("Koleksiyon oluşturuldu"), to: "/collections" },
  "collection.updated": { text: k("Koleksiyon güncellendi"), to: "/collections" },
  "collection.deleted": { text: k("Koleksiyon silindi") },
  "document.uploaded": { text: k("Doküman yüklendi"), to: "/collections" },
  "document.deleted": { text: k("Doküman silindi") },
  "document.indexed": { text: k("Doküman işlendi, aramaya hazır"), to: "/collections" },
  "document.failed": { text: k("Doküman işlenemedi"), to: "/collections" },
  "assistant.created": { text: k("Asistan oluşturuldu"), to: "/assistants" },
  "assistant.updated": { text: k("Asistan güncellendi"), to: "/assistants" },
  "assistant.deleted": { text: k("Asistan silindi") },
  "api_key.created": { text: k("API anahtarı oluşturuldu"), to: "/api-keys" },
  "api_key.deleted": { text: k("API anahtarı silindi") },
  "user.invited": { text: k("Kullanıcı davet edildi"), to: "/users" },
  "user.updated": { text: k("Kullanıcı güncellendi"), to: "/users" },
  "user.role_reconciled": { text: k("Kullanıcının rolü Keycloak'a göre düzeltildi"), to: "/users" },
  "user.removed": { text: k("Kullanıcı kurumdan çıkarıldı") },
  "user.sso_joined": { text: k("Kurumsal girişle yeni kullanıcı katıldı"), to: "/users" },
  "sso.submitted": { text: k("Kurumsal giriş onaya gönderildi"), to: "/sso" },
  "sso.approved": { text: k("Kurumsal giriş onaylandı"), to: "/sso" },
  "sso.rejected": { text: k("Kurumsal giriş isteği reddedildi"), to: "/sso" },
  "sso.removed": { text: k("Kurumsal giriş kaldırıldı"), to: "/sso" },
  // Kurum anahtarı "Korumayı tamamen kapat" (KYR)
  "guard.protection_disabled": { text: k("Koruma kurum genelinde kapatıldı"), to: "/guardrails" },
  "guard.protection_enabled": { text: k("Koruma kurum genelinde açıldı"), to: "/guardrails" },
}

export const SERVICE_LABEL = {
  gateway: k("Model geçidi"),
  search: k("Doküman arama (RAG)"),
  agent: k("Asistan servisi"),
  ingest: k("Doküman işleme"),
} as const
